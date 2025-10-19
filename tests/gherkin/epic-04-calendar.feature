Feature: Epic-04 Calendar Integration
  As specified in epic-04-calendar-integration.md
  Scenarios: AC-04-1 through AC-04-4

  Background:
    Given the system timezone is "Europe/Berlin"
    And the current time is "2025-10-20T10:00:00+02:00"

  Scenario: AC-04-1 - Slots respektieren 48h-Rule
    Given now = 2025-10-20 10:00 Europe/Berlin
    When I call get_available_slots with range=next 7 days
    Then all returned slots start >= 2025-10-22 10:00
    And count(slots <48h) = 0

  Scenario: AC-04-2 - Booking erstellt Kalender-Event + ICS ≤60s
    Given a confirmed slot >=48h at "2025-10-22T10:00:00+02:00"
    When I POST /calendar/book with slot_start="2025-10-22T10:00:00+02:00" and slot_end="2025-10-22T11:00:00+02:00"
    Then the response status is "BOOKED" or "BOOKED_PENDING_SYNC"
    And T(IcsDelivered) - T(Booking) <= 60 seconds (P95)

  Scenario: AC-04-3 - <48h nur mit Override + Consent
    Given a slot at "2025-10-21T10:00:00+02:00" which is <48h from now
    When I call book_appointment with overrideFlag=true and consentDocumented=true
    Then the booking is accepted
    And the event has overrideFlag=true stored

  Scenario: AC-04-4 - API-Down → ICS-Fallback
    Given Google Calendar API is down
    When I call book_appointment with a slot >=48h
    Then the response status is "BOOKED_PENDING_SYNC"
    And ICS is sent within 60 seconds
