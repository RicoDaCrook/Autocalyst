# Product Requirements Document (PRD): Autocalyst MVP

**Version:** 0.2 (FINAL)
**Datum:** 2025-10-18
**Quelle:** `docs/brief.md` (Executive Summary, Proposed Solution, Target Users, Goals & Success Metrics)
**Event-Schema:** v1 (siehe Appendix A)

---

## 1. Scope & Non-Goals

### 1.1 In-Scope (MVP)

**Funktionalitäten (direkt testbar, messbar via Event-Schema v1):**

1. **Lead-Ingestion & Orchestration**
   - CSV/XLSX-Upload mit Feldmapping (Vorname, Nachname, Telefon, Firma, PLZ/Vorwahl → Zeitzone CET/CEST)
   - Validierung (Pflichtfelder, Telefonnummer-Format DE), Dedupe (Telefonnummer + Firma)
   - DNC/Opt-Out-Check vor JEDEM Call (Coverage 100 %, `dncCheckTs < T(CallStart)`)
   - Scheduler: Zeitfenster Mo–Fr 8–17h (Lead-lokale Zeitzone CET/CEST), Feiertage DE (Bundesland aus PLZ)
   - Retry-Logik: 3 Attempts (T+3–4h, T+2d); Max-Attempts = 3; Queue-Priorisierung (FIFO: frische Leads zuerst)
   - **Measurable:** `COUNT(dncCheckTs IS NOT NULL) / COUNT(Dial Attempts) = 100 %`

2. **Voice-KI-Pipeline (STT ↔ Orchestrator ↔ TTS)**
   - Streaming-STT (Latenz P95 < 500ms, P99 < 700ms)
   - LLM-Orchestrator mit Tool-Calls:
     - `lookupLead(leadId)` → Leaddetails
     - `fetchKBAnswer(query, tenantId)` → RAG-Antwort aus Tenant-Wissensbasis
     - `updateOutcome(leadId, outcome, attempt)` → Event-Logging
     - `scheduleAppointment(leadId, slots, overrideFlag, consentDocumented)` → Kalender-Integration
     - `checkDNC(phone)` → DNC-List-Check
   - TTS (Stimme/Tonalität tenant-konfigurierbar)
   - Barge-in (User unterbricht KI)
   - KI-Transparenz-Ansage (Disclosure) bei JEDEM `outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']` → `disclosureFlag=true`
   - **Measurable:** `PERCENTILE(T(Audio-Chunk) → T(Transcript), 95) < 500ms`, `COUNT(disclosureFlag=true) / COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']) = 100 %`

3. **Tenant-Wissensbasis (RAG)**
   - Upload: PDF/DOC (max. 50 MB/Datei, max. 500 MB/Tenant MVP)
   - Vektor-DB je Tenant (isoliert, RLS)
   - KB-Quality-Check (Coverage-Score: % FAQ-Fragen beantwortbar)
   - Zitierpflicht: RAG-Antwort muss Quelle enthalten (Dokument + Seite/Abschnitt)
   - **Measurable:** KB-Upload-Erfolgsrate ≥ 95 %, KB-Query-Latency P95 < 1s

4. **Autonome Terminbuchung**
   - Kalender-Integration: Google Calendar, Microsoft Outlook (OAuth2)
   - Slots: Standard ≥48h Lead-Time (`overrideFlag=false`); Ausnahme <48h NUR mit `overrideFlag=true AND consentDocumented=true`
   - 2–3 Slot-Vorschläge (konfigurierbar; Experiment 1 testet 2 vs. 3)
   - Pufferzeiten (30 Min. vor/nach Meeting; keine Randzeiten <9h oder >16h außer Wunsch)
   - Konflikt-Handling: soft (Warnung bei Überschneidung), hard (Block bei Konflikt)
   - Fallback: ICS per E-Mail (wenn API-Sync fehlschlägt)
   - Bestätigung: E-Mail mit ICS + Self-Service-Link (Reschedule/Cancel)
   - Reminder: T-24h (E-Mail), T-2h (SMS optional)
   - **Measurable:** `COUNT(Appointments ≥48h WHERE overrideFlag=false) / COUNT(Appointments) ≥ 98 %`, `COUNT(T(IcsDelivered) IS NOT NULL AND T(EventCreated) IS NOT NULL) / COUNT(outcome='CONNECTED_QUALIFIED_BOOKED') ≥ 95 %`

