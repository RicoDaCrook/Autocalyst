---
adr_id: adr-005
title: "Calendar Integration Strategy"
status: PROPOSED
date: 2025-10-18
deciders: [Architect, Backend Lead]
phase: M3
tickets: [TCK-023, TCK-024]
---

# ADR-005: Calendar Integration Strategy

## Context

Autocalyst's M3 Calendar Integration (Epic-04) ermöglicht Terminbuchungen via Google Calendar und Microsoft Outlook. Anforderungen:
- **48h-Rule:** ≥98% aller Bookings ohne Override sind >=48h (CR-004).
- **Booking-Success:** ≥95% der Booking-Requests erfolgreich (KPI-001 aus event-schema-v1).
- **ICS-Delivery:** P95 ≤60s nach T(Booking) (NFR-005).
- **OAuth2:** Sichere Authentifizierung mit minimalen Scopes (CR-007: Datenschutz).

**Problem:**
- **Provider-Downtime:** Google Calendar API hat ~99.5% Uptime → 0.5% Calls würden ohne Termin enden.
- **48h-Enforcement:** Client-Side Filter unsicher (JS-Manipulation) → Server-Side Guardrails nötig.
- **OAuth2 Complexity:** Zwei Providers (Google + Microsoft) → doppelte Token-Refresh-Logik, Consent-Flows.

**Trade-off:**
- **ICS-Fallback:** Bei API-Down → ICS per E-Mail senden (Outcome `BOOKED_PENDING_SYNC`), aber kein Provider-Event.
- **48h-Override:** Compliance erlaubt <48h nur mit `overrideFlag=true` UND `consentDocumented=true` (max. 2%).

## Decision

**Wir implementieren Dual-Provider Calendar mit ICS-Fallback und Server-Side 48h-Guardrails:**

1. **Provider-Strategie:**
   - **Primary:** Google Calendar API v3 (OAuth2, Scopes: `calendar.events`, `calendar.freebusy`).
   - **Secondary:** Microsoft Graph API (Outlook Calendar, OAuth2, Scopes: `Calendars.ReadWrite`).
   - **Tenant-Config:** `preferred_calendar_provider: google|microsoft` (Default: google).
   - **Keine Auto-Failover:** Bei Google-Down UND Tenant=Google → ICS-Fallback (nicht zu Microsoft wechseln).
     - Begründung: Tenant-Präferenz respektieren; ICS funktioniert immer.

2. **48h-Rule Enforcement (Server-Side):**
   ```python
   def validate_slot(slot_start: datetime, tenant_tz: str) -> bool:
       now = datetime.now(ZoneInfo(tenant_tz))
       if (slot_start - now) < timedelta(hours=48):
           # Check Override
           if not (overrideFlag and consentDocumented):
               raise ValidationError("Slots <48h require overrideFlag AND consentDocumented")
       return True
   ```
   - **Compliance-Audit (Daily):**
     ```sql
     SELECT COUNT(*) AS violations
     FROM events
     WHERE (appointment_slot - T(Booking)) < INTERVAL '48 hours'
       AND overrideFlag = false;
     -- Expected: 0
     ```

3. **OAuth2 Token Management:**
   - **Persistence:** Encrypted Tokens in PostgreSQL (`calendar_tokens` Table, AES-256, RLS per Tenant).
   - **Auto-Refresh:** Background Job (Cron 1h) prüft Token-Expiry → Pre-Emptive Refresh (Backoff: 1s, 5s, 15s).
   - **Alerts:** Bei 2 Refresh-Fails → PagerDuty Alert (Tenant-ID, Provider, Error).

4. **ICS-Fallback (API-Down Mitigation):**
   - **Trigger:** Google/MS API Timeout (5s) → Calendar Service wechselt in Fallback-Modus.
   - **Action:**
     - Generiere signierte `.ics` Datei (iCalendar Format, RFC 5545).
     - SMTP-Send via Tenant-Absender (z.B. `noreply@dealer-x.de`) mit Attachment.
     - Event Store: `T(IcsDelivered)` setzen, Status `BOOKED_PENDING_SYNC`.
   - **Background Sync (Retry):**
     - Job (Cron 5min) sucht `BOOKED_PENDING_SYNC` Events.
     - Retry `events.insert` mit Backoff (1min, 5min, 15min).
     - Bei Success → Status `BOOKED`, `T(EventCreated)` nachträglich setzen.

