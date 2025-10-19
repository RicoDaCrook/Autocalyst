---
component_id: component-calendar-integration
title: "Architecture Component: Calendar Integration"
phase: M3
tickets: [TCK-023, TCK-024]
status: DRAFT
dependencies: []
related_adrs: [adr-005]
---

# Component: Calendar Integration

## 1. Responsibility
Abstrahiert Google Calendar und Microsoft Outlook via OAuth2; liefert verfügbare Slots (≥48h Filter), erstellt Events, sendet ICS-Fallback per E-Mail, verarbeitet Webhooks (Event Created/Accepted), sendet Reminder (T-24h/T-2h), erzwingt Compliance (CR-004: 48h-Lead-Time ≥98%).

## 2. Providers & Mode
- **Primary:** Google Calendar API v3 (OAuth2, Webhooks via Push Notifications)
- **Secondary:** Microsoft Graph API (Outlook Calendar, OAuth2, Webhooks via Subscriptions)
- **Fallback:** ICS per SMTP (bei API-Downtime → Status `BOOKED_PENDING_SYNC`)
- **Mode:** Synchrone Slot-Abfrage + Event-Erstellung; asynchrone Webhooks für Status-Updates

## 3. Contracts (Service-intern)

**3.1 REST API (Orchestrator → Calendar)**
- `GET /api/v1/calendar/slots`
  Query: `?tenant_id=uuid&range_start=ISO8601&range_end=ISO8601&min_lead_time=48h`
  Response:
  ```json
  {
    "slots": [
      { "start": "2025-10-22T10:00:00+02:00", "end": "2025-10-22T11:00:00+02:00", "source": "google", "tz": "Europe/Berlin" },
      { "start": "2025-10-22T14:00:00+02:00", "end": "2025-10-22T15:00:00+02:00", "source": "microsoft", "tz": "Europe/Berlin" }
    ],
    "total": 2,
    "filtered_48h": 0
  }
  ```

- `POST /api/v1/calendar/book`
  Request:
  ```json
  {
    "tenant_id": "uuid",
    "lead_id": "uuid",
    "slot_start": "ISO8601",
    "slot_end": "ISO8601",
    "attendee_email": "lead@example.com",
    "attendee_name": "Max Mustermann",
    "overrideFlag": false,
    "consentDocumented": false
  }
  ```
  Response:
  ```json
  {
    "appointment_id": "uuid",
    "provider": "google",
    "provider_event_id": "google_event_abc123",
    "status": "BOOKED",
    "T(Booking)": "ISO8601",
    "T(IcsDelivered)": "ISO8601",
    "ics_url": "signed://..."
  }
  ```
  Error Response (API Down):
  ```json
  {
    "appointment_id": "uuid",
    "status": "BOOKED_PENDING_SYNC",
    "T(Booking)": "ISO8601",
    "T(IcsDelivered)": "ISO8601",
    "error": "google_api_unavailable"
  }
  ```

- `POST /api/v1/calendar/send_reminder`
  Request: `{ "appointment_id": "uuid", "type": "email|sms", "offset_hours": 24 }`
  Response: `{ "status": "sent", "reminderSentTs": "ISO8601" }`

**3.2 Webhooks (Provider → Calendar Service)**
- `POST /callbacks/google/calendar`
  Payload (Google Push Notification):
  ```json
  {
    "resourceId": "channel_id",
    "resourceUri": "https://www.googleapis.com/calendar/v3/...",
    "state": "event_created|event_updated|event_cancelled"
  }
  ```
  Action: Fetch event details → emit `T(EventCreated)` oder `T(EventAccepted)` Event

- `POST /callbacks/microsoft/calendar`
  Payload (MS Graph Subscription Notification):
  ```json
  {
    "subscriptionId": "uuid",
    "changeType": "created|updated|deleted",
    "resource": "users/{user}/events/{event_id}"
  }
  ```
  Action: Fetch event details → emit `T(EventCreated)` oder `T(EventAccepted)` Event

**3.3 OAuth2 Flows**
- `GET /api/v1/calendar/oauth/authorize?provider=google|microsoft&tenant_id=uuid`
  Redirects to Google/MS OAuth Consent Screen → Callback `/oauth/callback`
- `POST /api/v1/calendar/oauth/refresh`
  Auto-Refresh bei Token-Expiry (Backoff: 1s, 5s, 15s); Alert bei 2 Fehlschlägen

**3.4 Events → Event Store**
- `BOOKING_CREATED` → `{ appointment_id, T(Booking), overrideFlag, consentDocumented }`
- `ICS_DELIVERED` → `{ appointment_id, T(IcsDelivered) }`
- `EVENT_CREATED` → `{ appointment_id, provider_event_id, T(EventCreated) }`
- `EVENT_ACCEPTED` → `{ appointment_id, T(EventAccepted) }`
- `REMINDER_SENT` → `{ appointment_id, reminderSentTs, type }`

## 4. Sequence (Happy Path with Fallback)

**Scenario A: Google API Available**
1. Orchestrator → `GET /calendar/slots?min_lead_time=48h`
2. Calendar Service → Google Calendar API: `freebusy.query` (≥48h Filter)
3. Calendar Service → Response: Liste Slots (≥48h)
4. Orchestrator → `POST /calendar/book` (Slot bestätigt)
5. Calendar Service → Google Calendar API: `events.insert`
6. Google API → Event erstellt → Webhook `POST /callbacks/google/calendar` (state=event_created)
7. Calendar Service → emit `EVENT_CREATED` mit `T(EventCreated)`
8. Calendar Service → SMTP: ICS-Datei senden → emit `ICS_DELIVERED` mit `T(IcsDelivered)`
9. Attendee akzeptiert → Webhook (state=event_updated, attendee_status=accepted)
10. Calendar Service → emit `EVENT_ACCEPTED` mit `T(EventAccepted)`

**Scenario B: Google API Down (Fallback)**
1. Orchestrator → `POST /calendar/book`
2. Calendar Service → Google API: `events.insert` → **TIMEOUT (5s)**
3. Calendar Service → Fallback-Modus:
   - Status: `BOOKED_PENDING_SYNC`
   - SMTP: ICS-Datei senden (Tenant-Absender) → emit `ICS_DELIVERED`
   - Background Job: Retry `events.insert` (Backoff: 1min, 5min, 15min)
4. Retry Success → emit `EVENT_CREATED` (nachträglich)

**Scenario C: <48h Override (Compliance)**
1. Orchestrator → `POST /calendar/book` (Slot <48h, overrideFlag=true, consentDocumented=true)
2. Calendar Service → **Compliance-Check:**
   - Wenn `overrideFlag=true AND consentDocumented=true` → erlaubt
   - Sonst → `400 Bad Request: "Slots <48h require overrideFlag=true AND consentDocumented=true"`
3. Event-Log: `overrideFlag=true` gespeichert
4. Daily Audit: `COUNT(overrideFlag=true) / COUNT(bookings) ≤ 2%` (CR-004)