5. **Compliance & Safety**
   - DNC/Opt-Out-Check 100 % Coverage (vor JEDEM Call)
   - Opt-Out-Processing-Latency P95 < 5 Min. (`T(optOutTs) → T(dncUpdateConfirmedTs)`)
   - KI-Disclosure 100 % (`disclosureFlag=true` bei allen Calls mit outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK'])
   - Recording default OFF; opt-in NUR mit `recordingConsent=true` (Coverage ≥ 99,9 % falls `recordingEnabled=true`)
   - Caller-ID: identifizierbar (Tenant-Rufnummer, kein Spoofing)
   - DPA (Auftragsverarbeitung) obligatorisch für ALLE Tenants vor Go-Live (DPA-Gate)
   - Audit-Trail: 100 % Event-Vollständigkeit (`COUNT(Events logged) / COUNT(Events expected) = 100 %`)
   - **Measurable:** `COUNT(Opt-Out-Fehlgriffe) / Total Calls ≤ 0,5 %`, `COUNT(disclosureFlag=false) / COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']) ≤ 0,1 %`

6. **Outcome-Tracking & Reporting**
   - Outcomes (exakt): `CONNECTED_QUALIFIED_BOOKED`, `CONNECTED_DISQUALIFIED`, `CONNECTED_QUALIFIED_CALLBACK`, `VOICEMAIL`, `NO_ANSWER`, `OPT_OUT`, `CALL_BACK_LATER`, `TECHNICAL_FAILURE`
   - Event-Schema v1 (alle Felder geloggt: `outcome`, `attempt`, `T(CallStart)`, `T(FirstConnected)`, `T(Booking)`, `T(IcsDelivered)`, `T(EventCreated)`, `T(EventAccepted)`, `disclosureFlag`, `dncCheckTs`, `optOutTs`, `dncUpdateConfirmedTs`, `leadIngestionTs`, `leadTimezone`)
   - Live-KPIs (täglich): 48h-Kontaktquote, Opt-Out-Fehlgriffe, Invalid-Number-Rate, Durchsatz
   - Wöchentlich: North Star (Meetings/1.000 Leads), Terminrate, No-Show, Handover-Conversion
   - Monatlich: ARR, CAC, LTV, Payback, Gross Margin, Churn
   - **Measurable:** Dashboard zeigt alle Guardrails (4) + North Star in Echtzeit

7. **Warm-Handover (auf Wunsch oder bei Unsicherheit)**
   - Trigger: Orchestrator-Unsicherheit (Confidence < Threshold) ODER Lead-Wunsch
   - Handover-Request an SDR/BDR mit Kontext (Lead-Summary, Einwände, Termin-Details)
   - SLA: P90 ≤ 10 Min. (Business-Hours Mo–Fr 8–18h CET)
   - Tracking: `handoverStatus='HANDOVER_ACCEPTED'` → Conversion-Messung
   - **Measurable:** `PERCENTILE(T(Handover-Request) → T(Human-Contact), 90) ≤ 10 Min.`, Handover-Conversion > 50 %

8. **Multi-Tenant-Isolation**
   - Tenant-DB (RLS: Row-Level Security für Leads, KB, Events)
   - Tenant-Config (Zeitfenster, min_lead_time, Caller-ID, Stimme, DPA-Status)
   - Cost-Tracking je Tenant (Dial + LLM + TTS + STT + Telephony)
   - **Measurable:** Keine Cross-Tenant-Daten-Leaks (Penetration-Test vor Go-Live)

---

### 1.2 Non-Goals (MVP)

**Bewusst NICHT im MVP-Scope:**

1. **B2C-Robocalls** (Privathaushalte) – Anti-Persona
2. **Nicht-DACH-Märkte** (MVP: DE-only; AT/CH Post-MVP)
3. **White-Label/Agenturen** (Tertiary ICP; Post-MVP nach Monat 12)
4. **Recording als Default** (Recording default OFF; opt-in-only)
5. **Multi-Touch-Sequences** (E-Mail + Call + SMS; Post-MVP)
6. **Inbound-Call-Handling** (nur Outbound im MVP; Rückrufe manuell via Voicemail-Hinweis)
7. **CRM-Integrationen** (HubSpot/Salesforce; Post-MVP; MVP: CSV-Export)
8. **SSO/SAML** (Enterprise-Feature; MVP: E-Mail/Passwort + 2FA optional)
9. **Custom-LLM-Fine-Tuning** (MVP: Prompt-Varianten via KB; Fine-Tuning Post-MVP)
10. **Real-Time-Co-Pilot für SDR** (Live-Assist; Post-MVP)

---

### 1.3 Constraints & Assumptions

**Hard Constraints (MVP):**

1. **DE-only** (Deutschland; Zeitzone CET/CEST, Feiertage DE, Telefonnummern-Format DE)
2. **DPA obligatorisch** (kein Go-Live ohne signed DPA; DPA-Gate im Onboarding)
3. **48h-Terminregel** (Standard: Slots ≥48h Lead-Time; Ausnahme NUR mit `overrideFlag=true AND consentDocumented=true`)
4. **Lead-lokale Zeitzone** (alle zeitbasierten Metriken in CET/CEST; Anrufe Mo–Fr 8–17h Lead-Zeit)
5. **Business-Hours-Clock für SLAs** (Warm-Handover-SLA, Time-to-Revenue: Mo–Fr 8–18h CET)
6. **Compliance-Guardrails** (DNC 100 %, Opt-Out-Latency < 5 Min. P95, KI-Disclosure 100 %, Recording default OFF)
7. **Event-Schema v1** (alle KPIs basieren auf Event-Sourcing; Schema-Änderungen erfordern Migration)

**Assumptions (zu validieren):**

1. **Cost-per-Meeting 50–70 €** (Dial ~0,05 €/Min., LLM ~0,02 €/Turn, TTS/STT ~0,01 €/Min., Talk-Time 3–5 Min.)
2. **Terminrate 1–3 %** (branchenabhängig: Telekom 2–3 %, Solar 1,5–2,5 %, B2B-SaaS 1–2 %)
3. **No-Show <15 %** (durch 48h-Regel + Reminder T-24h/T-2h)
4. **Handover-Conversion >50 %** (Baseline 20–30 % → Ziel durch besseren KI-Kontext)
5. **Gross Margin ≥70 %** (variable AI-Kosten ~20–25 % Revenue, Ops ~5–10 %)
6. **Provider-Verfügbarkeit** (Multi-Provider-Failover; Assumption: ≥2 Telephony-Provider mit 99,9 % Uptime)

---

## 2. User Stories (INVEST) + Akzeptanzkriterien (Gherkin)

### 2.1 Lead-Ingestion & Scheduling

**US-001: CSV-Upload mit DNC-Check**

> **Als** Autocalyst Admin (Tenant)
> **möchte ich** eine CSV-Datei mit Leads hochladen und automatisch gegen DNC/Opt-Out prüfen lassen,
> **damit** nur rechtlich zulässige Leads angerufen werden (Opt-Out-Fehlgriffe ≤ 0,5 %).

**Akzeptanzkriterien (Gherkin):**

```gherkin
Feature: CSV-Upload mit DNC-Check

  Scenario: CSV-Upload erfolgreich mit DNC-Check
    Given ich bin als Tenant-Admin eingeloggt
    And ich habe eine CSV-Datei "leads_batch_001.csv" mit 2.000 Zeilen (Spalten: Vorname, Nachname, Telefon, Firma, PLZ)
    When ich die CSV hochlade
    Then wird jede Zeile validiert (Pflichtfelder, Telefonnummer-Format DE)
    And Duplikate werden entfernt (Telefonnummer + Firma)
    And JEDER Lead wird gegen DNC/Opt-Out-Liste geprüft
    And ich sehe einen Summary-Report: "1.950 Leads valid, 30 Duplikate, 20 auf DNC-Liste"
    And Event-Log enthält: `dncCheckTs IS NOT NULL` für ALLE 1.950 Leads
    And `COUNT(dncCheckTs IS NOT NULL) / COUNT(Valid Leads) = 100 %`

  Scenario: Lead auf DNC-Liste wird blockiert
    Given ich habe eine CSV mit Lead-Telefonnummer "+49301234567"
    And "+49301234567" ist auf Tenant-DNC-Liste
    When ich die CSV hochlade
    Then wird Lead "+49301234567" NICHT in Call-Queue aufgenommen
    And ich sehe Warnung: "1 Lead auf DNC-Liste – nicht anrufbar"
    And Event-Log: `outcome='OPT_OUT'` OHNE `T(CallStart)` (pre-dial-block)
```

**Mapping:**
- **KPI:** Opt-Out-Fehlgriffe ≤ 0,5 % (Guardrail 4)
- **Event-Felder:** `dncCheckTs`, `leadIngestionTs`, `outcome='OPT_OUT'`
- **FR:** FR-001 (Lead-Ingestion), FR-006 (DNC-Check)

---

**US-002: Retry-Logik mit Zeitfenster**

> **Als** System
> **möchte ich** bei `NO_ANSWER` automatisch 2 weitere Versuche starten (T+3–4h, T+2d) innerhalb Geschäftszeiten (Mo–Fr 8–17h CET),
> **damit** die 48h-Kontaktquote 35–50 % erreicht wird.

**Akzeptanzkriterien (Gherkin):**

```gherkin
Feature: Retry-Logik mit Zeitfenster

  Scenario: Retry nach NO_ANSWER (Attempt 1 → 2)
    Given Lead "L001" wurde angerufen um T=10:00 CET (Montag)
    And Outcome = 'NO_ANSWER' (Attempt 1)
    When Retry-Scheduler läuft
    Then wird Attempt 2 geplant für T+3h–4h (13:00–14:00 CET, +/- Jitter 15 Min.)
    And Attempt 2 erfolgt NUR Mo–Fr 8–17h (Lead-Zeitzone CET)
    And Event-Log: `attempt=2`, `T(CallStart)` zwischen 13:00–14:00

  Scenario: Retry nach NO_ANSWER (Attempt 2 → 3)
    Given ein Lead mit outcome 'NO_ANSWER' bei attempt=2
    And attempt=1 fand zu T0 statt
    When das System den nächsten Retry terminiert
    Then wird attempt=3 für T0+48h (≈ T+2d) geplant
    And es wird ein Zufalls-Jitter von ±15 Minuten angewendet
    And der Termin liegt innerhalb der Lead-lokalen Geschäftszeiten

  Scenario: Retry-Limit erreicht nach 3 Attempts
    Given Lead "L002" hatte 3 Attempts (alle 'NO_ANSWER')
    When Retry-Scheduler läuft
    Then wird KEIN Attempt 4 geplant
    And Lead-Status = 'MAX_ATTEMPTS_REACHED'
    And Event-Log: `attempt IN [1,2,3]`, finaler `outcome='NO_ANSWER'`
```

**Mapping:**
- **KPI:** 48h-Kontaktquote 35–50 % (Guardrail 1), Retry-Success-Rate ≥ 15 %
- **Event-Felder:** `attempt`, `outcome='NO_ANSWER'`, `T(CallStart)`, `leadTimezone`
- **FR:** FR-002 (Retry-Logik), FR-003 (Zeitfenster)
- **Experiment:** Experiment 2 (Retry-Backoff 3–4h vs. 5–6h)

---

### 2.2 Voice-KI-Pipeline

**US-003: KI-Transparenz-Ansage bei jedem CONNECTED-Call**

> **Als** Compliance-Verantwortlicher
> **möchte ich**, dass bei JEDEM erfolgreichen Gesprächsaufbau (outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']) eine KI-Disclosure gespielt wird,
> **damit** DSGVO/UWG-Transparenzpflicht erfüllt ist (100 % Disclosure).

**Akzeptanzkriterien (Gherkin):**

```gherkin
Feature: KI-Transparenz-Ansage

  Scenario: KI-Disclosure bei CONNECTED_QUALIFIED_BOOKED
    Given Lead "L003" wird angerufen
    And Call wird verbunden (T(FirstConnected) gesetzt)
    When Orchestrator startet Gesprächsführung
    Then wird SOFORT Disclosure gespielt: "Guten Tag, hier spricht ein KI-Assistent von [Firma]..."
    And `disclosureFlag=true` wird im Event geloggt
    And Outcome = 'CONNECTED_QUALIFIED_BOOKED'
    And Event-Log: `disclosureFlag=true`, `T(FirstConnected) IS NOT NULL`

  Scenario: Alarm bei fehlendem Disclosure
    Given in den letzten 100 Calls wurde `disclosureFlag=false` bei 2 CONNECTED-Calls geloggt
    When Daily-KPI-Check läuft
    Then wird Alarm ausgelöst: "Disclosure-Miss-Rate = 2 % > 0,1 %"
    And betroffene Kampagne wird GESTOPPT
    And Manual-Review erforderlich
```

**Mapping:**
- **KPI:** KI-Disclosure 100 % (Compliance), Disclosure-Miss ≤ 0,1 % (Alarm)
- **Event-Felder:** `disclosureFlag`, `outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']`
- **FR:** FR-007 (KI-Disclosure), CR-003 (Disclosure-Coverage)

---

**US-004: RAG-gestützte Einwandbehandlung mit Zitierpflicht**

> **Als** Lead
> **möchte ich** auf meine Fachfrage eine korrekte, zitierfähige Antwort aus der Tenant-Wissensbasis bekommen,
> **damit** ich Vertrauen in die Informationen habe und die KI nicht halluziniert.

**Akzeptanzkriterien (Gherkin):**

```gherkin
Feature: RAG-gestützte Einwandbehandlung

  Scenario: Fachfrage wird mit Quelle beantwortet
    Given Tenant-KB enthält Dokument "FAQ_Solar.pdf", Seite 5: "Amortisationszeit 8–12 Jahre"
    And Lead "L004" fragt: "Wie lange dauert die Amortisation?"
    When Orchestrator ruft `fetchKBAnswer("Amortisationszeit", tenantId)` auf
    Then wird Antwort zurückgegeben: "Laut unserer FAQ beträgt die Amortisationszeit 8–12 Jahre. Quelle: FAQ_Solar.pdf, Seite 5."
    And Antwort enthält Zitat + Quellenangabe
    And KB-Query-Latency P95 < 1s

  Scenario: Frage nicht in KB → Warm-Handover
    Given Tenant-KB enthält KEINE Antwort zu "Spezialfall XY"
    And Lead "L005" fragt: "Was ist mit Spezialfall XY?"
    When Orchestrator ruft `fetchKBAnswer("Spezialfall XY", tenantId)` auf
    Then Confidence-Score < Threshold (z. B. < 0,6)
    And Orchestrator triggert Warm-Handover: "Dazu möchte ich Sie gerne mit einem Fachkollegen verbinden."
    And `handoverStatus='HANDOVER_REQUESTED'` wird geloggt
```

**Mapping:**
- **KPI:** KB-Quality-Score (Coverage %), Handover-Conversion > 50 %
- **Event-Felder:** (Custom-Event: `kbQueryTs`, `kbConfidence`, `handoverStatus`)
- **FR:** FR-008 (RAG), FR-012 (Warm-Handover), NFR-002 (KB-Query-Latency)

---

### 2.3 Autonome Terminbuchung

**US-005: Terminbuchung ≥48h Lead-Time (Guardrail)**

> **Als** System
> **möchte ich** standardmäßig NUR Termine ≥48h in der Zukunft vorschlagen,
> **damit** No-Show-Rate <15 % bleibt (Termin-Lead-Time-Compliance ≥98 %).

**Akzeptanzkriterien (Gherkin):**

```gherkin
Feature: Terminbuchung ≥48h Lead-Time

  Scenario: Slots ≥48h werden vorgeschlagen
    Given Aktuell ist T=Montag 10:00 CET
    And Tenant-Config: `min_lead_time=48h`, `slot_count=2`
    When Orchestrator ruft `scheduleAppointment(leadId, slots, overrideFlag=false)` auf
    Then werden 2 Slots vorgeschlagen:
      - Slot 1: Mittwoch 10:00 CET (T+48h)
      - Slot 2: Donnerstag 14:00 CET (T+76h)
    And KEIN Slot < T+48h
    And Event-Log: `T(Booking)`, `overrideFlag=false`

  Scenario: Lead wünscht EXPLIZIT früheren Termin → Override mit Consent
    Given Aktuell ist T=Montag 10:00 CET
    And Lead sagt: "Geht auch morgen um 14 Uhr?" (Dienstag 14:00 = T+28h)
    When Orchestrator fragt: "Sind Sie sicher? Normalerweise empfehlen wir 48h Vorlauf."
    And Lead bestätigt: "Ja, das passt mir besser."
    Then wird Slot Dienstag 14:00 gebucht
    And `overrideFlag=true`, `consentDocumented=true` im Event
    And Compliance-Check: `COUNT(Appointments <48h WITH overrideFlag=true AND consentDocumented=true) / COUNT(Appointments) ≤ 2 %`

  Scenario: Alarm bei zu vielen <48h-Terminen OHNE Override
    Given in letzten 100 Terminen sind 5 Termine <48h OHNE `overrideFlag=true`
    When Daily-Compliance-Check läuft
    Then wird Alarm ausgelöst: "Termin-Lead-Time-Compliance = 95 % < 98 %"
    And Manual-Review + Bug-Fix erforderlich
```

**Mapping:**
- **KPI:** Termin-Lead-Time-Compliance ≥ 98 % (Product Goal), No-Show < 15 % (Guardrail 2)
- **Event-Felder:** `T(Booking)`, `overrideFlag`, `consentDocumented`, `leadIngestionTs`
- **FR:** FR-009 (Terminbuchung), CR-005 (48h-Regel)

---

**US-006: Kalender-Sync + Bestätigung + Reminder**

> **Als** Lead
> **möchte ich** nach Terminbuchung eine E-Mail mit ICS-Datei und Reminder (T-24h, T-2h) erhalten,
> **damit** ich den Termin nicht vergesse (No-Show <15 %).

**Akzeptanzkriterien (Gherkin):**

```gherkin
Feature: Kalender-Sync + Reminder

  Scenario: Termin wird gebucht → ICS + Bestätigung
    Given Lead "L006" hat Termin gebucht für Mittwoch 10:00 CET
    When `scheduleAppointment` erfolgt
    Then wird Google Calendar Event erstellt (via OAuth2)
    And `T(EventCreated) IS NOT NULL`
    And ICS-Datei wird per E-Mail versandt
    And `T(IcsDelivered) IS NOT NULL`
    And E-Mail enthält: Termin-Details + Self-Service-Link (Reschedule/Cancel)
    And Event-Log: `outcome='CONNECTED_QUALIFIED_BOOKED'`, `T(Booking)`, `T(IcsDelivered)`, `T(EventCreated)`
    And Kalender-Buchungserfolg = `COUNT(T(EventCreated) IS NOT NULL) / COUNT(CONNECTED_QUALIFIED_BOOKED) ≥ 95 %`

  Scenario: Reminder T-24h wird versandt
    Given Termin ist Mittwoch 10:00 CET
    And Aktuell ist Dienstag 10:00 CET (T-24h)
    When Reminder-Scheduler läuft
    Then wird E-Mail-Reminder versandt: "Erinnerung: Ihr Termin morgen um 10:00 Uhr"
    And Reminder-Event geloggt: `reminderSentTs=Dienstag 10:00`

  Scenario: Lead akzeptiert Kalendereintrag → ACCEPTED-Status
    Given Lead "L007" erhält ICS-Datei per E-Mail
    When Lead klickt in Google Calendar "Zusagen"
    Then wird `T(EventAccepted)` gesetzt
    And Kalender-Annahme = `COUNT(T(EventAccepted) binnen 24h) / COUNT(T(EventCreated)) ≥ 85 %`
```

**Mapping:**
- **KPI:** Kalender-Buchungserfolg ≥ 95 %, Kalender-Annahme ≥ 85 %, No-Show < 15 %
- **Event-Felder:** `T(Booking)`, `T(IcsDelivered)`, `T(EventCreated)`, `T(EventAccepted)`, `reminderSentTs`
- **FR:** FR-010 (Kalender-Integration), FR-011 (Reminder)

---

### 2.4 Compliance & Warm-Handover

**US-007: Opt-Out-Processing binnen 5 Min. (P95)**

> **Als** Lead
> **möchte ich**, dass mein Opt-Out-Wunsch SOFORT wirksam wird (< 5 Min. P95),
> **damit** ich keinen weiteren Anruf bekomme.

**Akzeptanzkriterien (Gherkin):**

```gherkin
Feature: Opt-Out-Processing

  Scenario: Lead sagt "Opt-Out" während Call
    Given Lead "L008" ist in Gespräch (`outcome='CONNECTED_DISQUALIFIED'`)
    And Lead sagt: "Bitte nie wieder anrufen!"
    When Orchestrator erkennt Opt-Out-Intent
    Then wird `optOutTs` gesetzt (aktueller Timestamp)
    And Lead-Telefonnummer wird in DNC-Liste eingetragen
    And `dncUpdateConfirmedTs` wird gesetzt (spätestens T(optOutTs) + 5 Min.)
    And Event-Log: `outcome='OPT_OUT'`, `optOutTs`, `dncUpdateConfirmedTs`
    And Opt-Out-Latency P95 = `PERCENTILE(dncUpdateConfirmedTs - optOutTs, 95) < 5 Min.`

  Scenario: Lead auf DNC-Liste wird NICHT mehr angerufen
    Given Lead "L008" ist auf DNC-Liste (seit gestern)
    And neuer CSV-Upload enthält Lead "L008" (versehentlich)
    When CSV wird hochgeladen
    Then wird Lead "L008" bei DNC-Check BLOCKIERT (pre-dial)
    And KEIN `T(CallStart)` für Lead "L008"
    And Opt-Out-Fehlgriffe = 0 % (Ziel ≤ 0,5 %)
```

**Mapping:**
- **KPI:** Opt-Out-Processing-Latency < 5 Min. P95, Opt-Out-Fehlgriffe ≤ 0,5 %
- **Event-Felder:** `optOutTs`, `dncUpdateConfirmedTs`, `outcome='OPT_OUT'`
- **FR:** FR-006 (DNC-Check), CR-001 (Opt-Out-Latency), CR-002 (Opt-Out-Fehlgriffe)

---

**US-008: Warm-Handover bei Unsicherheit (SLA P90 ≤ 10 Min.)**

> **Als** SDR/BDR
> **möchte ich** bei Orchestrator-Unsicherheit oder Lead-Wunsch binnen 10 Min. (P90) kontaktiert werden,
> **damit** ich qualifizierte Leads mit vollem Kontext übernehme (Handover-Conversion > 50 %).

**Akzeptanzkriterien (Gherkin):**

```gherkin
Feature: Warm-Handover

  Scenario: Orchestrator-Unsicherheit triggert Handover
    Given Lead "L009" fragt komplexe Frage: "Was ist mit Sonderfall XY bei Altbau?"
    And `fetchKBAnswer` liefert Confidence < 0,6
    When Orchestrator entscheidet: Unsicherheit
    Then wird Warm-Handover-Request erstellt: `handoverStatus='HANDOVER_REQUESTED'`
    And SDR/BDR erhält Notification (E-Mail + Dashboard-Alert)
    And Kontext wird übermittelt: Lead-Summary, Einwände, bisheriger Gesprächsverlauf
    And Orchestrator sagt: "Ich verbinde Sie mit einem Fachkollegen."

  Scenario: SDR/BDR nimmt Handover an → Conversion gemessen
    Given Handover-Request für Lead "L009" erstellt um T=10:00
    When SDR ruft Lead zurück um T=10:08 (8 Min. später)
    Then wird `handoverStatus='HANDOVER_ACCEPTED'` gesetzt
    And `T(Human-Contact) = T=10:08`
    And Handover-SLA P90 = `PERCENTILE(T(Human-Contact) - T(Handover-Request), 90) ≤ 10 Min.` (Business-Hours)
    And SDR qualifiziert Lead → Meeting gebucht
    And Handover-Conversion = `COUNT(Handover → Meeting) / COUNT(HANDOVER_ACCEPTED) > 50 %`

  Scenario: Handover außerhalb Business-Hours → nächster Werktag
    Given Handover-Request um Freitag 18:30 (außerhalb Mo–Fr 8–18h)
    When SDR-Notification läuft
    Then wird Handover NICHT in SLA-Berechnung einbezogen (nur Business-Hours)
    And SDR sieht Handover am Montag 8:00 im Dashboard
```

**Mapping:**
- **KPI:** Warm-Handover-SLA P90 ≤ 10 Min. (Business-Hours), Handover-Conversion > 50 %
- **Event-Felder:** `handoverStatus`, `T(Handover-Request)`, `T(Human-Contact)`, `kbConfidence`
- **FR:** FR-012 (Warm-Handover), NFR-004 (Handover-SLA)

---

### 2.5 Reporting & Guardrails

**US-009: Dashboard zeigt North Star + 4 Guardrails in Echtzeit**

> **Als** Tenant-Admin
> **möchte ich** North Star (Meetings/1.000 Leads) und 4 Guardrails (48h-Kontakt, No-Show, Cost-per-Meeting, Opt-Out-Fehlgriffe) in Echtzeit sehen,
> **damit** ich schnell auf Abweichungen reagieren kann.

**Akzeptanzkriterien (Gherkin):**

```gherkin
Feature: Live-KPI-Dashboard

  Scenario: Dashboard zeigt North Star (Meetings/1.000 Leads)
    Given Tenant hat 2.000 Leads hochgeladen (Batch "B001")
    And 40 Leads haben `outcome='CONNECTED_QUALIFIED_BOOKED'` binnen 14 Tagen
    When ich Dashboard öffne
    Then sehe ich: "North Star: 20 Meetings/1.000 Leads (Ziel: ≥20 ✅)"
    And Formel: `COUNT(outcome='CONNECTED_QUALIFIED_BOOKED' AND T(Booking) ≤ T(Ingestion)+14d) / (Total Leads / 1000) = 40 / 2 = 20`

  Scenario: Guardrail 1 (48h-Kontakt) wird überwacht
    Given Tenant hat 1.000 Leads in Queue
    And 400 Leads haben `outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']` binnen 48h
    When ich Dashboard öffne
    Then sehe ich: "48h-Kontakt: 40 % (Ziel: 35–50 % ✅)"
    And Formel: `COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK'] binnen 48h) / Total Leads in Cohort = 400 / 1000 = 40 %`

  Scenario: Guardrail 4 (Opt-Out-Fehlgriffe) löst Alarm aus
    Given in letzten 1.000 Calls sind 6 Opt-Out-Fehlgriffe passiert (0,6 %)
    When Daily-Check läuft
    Then wird Alarm ausgelöst: "Opt-Out-Fehlgriffe: 0,6 % > 0,5 % ❌"
    And Kampagne wird GESTOPPT
    And Manual-Review erforderlich
```

**Mapping:**
- **KPI:** North Star (Meetings/1.000 Leads ≥20), Guardrails 1–4
- **Event-Felder:** `outcome`, `T(Booking)`, `T(FirstConnected)`, `leadIngestionTs`, `optOutTs`
- **FR:** FR-013 (Reporting-Dashboard), FR-014 (Alarme)

---

## 3. Functional Requirements (FR-001, FR-002, …)

### 3.1 Lead-Ingestion & Orchestration

**FR-001: CSV/XLSX-Upload mit Validierung**

- **Description:** System MUSS CSV/XLSX-Upload mit Feldmapping unterstützen (Vorname, Nachname, Telefon, Firma, PLZ).
- **Input:** CSV-Datei (max. 50.000 Zeilen/Upload, max. 10 MB)
- **Output:** Validierungs-Report (Valid/Invalid/Duplikate/DNC-Blocked)
- **Validation:**
  - Pflichtfelder: Telefon (DE-Format: +49…), PLZ (5-stellig DE)
  - Dedupe: Telefonnummer + Firma (case-insensitive)
  - DNC-Check (pre-dial): `dncCheckTs IS NOT NULL` für ALLE Leads
- **Measurable:** `COUNT(Valid Leads) / COUNT(Uploaded Rows) ≥ 90 %` (Qualitätscheck)
- **Event-Felder:** `leadIngestionTs`, `dncCheckTs`

*(Pre-validation-Treffer (HLR/Carrier-Lookup) = reason='PREVALIDATION_INVALID'; Post-Dial-Fehler = reason ∈ {'INVALID_NUMBER','NO_SUCH_NUMBER'}.)*

---

**FR-002: Retry-Logik mit Max-Attempts**

- **Description:** System MUSS bei `NO_ANSWER` automatisch 2 weitere Versuche planen (Attempt 2: T+3–4h, Attempt 3: T+2d).
- **Max-Attempts:** 3
- **Zeitfenster:** Mo–Fr 8–17h (Lead-Zeitzone CET/CEST), keine Feiertage DE
- **Jitter:** ±15 Min. (verhindert Provider-Peaks)
- **Measurable:** Retry-Success-Rate = `COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK'] at Attempt 2 or 3) / COUNT(Retry Attempts 2+3) ≥ 15 %`
- **Event-Felder:** `attempt`, `outcome`, `T(CallStart)`, `leadTimezone`

---

**FR-003: Zeitfenster & Feiertage (DE)**

- **Description:** System MUSS Anrufe NUR Mo–Fr 8–17h (Lead-Zeitzone CET/CEST) tätigen; Feiertage DE (Bundesland aus PLZ) blockieren.
- **Feiertag-DB:** Statisch (DE-Feiertage 2025–2026; Update via Config-File)
- **Measurable:** `COUNT(Calls außerhalb 8–17h oder an Feiertagen) = 0`
- **Event-Felder:** `T(CallStart)`, `leadTimezone`, `holidayCheckTs`

---

**FR-004: Call-Pacing/Rate-Limits**

- **Description:** System MUSS Call-Pacing pro Tenant erzwingen (max. Calls/Min., max. Calls/Tag).
- **Default-Limits:** 10 Calls/Min., 2.000 Calls/Tag/Tenant (MVP)
- **Measurable:** `MAX(Calls/Min.) ≤ 10`, `SUM(Calls/Day/Tenant) ≤ 2.000`
- **Event-Felder:** `T(CallStart)`, `tenantId`

---

**FR-005: Multi-Provider-Failover (Telephony)**

- **Description:** System MUSS ≥2 Telephony-Provider unterstützen (Failover bei Provider-Ausfall binnen 60 Sek.).
- **Providers (MVP):** Provider A (Primary), Provider B (Fallback)
- **Measurable:** `COUNT(Calls via Provider B nach Provider A Failure) / COUNT(Total Calls) ≥ 95 %` (bei Ausfall)
- **Event-Felder:** `providerId`, `T(CallStart)`, `outcome='TECHNICAL_FAILURE'`

---

### 3.2 Voice-KI-Pipeline

**FR-006: DNC-Check vor JEDEM Call**

- **Description:** System MUSS vor JEDEM `T(CallStart)` DNC-Check durchführen (`dncCheckTs < T(CallStart)`).
- **Coverage:** 100 % (Audit-Trail)
- **Measurable:** `COUNT(dncCheckTs IS NOT NULL AND dncCheckTs < T(CallStart)) / COUNT(Dial Attempts) = 100 %`
- **Event-Felder:** `dncCheckTs`, `T(CallStart)`

---

**FR-007: KI-Transparenz-Ansage (Disclosure)**

- **Description:** System MUSS bei JEDEM `outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']` Disclosure spielen.
- **Disclosure-Text (DE):** "Guten Tag, hier spricht ein KI-Assistent von [Firma]. Dieses Gespräch dient der Terminvereinbarung. Sind Sie damit einverstanden?"
- **Measurable:** `COUNT(disclosureFlag=true) / COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']) = 100 %`, Disclosure-Miss ≤ 0,1 %
- **Event-Felder:** `disclosureFlag`, `outcome`

---

**FR-008: RAG-gestützte Wissensbasis (Tenant-KB)**

- **Description:** System MUSS Tenant-KB (PDF/DOC, max. 500 MB/Tenant MVP) indexieren und via `fetchKBAnswer(query, tenantId)` abfragen.
- **Zitierpflicht:** Antwort MUSS Quelle enthalten (Dokument + Seite/Abschnitt).
- **Measurable:** KB-Query-Latency P95 < 1s, KB-Quality-Score (Coverage %) ≥ 80 %
- **Event-Felder:** (Custom-Event: `kbQueryTs`, `kbConfidence`, `kbSourceDocument`)

---

**FR-009: Terminbuchung mit 48h-Regel**

- **Description:** System MUSS standardmäßig NUR Slots ≥48h vorschlagen (`overrideFlag=false`).
- **Ausnahme:** <48h NUR mit `overrideFlag=true AND consentDocumented=true` (expliziter Lead-Wunsch).
- **Slot-Count:** 2–3 (konfigurierbar; Experiment 1 testet 2 vs. 3)
- **Pufferzeiten:** 30 Min. vor/nach Meeting
- **Measurable:** `COUNT(Appointments ≥48h WHERE overrideFlag=false) / COUNT(Appointments) ≥ 98 %` + Ausnahme-Zähler: `COUNT(Appointments <48h WITH overrideFlag=true AND consentDocumented=true) / COUNT(Appointments) ≤ 2 %`
- **Event-Felder:** `T(Booking)`, `overrideFlag`, `consentDocumented`, `leadIngestionTs`

---

**FR-010: Kalender-Integration (Google/Microsoft)**

- **Description:** System MUSS Google Calendar + Microsoft Outlook via OAuth2 unterstützen.
- **Event-Erstellung:** `T(EventCreated)` MUSS binnen 30 Sek. nach `T(Booking)` gesetzt sein.
- **ICS-Zustellung:** E-Mail mit ICS-Datei binnen 60 Sek. nach `T(EventCreated)`.
- **Measurable:** Kalender-Buchungserfolg = `COUNT(T(EventCreated) IS NOT NULL) / COUNT(CONNECTED_QUALIFIED_BOOKED) ≥ 95 %`
- **Event-Felder:** `T(Booking)`, `T(EventCreated)`, `T(IcsDelivered)`

---

**FR-011: Reminder (T-24h, T-2h)**

- **Description:** System MUSS E-Mail-Reminder T-24h + (optional) SMS-Reminder T-2h versenden.
- **Reminder-Inhalt:** Termin-Details + Self-Service-Link (Reschedule/Cancel)
- **Measurable:** `COUNT(Reminder versandt T-24h) / COUNT(Appointments) ≥ 95 %`
- **Event-Felder:** `reminderSentTs` (Array: [T-24h, T-2h])

---

**FR-012: Warm-Handover (auf Wunsch/Unsicherheit)**

- **Description:** System MUSS Warm-Handover triggern bei:
  - Orchestrator-Unsicherheit (Confidence < Threshold, z. B. < 0,6)
  - Lead-Wunsch ("Ich möchte mit einem Menschen sprechen")
- **Kontext-Übermittlung:** Lead-Summary, Einwände, Gesprächsverlauf (max. 500 Zeichen)
- **Measurable:** Handover-SLA P90 ≤ 10 Min. (Business-Hours), Handover-Conversion > 50 %
- **Event-Felder:** `handoverStatus`, `T(Handover-Request)`, `T(Human-Contact)`, `kbConfidence`

---

### 3.3 Reporting & Monitoring

**FR-013: Live-KPI-Dashboard**

- **Description:** System MUSS Dashboard mit North Star + 4 Guardrails + Operational KPIs bereitstellen (Refresh ≤ 5 Min.).
- **KPIs:**
  - North Star: Meetings/1.000 Leads (14d-Rolling)
  - Guardrail 1: 48h-Kontaktquote (täglich)
  - Guardrail 2: No-Show-Rate (wöchentlich)
  - Guardrail 3: Cost-per-Meeting (monatlich, Trend wöchentlich)
  - Guardrail 4: Opt-Out-Fehlgriffe (täglich)
  - Operational: Durchsatz, Connect-Rate, Avg. Talk-Time, Retry-Success-Rate
- **Measurable:** Dashboard-Latency (User-Click → Daten-Anzeige) P95 < 2s
- **Event-Felder:** Alle Event-Schema-v1-Felder

---

**FR-014: Alarme (Guardrail-Verletzungen)**

- **Description:** System MUSS Alarme auslösen bei Guardrail-Verletzungen (E-Mail + Dashboard-Badge).
- **Alarm-Trigger:**
  - 48h-Kontakt < 30 % an 3 aufeinanderfolgenden Tagen
  - No-Show ≥ 20 % über 2 Wochen
  - Cost-per-Meeting > 80 € über 4 Wochen ODER +20 % WoW
  - Opt-Out-Fehlgriffe > 0,5 % an 1 Tag → sofortiger Kampagnen-Stopp
- **Measurable:** `COUNT(Alarme versandt binnen 5 Min. nach Trigger) / COUNT(Trigger) ≥ 95 %`
- **Event-Felder:** (Custom-Event: `alarmType`, `alarmTs`, `threshold`, `currentValue`)

---

## 4. Non-Functional Requirements (NFR)

### 4.1 Performance & Latency

**NFR-001: STT-Latenz**

- **Requirement:** Streaming-STT MUSS P95 < 500ms, P99 < 700ms erreichen (WebSocket-Latenz: Audio-Chunk → Transcript).
- **Measurable:** `PERCENTILE(T(Audio-Chunk received) → T(Transcript emitted), [95, 99])`
- **Acceptance:** P95 < 500ms ✅, P99 < 700ms ✅

---

**NFR-002: Orchestrator-Latenz**

- **Requirement:** LLM-Orchestrator MUSS P50 < 1s, P95 < 1,5s, P99 < 2,5s erreichen (`T(STT-Final) → T(LLM-Response-Start)`).
- **Measurable:** `PERCENTILE(T(STT-Final) → T(LLM-Response-Start), [50, 95, 99])`
- **Acceptance:** P50 < 1s ✅, P95 < 1,5s ✅, P99 < 2,5s ✅

---

**NFR-003: KB-Query-Latenz**

- **Requirement:** RAG-Query (`fetchKBAnswer`) MUSS P95 < 1s erreichen.
- **Measurable:** `PERCENTILE(T(Query-Start) → T(Query-Response), 95)`
- **Acceptance:** P95 < 1s ✅

---

**NFR-004: Warm-Handover-SLA**

- **Requirement:** SDR/BDR-Kontakt MUSS P90 ≤ 10 Min. erreichen (Business-Hours Mo–Fr 8–18h CET).
- **Measurable:** `PERCENTILE(T(Handover-Request) → T(Human-Contact), 90)` (nur Business-Hours)
- **Acceptance:** P90 ≤ 10 Min. ✅

---

### 4.2 Availability & Reliability

**NFR-005: Uptime/SLA**

- **Requirement:** System MUSS monatliche Uptime ≥ 99,5 % erreichen (SLA Mid-Market).
- **Definition:** Uptime = Call-Initiierung + Kalender-Sync + DNC-Check verfügbar.
- **Measurable:** `SUM(Uptime-Minutes) / SUM(Total-Minutes-in-Month) ≥ 99,5 %`
- **Acceptance:** Uptime ≥ 99,5 % ✅ (monatlich)

---

**NFR-006: SLO (Service-Level Objective)**

- **Requirement:** System MUSS Rolling-7d-Uptime ≥ 99,0 % erreichen (Error-Budget: 1 % = ~100 Min./Woche).
- **Error-Budget-Policy:** Bei < 99,0 % über 7 Tage → Feature-Freeze, nur Bug-Fixes.
- **Measurable:** `SUM(Uptime-Minutes-Last-7d) / (7 * 24 * 60) ≥ 99,0 %`
- **Acceptance:** SLO ≥ 99,0 % (Rolling-7d) ✅

---

**NFR-007: Durchsatz (Leads/Tag/Tenant)**

- **Requirement MVP:** System MUSS ≥ 2.000 Leads/Tag/Tenant verarbeiten.
- **Requirement @M6 (Monat 6 ab MVP-Launch):** ≥ 10.000 Leads/Tag/Tenant (horizontale Worker-Skalierung).
- **Measurable:** `COUNT(Calls initiated) / Tenant / Day`
- **Acceptance:** MVP ≥ 2.000 ✅, @M6 ≥ 10.000 ✅

---

### 4.3 Security & Privacy

**NFR-008: Multi-Tenant-Isolation**

- **Requirement:** System MUSS RLS (Row-Level Security) für Leads, KB, Events erzwingen (Tenant-ID-Filter auf DB-Ebene).
- **Penetration-Test:** Kein Cross-Tenant-Datenleak vor Go-Live.
- **Measurable:** Penetration-Test-Report: 0 kritische Findings ✅
- **Acceptance:** Isolation verified ✅

---

**NFR-009: Daten-Verschlüsselung**

- **Requirement:** System MUSS Daten at-rest (AES-256) + in-transit (TLS 1.3) verschlüsseln.
- **Scope:** Leads, KB-Dokumente, Events, Secrets (API-Keys, OAuth-Tokens)
- **Measurable:** Encryption-Audit (alle DB-Tables + S3-Buckets verschlüsselt)
- **Acceptance:** 100 % Verschlüsselung ✅

---

**NFR-010: DPA (Data Processing Agreement)**

- **Requirement:** System MUSS DPA-Gate im Onboarding erzwingen (kein Go-Live ohne signed DPA).
- **Template:** DACH-Standard-DPA (vorvalidiert mit Rechtsberatung)
- **Measurable:** `COUNT(Tenants mit signed DPA) / COUNT(Active Tenants) = 100 %`
- **Acceptance:** DPA-Abschlussquote 100 % ✅

---

**NFR-011: Audit-Trail-Vollständigkeit**

- **Requirement:** System MUSS 100 % Event-Vollständigkeit garantieren (Event-Sourcing mit Integrity-Hashes).
- **Scope:** Calls, Opt-Outs, Termine, Policy-Änderungen, Handovers
- **Measurable:** `COUNT(Events logged) / COUNT(Events expected) = 100 %`
- **Acceptance:** Vollständigkeit 100 % ✅ (täglich geprüft)

---

## 5. Compliance Requirements (CR)

**CR-001: Opt-Out-Processing-Latency**

- **Requirement:** System MUSS Opt-Out binnen P95 < 5 Min. verarbeiten (`T(optOutTs) → T(dncUpdateConfirmedTs)`).
- **Measurable:** `PERCENTILE(dncUpdateConfirmedTs - optOutTs, 95) < 5 Min.`
- **Acceptance:** P95 < 5 Min. ✅
- **Alarm:** P95 > 10 Min. → Eskalation

---

**CR-002: Opt-Out-Fehlgriffe**

- **Requirement:** System MUSS Opt-Out-Fehlgriffe ≤ 0,5 % halten (täglich).
- **Measurable:** `COUNT(Call placed & Lead in DNC at T(CallStart)) / Total Calls ≤ 0,5 %`
- **Acceptance:** ≤ 0,5 % ✅
- **Alarm:** > 0,5 % an 1 Tag → sofortiger Kampagnen-Stopp + Root-Cause

---

**CR-003: KI-Disclosure-Coverage**

- **Requirement:** System MUSS bei 100 % der `['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']`-Calls Disclosure spielen.
- **Measurable:** `COUNT(disclosureFlag=true) / COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']) = 100 %`
- **Acceptance:** 100 % ✅
- **Alarm:** Disclosure-Miss ≥ 0,1 % an 1 Tag → Kampagnen-Stopp

---

**CR-004: DNC-Check-Coverage**

- **Requirement:** System MUSS bei 100 % der Dial-Attempts DNC-Check durchführen.
- **Measurable:** `COUNT(dncCheckTs IS NOT NULL AND dncCheckTs < T(CallStart)) / COUNT(Dial Attempts) = 100 %`
- **Acceptance:** 100 % ✅
- **Alarm:** < 100 % → sofortiger Stopp

---

**CR-005: Termin-Lead-Time-Compliance**

- **Requirement:** System MUSS ≥ 98 % Termine mit ≥48h Lead-Time buchen (ohne `overrideFlag=true`).
- **Measurable:** `COUNT(Appointments ≥48h WHERE overrideFlag=false) / COUNT(Appointments) ≥ 98 %` + Ausnahme-Zähler: `COUNT(Appointments <48h WITH overrideFlag=true AND consentDocumented=true) / COUNT(Appointments) ≤ 2 %`
- **Acceptance:** ≥ 98 % ✅
- **Alarm:** < 95 % → Manual-Review + Bug-Fix

---

**CR-006: Recording-Consent-Coverage (falls Recording aktiviert)**

- **Requirement:** System MUSS bei ≥ 99,9 % der Calls mit `recordingEnabled=true` Consent dokumentieren.
- **Measurable:** `COUNT(recordingConsent=true OR recordingEnabled=false) / COUNT(Calls) ≥ 99,9 %`
- **Acceptance:** ≥ 99,9 % ✅
- **Alarm:** < 99,0 % → Consent-Flow-Review

---

## 6. Traceability Matrix

| **User Story** | **FR/NFR/CR** | **KPI / Guardrail** | **Event-Felder** | **Experiment** |
|----------------|---------------|---------------------|------------------|----------------|
| US-001 (CSV-Upload + DNC-Check) | FR-001, FR-006, CR-002 | Opt-Out-Fehlgriffe ≤ 0,5 % (Guardrail 4) | `dncCheckTs`, `leadIngestionTs`, `outcome='OPT_OUT'` | — |
| US-002 (Retry-Logik) | FR-002, FR-003 | 48h-Kontaktquote 35–50 % (Guardrail 1), Retry-Success-Rate ≥ 15 % | `attempt`, `outcome='NO_ANSWER'`, `T(CallStart)`, `leadTimezone` | Experiment 2 (Retry-Backoff 3–4h vs. 5–6h) |
| US-003 (KI-Disclosure) | FR-007, CR-003 | KI-Disclosure 100 %, Disclosure-Miss ≤ 0,1 % | `disclosureFlag`, `outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']` | — |
| US-004 (RAG + Zitierpflicht) | FR-008, NFR-003 | KB-Quality-Score ≥ 80 %, Handover-Conversion > 50 % | `kbQueryTs`, `kbConfidence`, `handoverStatus` | — |
| US-005 (Terminbuchung ≥48h) | FR-009, CR-005 | Termin-Lead-Time-Compliance ≥ 98 %, No-Show < 15 % (Guardrail 2) | `T(Booking)`, `overrideFlag`, `consentDocumented`, `leadIngestionTs` | — |
| US-006 (Kalender-Sync + Reminder) | FR-010, FR-011 | Kalender-Buchungserfolg ≥ 95 %, Kalender-Annahme ≥ 85 %, No-Show < 15 % | `T(Booking)`, `T(IcsDelivered)`, `T(EventCreated)`, `T(EventAccepted)`, `reminderSentTs` | — |
| US-007 (Opt-Out-Processing) | FR-006, CR-001, CR-002 | Opt-Out-Latency < 5 Min. P95, Opt-Out-Fehlgriffe ≤ 0,5 % | `optOutTs`, `dncUpdateConfirmedTs`, `outcome='OPT_OUT'` | — |
| US-008 (Warm-Handover) | FR-012, NFR-004 | Handover-SLA P90 ≤ 10 Min., Handover-Conversion > 50 % | `handoverStatus`, `T(Handover-Request)`, `T(Human-Contact)`, `kbConfidence` | — |
| US-009 (Dashboard + Guardrails) | FR-013, FR-014 | North Star ≥ 20 Meetings/1.000 Leads, Guardrails 1–4 | Alle Event-Schema-v1-Felder | — |

---

## 7. Open Questions / Risks

### 7.1 Open Questions (zu klären vor Build)

1. **Provider-Selection (Telephony):**
   - Welche 2 Provider für MVP? (z. B. Twilio + Vonage?)
   - SLA-Garantien? Failover-Mechanismus (DNS-basiert oder Code-Failover)?

2. **LLM-Provider:**
   - Welches LLM für Orchestrator? (GPT-4, Claude-3.5-Sonnet, Gemini-Pro?)
   - Fallback bei Rate-Limits? (Multi-Provider-Hedging?)

3. **STT/TTS-Provider:**
   - Welche Provider für DE-Sprache? (Deepgram, AssemblyAI für STT; ElevenLabs, Azure TTS?)
   - Voice-Cloning erlaubt? (ethische/rechtliche Klärung)

4. **Kalender-Integration-Scope:**
   - Calendly zusätzlich zu Google/Microsoft? (APIs verfügbar?)
   - Round-Robin-Zuweisung im MVP oder Post-MVP?

5. **DNC-Liste-Quellen:**
   - Robinson-Liste DE (Opt-In kostenpflichtig?), Tenant-eigene DNC, System-globale DNC?
   - Update-Frequenz DNC-Liste? (täglich, stündlich?)

6. **Feiertag-DB:**
   - Statisch (Config-File) oder API (z. B. Feiertage-API DE)?
   - Update-Prozess bei neuen Feiertagen?

7. **Handover-Notification:**
   - E-Mail + Dashboard-Alert ausreichend? SMS/Slack-Integration gewünscht?
   - Routing-Logik: Round-Robin, Skill-basiert, oder Manual-Assignment?

8. **Cost-Tracking-Granularität:**
   - Pro Call oder aggregiert (Batch-Level)?
   - Real-Time oder Delayed (T+1h)?

9. **Experiment-Framework:**
   - A/B-Test-Infrastruktur (Feature-Flags?) oder manuelle Splits?
   - Statistik-Tool (intern oder extern, z. B. Optimizely)?

10. **Compliance-Audit-Frequenz:**
    - Täglich automatisiert ausreichend oder zusätzlich wöchentlich manuell?
    - Externer Audit vor Go-Live (Rechtsberatung, DSGVO-Experte)?

---

### 7.2 Risks (vor/während Build)

| **Risk** | **Probability** | **Impact** | **Mitigation** |
|----------|-----------------|------------|----------------|
| **Provider-Ausfall (Telephony)** führt zu 0 % Uptime | Medium | High | Multi-Provider-Failover (FR-005); SLA ≥ 99,9 % vertraglich vereinbaren |
| **LLM-Rate-Limits** blockieren Orchestrator → Calls scheitern | Medium | High | Multi-Provider-Hedging (GPT-4 + Claude-3.5); Request-Batching + Retry-Exponential-Backoff |
| **STT-Latenz > 500ms P95** verfehlt NFR-001 | Medium | Medium | Provider-Benchmark vor MVP (Deepgram, AssemblyAI); Fallback-Provider |
| **Cost-per-Meeting > 80 €** (Ziel 50–70 €) | High | Medium | Wöchentliches Cost-Tracking (FR-013); Prompt-Optimierung (weniger LLM-Turns); Provider-Wechsel bei Bedarf |
| **Terminrate < 1 %** (branchenabhängig) | Medium | High | Vertical-Segmentierung (Telekom/Solar/B2B-SaaS); A/B-Test Branchen-Templates; frühes Kundenfeedback (Woche 2–6) |
| **No-Show > 15 %** trotz 48h-Regel + Reminder | Medium | Medium | Cohorten-Vergleich (mit/ohne Reminder); Branchenvergleich; Saisonalität (Q4 vs. Q1) |
| **Handover-Conversion < 50 %** (Baseline 20–30 %) | Medium | Medium | SDR/BDR-Schulung (Woche 1); A/B-Test Kontext-Format (kurz vs. ausführlich); SLA-Tracking |
| **DPA-Verzögerung** durch Tenant-Legal-Review → Go-Live-Verzug | High | Medium | DPA-Template vorvalidiert (Rechtsberatung); automatisiertes DocuSign; Eskalationspfad bei Verzögerung > 5 Tage |
| **Cross-Tenant-Datenleak** (Security-Breach) | Low | Critical | RLS (Row-Level Security) auf DB-Ebene (NFR-008); Penetration-Test vor Go-Live; Bug-Bounty-Programm |
| **Opt-Out-Fehlgriffe > 0,5 %** → Compliance-Alarm + Kampagnen-Stopp | Low | High | DNC-Check 100 % Coverage (FR-006); Race-Condition-Tests (Opt-Out während Call); täglich Audit |

---

## 8. Appendix: Scope-Schnitt-Optionen (A/B/C)

**Context:** PRD-Draft umfasst ~40 FRs + 11 NFRs + 6 CRs. Für MVP ggf. zu umfangreich (Time-to-Market vs. Feature-Vollständigkeit).

### Option A: "Full MVP" (wie oben)

- **Scope:** Alle FR-001–FR-014, NFR-001–NFR-011, CR-001–CR-006
- **Time-to-Market:** 6–9 Monate (volles Team: 5 Devs + 1 QA + 1 PM)
- **Pros:** Alle Guardrails + North Star messbar; Compliance-ready (DPA, DNC, Disclosure 100 %); A/B-Tests (Experimente 1–3) möglich
- **Cons:** Längere Time-to-Market; höheres Risiko (mehr Features = mehr Bugs)

### Option B: "Core MVP" (reduziert)

- **Scope-Reduktion:**
  - **Out:** Warm-Handover (FR-012, NFR-004) → Post-MVP
  - **Out:** Kalender-Annahme-Tracking (`T(EventAccepted)`) → Post-MVP
  - **Out:** Experiment-Framework (A/B-Tests) → Post-MVP
  - **Simplified:** Reminder nur T-24h (kein T-2h SMS)
  - **Keep:** DNC 100 %, Disclosure 100 %, 48h-Regel, Retry-Logik, Kalender-Sync (ICS)
- **Time-to-Market:** 4–6 Monate
- **Pros:** Schnelleres Go-Live; Fokus auf Kern-Compliance + Terminbuchung
- **Cons:** Handover-Conversion nicht messbar (Guardrail fehlt); keine A/B-Tests → langsamer Learning-Loop

### Option C: "Minimal Viable Product" (ultra-lean)

- **Scope-Reduktion:**
  - **Out:** Warm-Handover, Kalender-Annahme, Experimente (wie Option B)
  - **Out:** Multi-Provider-Failover (nur 1 Provider MVP)
  - **Out:** KB-Quality-Score (nur Upload + RAG, kein Coverage-Check)
  - **Out:** Live-KPI-Dashboard (nur wöchentlicher Report via E-Mail)
  - **Simplified:** Retry nur 2 Attempts (T+4h, kein T+2d)
  - **Keep:** DNC 100 %, Disclosure 100 %, 48h-Regel, Kalender-Sync (ICS), Reminder T-24h
- **Time-to-Market:** 3–4 Monate
- **Pros:** Ultra-schnelles Go-Live; minimales Team (3 Devs + 1 QA)
- **Cons:** Keine Echtzeit-Metriken → schlechte Observability; Single-Provider-Risk (Uptime-Abhängigkeit); kein Failover

---

**Empfehlung (Analyst-Perspektive):**
→ **Option B ("Core MVP")** als Sweet-Spot: 4–6 Monate Time-to-Market, Compliance-ready (DPA, DNC, Disclosure), Kern-Features (Retry, 48h-Regel, Kalender), Guardrails 1–4 messbar; Warm-Handover + A/B-Tests Post-MVP (nach Monat 3–4 nachrüsten).

---

## Appendix A: Event-Schema v1

**Alle KPIs und Requirements basieren auf Event-Schema v1** (Event-Sourcing-Format):

```
Fields (Auswahl):
- outcome: ['CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED',
            'CONNECTED_QUALIFIED_CALLBACK', 'VOICEMAIL', 'NO_ANSWER',
            'OPT_OUT', 'CALL_BACK_LATER', 'TECHNICAL_FAILURE']
- attempt: 1, 2, 3
- T(CallStart): Timestamp Dial-Beginn
- T(FirstConnected): Timestamp erste erfolgreiche Gesprächsverbindung
- T(Booking): Timestamp Terminbuchung (ICS-Generierung)
- T(IcsDelivered): Timestamp ICS-Zustellung
- T(EventCreated): Timestamp Kalendereintrag erstellt
- T(EventAccepted): Timestamp ACCEPTED-Status vom Teilnehmer
- disclosureFlag: boolean (KI-Transparenz-Ansage gespielt)
- dncCheckTs: Timestamp DNC-Check vor Dial
- optOutTs: Timestamp Opt-Out-Eingang
- dncUpdateConfirmedTs: Timestamp DNC-Liste aktualisiert & wirksam
- leadIngestionTs: T(Ingestion)
- leadTimezone: CET/CEST (MVP: DACH)
```

**Wichtig:** `TECHNICAL_FAILURE` wird NIEMALS als `CONNECTED_QUALIFIED_BOOKED`, `CONNECTED_DISQUALIFIED`, `CONNECTED_QUALIFIED_CALLBACK` gezählt und erscheint nur in Denominator "Dial Attempts" (Fehleranalyse), nicht in Erfolgszählern (Connect-Rate, Kontaktquote).

---

**Ende PRD v0.2 (FINAL).**
