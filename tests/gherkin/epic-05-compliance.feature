Feature: Epic-05 Compliance (DNC, Disclosure, Opt-Out)
  As specified in epic-05-compliance-dnc-disclosure.md
  Scenarios: AC-05-1 through AC-05-5

  Background:
    Given the DNC database is available
    And the current time is "2025-10-20T10:15:00+02:00"

  Scenario: AC-05-1 - DNC Check blockiert Dial
    Given phone_number "+49301234567" has opted_out=true in DNC DB
    When the Orchestrator starts a call for this number
    Then the DNC Check returns opted_out=true
    And dial() is NOT executed
    And an event is emitted with outcome=DNC_BLOCKED and dncCheckTs set

  Scenario: AC-05-2 - KI-Disclosure vor Dialog (100%)
    Given a call with status = CONNECTED
    When the Orchestrator phase = DISCLOSURE
    Then TTS plays the Disclosure announcement
    And POST /calls/{id}/disclosure sets disclosureFlag=true
    And the phase switches to QUALIFICATION only after that

  Scenario: AC-05-3 - Opt-Out während Call
    Given a call in QUALIFICATION phase
    When the LLM detects intent "nicht mehr anrufen"
    Then the Orchestrator sets optOutTs and calls the DNC Manager
    And dncUpdateConfirmedTs - optOutTs <= 5 minutes (P95)
    And the final outcome = OPT_OUT

  Scenario: AC-05-4 - Business-Hours Filter
    Given current time = 2025-10-20 19:00 Europe/Berlin (Monday, after 18:00)
    When the Lead Queue selects leads for dial
    Then COUNT(selected leads) = 0
    And business_hours_violations_total = 0

  Scenario: AC-05-5 - Disclosure-Miss Alert (≤0.1%)
    Given 1000 calls in the last 24h with outcome != DNC_BLOCKED
    When 2 calls have disclosureFlag=false (0.2%)
    Then the Daily Audit triggers a PagerDuty alert
    And the alert text is "Disclosure-Miss Rate 0.20% > Threshold 0.10%"