5. **Webhook-Integration (Event Created/Accepted):**
   - **Google:** Push Notifications (Channel-basiert, `POST /callbacks/google/calendar`).
   - **Microsoft:** Subscriptions (Resource-basiert, `POST /callbacks/microsoft/calendar`).
   - **Normalisierung:** Beide Webhooks → einheitliche Events:
     - `T(EventCreated)`: Provider-Event erstellt (Google/MS).
     - `T(EventAccepted)`: Attendee hat akzeptiert (RSVP-Status).

6. **Monitoring:**
   - Metric: `calendar_booking_success_rate{provider}` (Target: ≥95%).
   - Metric: `calendar_ics_fallback_total{provider}` (Target: <5% aller Bookings).
   - Metric: `calendar_48h_violations_total` (Target: 0).

## Consequences

### Positive

- **Höhere Booking-Success-Rate:** ICS-Fallback → 100% der Calls bekommen Termin (auch bei API-Down).
- **Compliance-Sicherheit:** Server-Side 48h-Filter → 100% sicher (kein Client-Bypass möglich).
- **Dual-Provider-Support:** Google + Microsoft → mehr Tenants nutzbar (DACH-Markt: ~60% Google, ~40% Microsoft).
- **Transparent Retry:** Background-Sync bei `BOOKED_PENDING_SYNC` → Tenant merkt nichts von Downtime.

### Negative

- **ICS-Abhängigkeit von SMTP:** Bei SMTP-Down UND API-Down → kein Termin (Mitigation: SendGrid SLA 99.95%).
- **Doppelte OAuth2-Logik:** Zwei Providers → doppelte Token-Refresh-Jobs, doppelte Consent-Screens.
- **Webhook-Komplexität:** Zwei Webhook-Endpoints → unterschiedliche Payloads, Normalisierung nötig.
- **48h-Override Abuse Risk:** Tenants könnten systematisch Overrides nutzen (>2% Threshold).
  - Mitigation: Daily Audit triggert Alert bei >2% Override-Rate pro Tenant.

## Alternatives Considered

**Alternative A: Nur Google Calendar (Single-Provider)**
- ✅ Einfacher, weniger OAuth2-Komplexität.
- ❌ 40% DACH-Markt (Microsoft-Nutzer) nicht adressierbar.
- **Rejected:** M3 Ziel Multi-Tenant → beide Provider nötig.

**Alternative B: Calendly/Cal.com Integration (Third-Party)**
- ✅ Abstrahiert Google + Microsoft + Apple, fertige OAuth2-Flows.
- ❌ Vendor Lock-In, zusätzliche Kosten (~$8/User/Monat), keine 48h-Guardrails.
- **Rejected:** Compliance-Anforderungen (CR-004) erfordern Custom-Logic.

**Alternative C: Client-Side 48h-Filter (JS im Frontend)**
- ✅ Schneller zu implementieren (kein Server-Side Validation).
- ❌ Unsicher: Client kann JS manipulieren → 48h-Rule bypassbar.
- **Rejected:** Compliance-Kritisch (CR-004); Server-Side Pflicht.

**Alternative D: Auto-Failover Google ↔ Microsoft**
- ✅ Höhere Uptime (Composite SLA ~99.95%).
- ❌ Tenant-Präferenz ignoriert; Termine landen in falschem Kalender.
- **Rejected:** User-Experience wichtiger; ICS-Fallback respektiert Tenant-Wahl.

## Open Questions

1. **ICS-Acceptance Rate:** Wie viele Attendees akzeptieren ICS-Termine (vs. Provider-Events)? → Measure bei 100 Fallback-Calls.
2. **Webhook Delivery Guarantee:** Bei Provider-Down während Booking: Erhalten wir Webhook nachträglich? → Test mit Retry-Scenarios.
3. **48h-Override Abuse:** Wie detektieren wir systematische Override-Nutzung (>2% Threshold)? → Daily Audit + Tenant-Dashboard.

## Related Components

- **component-calendar-integration** (Primary implementer: Google/MS Adapter, OAuth2, ICS-Fallback, 48h-Validation, Webhooks).
- **component-orchestrator** (Consumer: Ruft `/calendar/book` API, verarbeitet Booking-Status).
- **Event Store** (Events: `T(Booking)`, `T(IcsDelivered)`, `T(EventCreated)`, `T(EventAccepted)`, `overrideFlag`, `consentDocumented`).
