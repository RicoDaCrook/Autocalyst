---
epic_id: epic-04-calendar-integration
title: "M3 Epic: Calendar Integration (Google/Microsoft)"
tickets: [TCK-023, TCK-024]
phase: M3
priority: P0
dependencies: [epic-03-telephony-voice-pipeline]
status: DRAFT
owner: dev-team
components: [component-calendar-integration, component-orchestrator]
adrs: [adr-005]
---

# Epic 04: Calendar Integration (Google/Microsoft)

## 1. Scope
End-to-End Kalenderbuchung mit **Google Calendar** und **Microsoft Outlook**:
- OAuth2 Connect, Slot-Abfrage (≥48h Lead-Time), Buchung, ICS-Fallback per Mail, Reminder (T-24h).
- Orchestrator-Hook aus Epic-03 (Booking-Intent) nutzt hier die Kalender-Adapter.
- KPI-Ziele: Booking-Success ≥95%, Acceptance ≥85%, ICS-Delivery ≤60s P95.

**Out-of-Scope (M3):**
- Mehrtägige Serien-Termine, Ressourcen-Kalender, komplexe Availability-Merges (Post-M3).

## 2. User Stories
- **US-005** Als Interessent möchte ich nur Termine ≥48h in der Zukunft angeboten bekommen (Transparenz/Planbarkeit).
- **US-006** Als System möchte ich nach Booking automatisch ICS versenden und einen Reminder schicken.

## 3. Functional Requirements (FR)
- **FR-009 — 48h-Rule:** `get_available_slots()` liefert ausschließlich Slots `>= now()+48h` (Tenant-TZ).
- **FR-010 — OAuth2:** Google & Microsoft: Login, Token-Persistenz, Auto-Refresh, Consent-Scopes minimal.
- **FR-011 — Booking:** `book_appointment(slot)` erstellt Event im Zielkalender **und** sendet ICS per E-Mail.
- **FR-012 — Reminder:** E-Mail-Reminder T-24h (Pflicht), optional SMS T-2h (wenn Nummer vorhanden).
- **FR-013 — Fallback:** Bei API-Down → ICS-Fallback per E-Mail, Outcome bleibt „BOOKED_PENDING_SYNC".
- **FR-014 — Overrides:** `<48h` nur mit `overrideFlag=true` **und** `consentDocumented=true`.

## 4. Non-Functional Requirements (NFR)
- **NFR-005:** ICS-Delivery P95 ≤ 60s nach `T(Booking)`.
- **NFR-006:** API-Operation P95 ≤ 2.0s (Availability, Create).
- **NFR-007:** Token-Refresh zuverlässig (Fehlerquote <0.5%/Tag), Backoff + Alerting.

## 5. Compliance Requirements (CR)
- **CR-004 — 48h Lead-Time:** ≥98% aller Bookings ohne Override sind `>=48h`. Abweichung → Alert.
- **CR-007 — Datenschutz:** Minimale PII im Event (Name, Telefon optional), keine Gesprächstranskripte im Kalender.
- **CR-008 — Opt-in Nachweise:** `consentDocumented=true` speichern, wenn Override genutzt.

## 6. Contracts (Service-intern)
**6.1 Orchestrator → Calendar API**
- `GET /api/v1/calendar/slots?tenant_id&range_start&range_end`
  Response (Beispiel, Liste von Slots):
    - `{ "start":"ISO", "end":"ISO", "source":"google|ms", "tz":"Europe/Berlin" }`
- `POST /api/v1/calendar/book`
  Request:
    - `{ "tenant_id","lead_id","slot_start","slot_end","attendee_email","overrideFlag":false }`
  Response:
    - `{ "appointment_id","provider_event_id","status":"BOOKED|BOOKED_PENDING_SYNC","T(Booking)":"ISO" }`

**6.2 Webhooks**
- `POST /callbacks/google/calendar` / `.../microsoft/calendar`
  Payload: Event Created/Updated/Cancelled → spiegelt `T(EventCreated)`, `T(EventAccepted)`.

**6.3 ICS-Fallback**
- `POST /api/v1/calendar/send_ics` → signierte `.ics` per SMTP (Tenant Absender), setzt `T(IcsDelivered)`.

## 7. Event Schema Mapping (→ event-schema-v1.md)
- `T(Booking)`, `T(IcsDelivered)`, `T(EventCreated)`, `T(EventAccepted)`
- `overrideFlag:boolean`, `consentDocumented:boolean`
- `appointment_id`, `provider:"google|microsoft"`, `provider_event_id`

## 8. Acceptance Criteria (Gherkin)
**AC-04-1: Slots respektieren 48h-Rule**
    Given now = 2025-10-20 10:00 Europe/Berlin
    When get_available_slots(range=next 7 days)
    Then all returned slots start >= 2025-10-22 10:00
    And count(slots <48h) = 0

**AC-04-2: Booking erstellt Kalender-Event + ICS ≤60s**
    Given ein bestätigter Slot >=48h
    When POST /calendar/book
    Then status = BOOKED or BOOKED_PENDING_SYNC
    And T(IcsDelivered) - T(Booking) <= 60s (P95)

**AC-04-3: <48h nur mit Override + Consent**
    Given ein Slot in <48h
    When book_appointment(slot, overrideFlag=true, consentDocumented=true)
    Then booking accepted
    And event overrideFlag=true gespeichert

**AC-04-4: API-Down → ICS-Fallback**
    Given Google Calendar API down
    When book_appointment(slot >=48h)
    Then status = BOOKED_PENDING_SYNC
    And ICS sent within 60s

## 9. Sequence (Happy Path)
1. Orchestrator erkennt Booking-Intent → ruft `GET /calendar/slots` (≥48h).
2. Nutzer bestätigt Slot → `POST /calendar/book`.
3. Provider erstellt Event → Webhook setzt `T(EventCreated)`.
4. ICS wird per Mail versandt → `T(IcsDelivered)`.
5. Optional: Attendee akzeptiert → `T(EventAccepted)` via Webhook.

## 10. Risks & Mitigations
| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| OAuth Refresh Fail | Medium | Medium | Auto-Refresh, Retry w/ Backoff, Alert bei 2 Fehlschlägen |
| Provider Downtime | Low | Medium | ICS-Fallback, Status „BOOKED_PENDING_SYNC", späterer Sync-Job |
| Zeitzonenfehler | Medium | High | Einheitlich Tenant-TZ, zoneinfo, Tests mit DST-Wechsel |
| <48h-Leak | Low | High | Server-Side Filter + Tests + tägliches Compliance-Audit |

## 11. Dependencies
- **Epic-03** (Orchestrator Booking-Hook), **component-calendar-integration**, **ADR-005**.
- SMTP-Gateway konfiguriert (Tenant Absenderadresse).

## 12. Test Plan
- **Unit:** Slot-Filter (≥48h), TZ/DST-Kanten, ICS-Renderer.
- **Integration:** Mock Google/MS APIs (Create, Webhook, Cancel).
- **E2E:** 50 Bookings (≥48h) → Booking-Success ≥95%, ICS P95 ≤60s, Acceptance ≥85%.
- **Compliance Audit:** SQL: 98% der Bookings ohne Override sind ≥48h; Exceptions ≤2% mit dokumentiertem Consent.
