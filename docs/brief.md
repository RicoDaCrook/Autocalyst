# Project Brief: Autocalyst

## Executive Summary

**Autocalyst** ist eine vollautonome AI-Outbound-Calling-Plattform für den B2B-Vertrieb. Sie ruft große Lead-Listen (z. B. 2.000 CSV/XLSX-Kontakte) automatisiert an, qualifiziert sie und bucht selbstständig Kundentermine – standardmäßig mindestens 48 Stunden in der Zukunft; frühere Termine nur bei ausdrücklichem Wunsch des Interessenten. Ziel ist, aus großen Lead-Batches verlässlich eine definierte Zahl qualifizierter Termine zu generieren (z. B. ~20/2.000) – der menschliche Vertrieb übernimmt anschließend das Gespräch vor Ort oder per Video.

**Problem:** B2B-Teams verlieren viel Zeit in repetitiver Kaltakquise, Voicemails und Terminabstimmungen. Ein signifikanter Teil großer Lead-Batches wird nie erreicht; Qualität ist inkonsistent, Kapazitäten sind begrenzt.

**Lösung:** Autocalyst automatisiert den gesamten Outbound-Prozess via Voice-KI (STT/TTS + LLM-Orchestrator) mit kontextsensitiver Gesprächsführung, Einwandbehandlung und direkter Terminbuchung in Unternehmenskalendern. Als Multi-Tenant-SaaS lädt jede Firma ihre Wissensbasis (Produktinfos, Pitches, Compliance-Vorgaben, Website-Inhalte) hoch; die KI spricht dadurch markenkonform und fachlich korrekt. Ein konfigurierbarer Fallback (Warm-Handover) zu einem Menschen ist jederzeit möglich (z. B. bei Unsicherheit oder komplexen Fällen).

**Zielmarkt:** B2B-Organisationen mit hohem Lead-Volumen, z. B. Telekom-Partner (Vodafone), Energie/Solar/Wärmepumpen, B2B-SaaS, spezialisierte Services.

**Wertversprechen:** Planbare Termin-Outcomes aus großen Lead-Mengen, 80 %+ Zeiteinsparung bei Qualifizierung und deutlich höhere Kontakt-/Konversionsraten durch konsistente, skalierbare KI-Gespräche – bei strikter Einhaltung von DSGVO/UWG/TTDSG (Opt-Out/DNC, identifizierbare Caller-ID, Zeitfenster, Aufzeichnung standardmäßig AUS).

---

## Problem Statement

### Aktuelle Situation & Schmerzpunkte

B2B-Vertriebsorganisationen investieren viel in Leads (Kauf/Marketing/Events), scheitern aber systematisch an der schnellen, konsistenten Qualifizierung und Terminvereinbarung – unter Einhaltung rechtlicher Grenzen (DSGVO/UWG/TTDSG, DNC/Opt-Out, Zeitfenster).

- **Manuelle Überlastung:** 60–70 % der Zeit gehen für Outbound, Voicemails und Termin-Ping-Pong drauf; Closing leidet.
- **Niedrige Kontaktquote & langsamer Erstkontakt:** Aus 2.000 Leads werden nur ~10–20 % binnen 48 h erreicht; Erstkontakt oft erst nach 5–14 Tagen → Lead-Wert sinkt drastisch.
- **Inkonsistente Qualifizierung:** Fragen & Einwände werden unvollständig behandelt; Outcome-Codes uneinheitlich.
- **Kalender als Bottleneck:** Selbst bei Interesse scheitert die Terminierung an Abstimmungen. Termine <48 h führen zu No-Show/Ressourcenchaos.
- **Compliance-Reibung:** DNC-/Opt-Out-Listen, Ruhezeiten und identifizierbare Caller-ID müssen strikt eingehalten werden; Aufzeichnung ist heikel (default OFF).
- **Skalierungslimit:** Mehr Leads ⇒ linear mehr Agents ⇒ steigende Kosten; Call-Pacing, Provider-Limits und Feiertage bremsen zusätzlich.

### Quantifizierbare Auswirkungen (Baseline → Ziel)

- **Kontaktquote binnen 48 h:** 10–20 % → 35–50 %
- **Terminquote aus Gesamt-Leads:** ~1 % (z. B. 20/2.000) → 1–3 % (branchenabhängig)
- **No-Show-Rate:** 25–40 % → <15 % durch ≥48 h-Regel + Double-Confirm/Reminder
- **Time-to-First-Contact:** 5–14 Tage → <24–48 h
- **Kosten:** 60–70 % Agentenzeit für Qualifizierung → <20 % (Fokus aufs Closing)

### Warum bestehende Lösungen zu kurz greifen

- **Klassische Auto-Dialer:** Wählen automatisch, aber benötigen menschliche Agents pro Gespräch – keine echte Skalierung.
- **Einfache IVR/Chatbots:** Statisch, wenig Kontext, scheitern bei Einwänden/Quali-Fragen.
- **Generische KI-Voice:** Nicht B2B-spezifisch; ohne firmeneigene Wissensbasis/Compliance/48 h-Terminkonzept; oft schwer zu betreiben je Tenant.
- **Outsourcing-Callcenter:** Teuer, langes Onboarding, Qualitätsprobleme bei komplexen Produkten, DSGVO-Risiko (Datenexport).

### Dringlichkeit & strategische Bedeutung

- **48 h sind das „goldene Fenster"** – wer später anruft, verliert Leads an Wettbewerber.
- **Fachkräftemangel** erhöht Druck zur Automatisierung.
- **Compliance ist Differenzierungsmerkmal:** rechtskonforme Autonomie statt „grauer" Robocalls.
- **ROI ist klar messbar** (Kosten/Termin, Kontaktquote, No-Show) – schnelle Entscheidungen bei nachweisbarem Nutzen.

---

## Proposed Solution

### Kernkonzept

**Autocalyst** ist eine Multi-Tenant-SaaS, die den Outbound-Qualifizierungsprozess vollautonom ausführt: Lead-Ingestion → Anruf → kontextsensitive Gesprächsführung (RAG) → Terminbuchung (≥48 h) → Bestätigung/Reminder – mit harten Compliance-Guardrails und Warm-Handover bei Unsicherheit.

### 1) Lead-Ingestion & Orchestration

- CSV/XLSX-Upload mit Feldmapping, Validierung, Dedupe; Bulk-Import via API
- Scheduler mit Zeitfenstern (nach Lead-Timezone), Feiertagen und Ruhezeiten; Retry-Logik (T+3–4 h, T+2 d) mit Max-Versuchen; Queue-Priorisierung (frische Leads zuerst)
- Call-Pacing/Rate-Limits pro Tenant; Multi-Provider-Failover (Telephony)

### 2) Voice-KI-Pipeline (STT ↔ Orchestrator ↔ TTS)

- Streaming-STT (Latenz-Ziel < 500 ms) mit Barge-in
- LLM-Orchestrator nutzt RAG (Tenant-KB) und Tool-Calls: `lookupLead`, `updateOutcome`, `fetchKBAnswer`, `scheduleAppointment`, `checkDNC`
- TTS mit konfigurierbarer Stimme/Tonalität je Tenant; Unterbrechungen werden natürlich gehandhabt

### 3) Tenant-Wissensbasis (RAG)

- Upload (PDF/DOC/FAQ), Website-Ingest; Vektor-DB je Tenant; KB-Wizard + Qualitätscheck/Index-Jobs
- Zitierpflicht in Antworten; Blacklist verbotener Versprechen; A/B-Prompt-Varianten; Scorecards für Einwand-Handling

### 4) Autonome Terminbuchung

- Kalender-Integrationen (Google/Microsoft/Calendly); Round-Robin-Zuweisung optional
- **Standard:** Slots ≥48 h (konfigurierbar); 2–3 Vorschläge; Pufferzeiten; keine Randzeiten außer Wunsch
- Konflikt-Handling (soft/hard), Fallback: ICS per E-Mail; Self-Service-Reschedule/Cancel
- Bestätigung E-Mail/SMS mit ICS/Link; Reminder T-24h/T-2h; dokumentierter Consent für frühere Termine

### 5) Compliance & Safety by Design

- DNC/Robinson/Opt-Out vor jedem Call; Opt-Out sofort wirksam
- Transparenzhinweis (KI-Anruf) je Markt konfigurierbar; identifizierbare Caller-ID
- Recording standardmäßig AUS; Opt-in nur mit dokumentierter Rechtsgrundlage
- Policy-Engine je Land/Branche (Zeitfenster, Einwilligung/Legitimate Interest)
- Datenresidenz/PII-Minimierung, Verschlüsselung at-rest/in-transit, Aufbewahrungsfristen pro Tenant
- Warm-Handover zu Human-Agent bei Unsicherheit, heiklen Themen oder auf Wunsch

### 6) Outcome-Tracking, Reporting & Guardrails

- **Outcomes:** `CONNECTED_QUALIFIED_BOOKED`, `CONNECTED_DISQUALIFIED`, `VOICEMAIL`, `NO_ANSWER`, `OPT_OUT`, `CALL_BACK_LATER`
- **Live-KPIs:** Kontaktquote (48 h), Terminrate, Gesprächsdauer, Opt-Out, Time-to-First-Contact, No-Show
- Kosten-/Minuten-Kappung je Tenant; Budget-Alerts; Missbrauchs-Detektion (ungewöhnliche Peeks)
- Audit-Trail (Calls, Opt-Outs, Termine, Policy-Änderungen)

### Kern-Differenziatoren

- **RAG-gestützte, markenkonforme Gesprächsführung** pro Tenant statt generischer Voice-Bots
- **48-h-Terminregel mit Double-Confirm & Reminder** als No-Show-Senker, technisch erzwungen
- **Compliance-Guardrails und Policy-Engine** by default (DACH-tauglich), Warm-Handover
- **Multi-Tenant-Self-Service** mit Branchen-Templates & KB-Wizard → schnelles Onboarding

### Nicht-funktionale Ziele (MVP)

- **Latenz:** STT < 500 ms, Orchestrator-Antwort < 1 s (P50), < 1.5 s (P95)
- **Durchsatz:** ≥ 10k Leads/Tag/Tenant; horizontale Worker-Skalierung; Provider-Failover
- **Sicherheit:** RBAC, Mandanten-Trennung (RLS), verschlüsselte Secrets/Uploads; SIEM-Hooks
- **Beobachtbarkeit:** Tracing/Logs/Metriken; Fehlerbudgets & SLO-Alarme

### Acceptance Criteria (MVP, Auszug)

- ✅ Keine Termine <48 h ohne expliziten Wunsch; Consent wird im Termin protokolliert
- ✅ DNC/Opt-Out wird vor JEDEM Call geprüft; Opt-Out sofort wirksam; keine weitere Kontaktaufnahme
- ✅ Jeder gebuchte Termin erzeugt ICS + Bestätigung + Reminder; Konflikte werden korrekt gehandelt
- ✅ Bei Orchestrator-Unsicherheit erfolgt Warm-Handover; verbotene Zusagen werden nie getroffen
- ✅ RAG liefert Quelle/Zitat je heiklem Fakt; Halluzinations-Filter aktiv
- ✅ Kostenkappung je Tenant greift; Rate-Limits & Pacing verhindern Provider-Blocks

---

## Target Users

### 🎯 ICP-Übersicht
- **Primary ICP (Mid-Market B2B):** 20–500 MA, Vertrieb 5–50, DACH (DE/AT/CH). Branchen: Telekom-Partner (z. B. Vodafone), Energie/Solar/Wärmepumpen, B2B-SaaS, IT/Managed Services. **Lead-Volumen: 2k–50k/Monat.**
- **Secondary ICP (Enterprise B2B – Post-MVP):** 500+ MA, dedizierte SDR/BDR-Teams (20–100), **Lead-Volumen ≥50k/Monat** und/oder **Security-Requirements** (SSO/SAML, SOC2/ISO-27001, dedizierte SLA), tiefe CRM-Integrationen.
- **Tertiary (Agenturen/BPO – Post-MVP):** White-Label, Multi-Mandanten-Billing, Agency-Dashboards. **Nicht im MVP-Scope.**

**Mid-Market → Enterprise (Schwellwert):** **Enterprise-Tier ab:** `≥50k Leads/Monat` **oder** `SSO/SAML` **oder** `SOC2/ISO-Pfad/Security-Audit` **oder** `dedizierte SLA`.
**Go-to-Market MVP:** Fokus auf **Mid-Market (DACH, DE-only)**; Enterprise ab Post-MVP (6–12 Monate).

> **Hinweis zur Rolle SDR/BDR:** **Secondary Users = Nutzerrolle** innerhalb Primary/Secondary ICP (Warm-Handover-Empfänger), **keine** eigene Buyer-Persona.

---

### 👥 Buying Committee (Rollen)
- **Economic Buyer:** VP/Head of Sales (Mid-Market) · Director/VP Sales Dev (Enterprise). **Ziele:** ROI, Cost-per-Meeting, Time-to-Value.
- **Champion:** Sales Ops / RevOps. **Ziele:** Routing, Metriken, Playbooks, Onboarding-Effizienz.
- **Technical Gatekeeper:** IT/Security. **Ziele:** DSGVO/DPA, EU-Datenresidenz, SSO/SAML (Enterprise).
- **Legal/Compliance:** **Prüft** Transparenzhinweis (KI-Anruf), Zeitfenster/DNC/Opt-Out, Rechtsgrundlage Recording (Default **OFF**), Aufbewahrungsfristen.
- **Primary Users:** **Autocalyst Admins** (Tenant-Konfiguration).
- **Secondary Users:** **SDR/BDR** (Warm-Handover-Empfänger).

---

### ✅ Jobs-to-be-Done (Primary ICP)
1) **Binnen 48 h** möglichst viele Leads **erreichen & qualifizieren** — ohne zusätzliche SDR-Köpfe.
2) **Planbare Termine** (Standard **≥48 h** Lead-Time), **No-Shows senken** (Double-Confirm/Reminder).
3) **Rechtskonform skalieren:** DNC/Opt-Out/Caller-ID/Zeitzonen by default, Audit-Trail.

**JTBD (Secondary Users – SDR/BDR, Warm-Handover):**
- Qualifizierte Leads mit **vollständigem Kontext** übernehmen (Kurz-Zusammenfassung, Einwände, Termin-Details).
- Lead sofort weiterbearbeiten (Notizen/CRM-Sync), **Handover-Conversion** messen.
  *Baseline Handover-Conversion:* **20–30 %** → *Ziel-Hypothese:* **>50 %** (zu validieren).

---

### 📊 Ziel-KPIs (Mid-Market, Baseline → Ziel)
| Metrik                      | Baseline (manuell) | Ziel (Autocalyst)                           |
|----------------------------|--------------------|---------------------------------------------|
| Kontaktquote (binnen 48 h) | 10–20 %            | **35–50 %**                                 |
| Terminrate (gesamt)        | ~1 %               | **1–3 %** (branchenabhängig)                |
| No-Show-Rate               | 25–40 %            | **<15 %** (≥48 h + Reminder)                |
| Time-to-First-Contact      | 5–14 Tage          | **<24–48 h**                                |
| Agentenzeit Qualifizierung | 60–70 %            | **<20 %** (Fokus auf Closing)               |
| Cost-per-Meeting           | **150–200 €**      | **50–70 €** *(Ziel-Hypothese; zu validieren)* |

**Operational KPIs (täglich/wöchentlich):** Calls/Tag, Connect-Rate %, Avg. Talk-Time, Retry-Success-Rate (Attempts 2–3 nach erstem Fehlversuch), Opt-Out-Rate (Ziel ≤ 0,5 %).

---

### 🧩 Workflows & Onboarding (Primary)
- **Aktuelle Workflows:** Lead-Listen (2k–50k/Monat); CRM-Verteilung (HubSpot/Pipedrive/Salesforce); Call-Quotas; Tracking in Excel/CRM.
- **Zeitzonen & Feiertage:** Lead-Zeitzone aus Vorwahl/PLZ; Anrufe nur in lokalen Geschäftszeiten (Standard 08–17 Uhr), Feiertage pro Bundesland/Land (MVP: DACH).*
- **Onboarding-Assistent:** KB-Wizard (PDF/DOC/URLs), Branchen-Templates (Telekom/Solar/B2B-SaaS), Policy-Setup (Zeitfenster, **min_lead_time=48h**, DNC/Opt-Out-Upload), **Sandbox-Testkampagne** (10–20 Leads, Simulation, keine Live-Calls).
- **Onboarding-Ziel:** Setup → KB → Testkampagne → **Go-Live in 3–5 Tagen** (bei vorbereiteter Wissensbasis), **bis 10 Tage** wenn KB neu erstellt werden muss.
- **DPA (Auftragsverarbeitung) für alle Tenants obligatorisch vor Go-Live**; bei Enterprise zusätzlich kundenspezifische DPA-Anpassungen & Security-Questionnaire.

*_Technische Zuordnung (DE/AT/CH: Vorwahl/PLZ; AT/CH abweichende Verwaltungsebenen) wird im Abschnitt 'Technical Considerations' präzisiert._

---

### 😖 Pain Points (verdichtet)
Erreichbarkeit/Timing, Termin-Ping-Pong, inkonsistente Qualifizierung, Compliance-Risiko (DNC/Opt-Out/Recording), Pacing/Provider-Limits bei hohen Volumina.

---

### 🛡️ Compliance-Sensitivität je Segment
- **Mid-Market:** „Rechtssicher by default", schnelle Inbetriebnahme, EU-Datenhaltung.
- **Enterprise:** SOC2/ISO-Pfad, SSO/SAML, differenzierte RBAC, dedizierte Audit-Exports, Datenresidenz-Garantien, SLA ≥ 99,5 % Uptime.

---

### ⛔ Anti-Personas (nicht im MVP – Top 3)
- **B2C-Robocalls** (Privathaushalte).
- **Pharma-Detailing** an Ärzte (Spezial-Compliance erforderlich).
- **Finanzberatung mit Anlageberatungspflicht** (WpHG/MiFID II).
*Weitere Beispiele in Appendix „Detaillierte Anti-Personas".*

---

### 🧭 Secondary ICP (Enterprise) – Referenz
Kurzreferenz (Details in Appendix): Multi-Touch-Sequences, Auto-Dialer-Ecosystem, granulare Metriken; Pain Points: SDR-Attrition, Provider-Pacing, DNC-Skalierung; Ziele: ≥99,5 % Uptime, ≤0,5 % Opt-Out-Fehlgriffe, validierte Cost-per-Meeting 50–70 €; Kaufkriterien: SLA, API-first/SSO/SAML, Dedicated CSM.

---

## Goals & Success Metrics

### 🔧 Event-Schema-Basis

**Alle KPIs basieren auf Event-Schema v1** (Event-Sourcing-Format):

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

### 📘 Glossar (Definitionen für eindeutige Messung)

- **Kontakt:** Lead, bei dem innerhalb 48h ab `T(Ingestion)` ein Outcome in `['CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED', 'CONNECTED_QUALIFIED_CALLBACK']` erreicht wurde – **OHNE VOICEMAIL, OHNE TECHNICAL_FAILURE**. *(Strikte Definition: nur echte Gesprächsverbindung zählt.)*

- **Meeting:** Gebuchter Termin mit `Outcome = 'CONNECTED_QUALIFIED_BOOKED'` + `T(IcsDelivered) IS NOT NULL` + `T(EventCreated) IS NOT NULL`.

- **No-Show:** Meeting mit Status `NO_SHOW` (Teilnehmer erschien nicht binnen 15 Min. nach geplantem Start + kein Reschedule; Grace-Period: Termin-Datum + 24h).

- **Handover angenommen:** Warm-Handover, bei dem SDR/BDR den Transfer bestätigt hat (System-Flag `handoverStatus='HANDOVER_ACCEPTED'`); abgebrochene/nicht beantwortete Handovers **nicht** gezählt.

- **Accepted Event:** Kalenderereignis, bei dem Teilnehmer explizit „Zugesagt" klickt (Google/Outlook `status='ACCEPTED'`) binnen 24h nach `T(IcsDelivered)`.

- **Lead-lokale Zeitzone:** Alle zeitbasierten Metriken (48h-Kontakt, Geschäftszeiten, Retry-Timing) werden relativ zur Zeitzone des Leads berechnet (ermittelt aus Vorwahl/PLZ; MVP: DACH = CET/CEST).
  **Ausnahme:** Time-to-Revenue nutzt **Tenant-lokale Business-Hours** (CET/CEST, Mo–Fr 8–18h) als separate Metrik für Onboarding-Effizienz.

- **Business-Hours-Clock (für SLAs):** Mo–Fr, 8–18h CET/CEST; Wochenenden/Feiertage/Nächte ausgeschlossen (z. B. Warm-Handover-SLA, Time-to-Revenue).

**Outcome-Tokens (konsistent in allen Formeln):**
`CONNECTED_QUALIFIED_BOOKED` | `CONNECTED_DISQUALIFIED` | `CONNECTED_QUALIFIED_CALLBACK` | `VOICEMAIL` | `NO_ANSWER` | `OPT_OUT` | `CALL_BACK_LATER` | `TECHNICAL_FAILURE`

---

### 🎯 North Star Metric & Guardrails

**North Star Metric:**
**Qualified Meetings pro 1.000 Leads (innerhalb 14 Tage)**

- **Baseline (manuell):** ~10 Meetings/1.000 Leads (1 %)
- **Ziel (MVP, Monat 7):** **≥ 20 Meetings/1.000 Leads** (2 %; progressiv messbar)
- **Stretch-Ziel (Monat 12, branchenabhängig):** 20–30 Meetings/1.000 Leads (Telekom 25–30, Solar 18–25, B2B-SaaS 15–20)
- **Messmethode:**
  ```
  COUNT(outcome='CONNECTED_QUALIFIED_BOOKED'
        AND T(Booking) <= T(Ingestion) + 14 days)
  ────────────────────────────────────────────────────────
  Total Leads in Cohort / 1000
  ```
  *(Zeitzone: Lead-lokal; rollierender 14-Tage-Schnitt; Cohort = Leads mit gleichem Ingestion-Datum)*
- **Messintervall:** Wöchentlich (7-Tage-Rolling + 14-Tage-Cohort), monatliche Trendanalyse
- **Segmentierung:** Pro Vertical (Telekom/Solar/B2B-SaaS) + Tenant-Cohort (Startmonat)

---

**Guardrails (4):**

#### 1. **48h-Kontaktquote (strikte Definition: nur CONNECTED)**

- **Baseline:** 10–20 %
- **Zielbereich:** 35–50 %
- **Formel:**
  ```
  COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED', 'CONNECTED_QUALIFIED_CALLBACK']
        AND T(FirstConnected) <= T(Ingestion) + 48h)
  ──────────────────────────────────────────────────────────────────────────────────────────────────
  Total Leads in Cohort
  ```
  *(VOICEMAIL, TECHNICAL_FAILURE werden NICHT als Kontakt gezählt; nur echte Gesprächsverbindung. Denominator = alle Leads in Cohort; keine Ex-post-Exklusion)*
- **Messintervall:** Täglich (Lead-lokale Zeitzone)
- **Alarm:**
  - **Schwelle:** < 30 % an **3 aufeinanderfolgenden Tagen** → Eskalation (Check: Retry-Logik, Provider-Ausfälle, Zeitfenster-Konfiguration)
  - **Trend-Alarm:** Abfall > 15 % WoW → Review Call-Pacing + DNC-Filter

---

#### 2. **No-Show-Rate**

- **Baseline:** 25–40 %
- **Ziel:** **< 15 %**
- **Formel:**
  ```
  COUNT(meetingStatus='NO_SHOW')
  ──────────────────────────────────────────────────────────────────────
  COUNT(outcome='CONNECTED_QUALIFIED_BOOKED'
        AND T(EventCreated) IS NOT NULL)
  ```
  *(Grace-Period: Termin-Datum + 24h für verspätete Teilnahme/Reschedule)*
- **Messintervall:** Wöchentlich (Cohort: Meetings mit Termin-Datum in Vorwoche)
- **Alarm:**
  - **Schwelle:** ≥ 20 % über **2 aufeinanderfolgende Wochen** → Review Reminder-Strategie (T-24h/T-2h), Termin-Lead-Time-Verteilung, Brancheneffekte
  - **Trend-Alarm:** Anstieg > 5 % WoW → sofortiger Deep-Dive

---

#### 3. **Cost-per-Meeting (Hypothese)**

- **Baseline:** 150–200 €
- **Ziel:** **50–70 €**
- **Formel:**
  ```
  ∑(Dial-Kosten + LLM-API + TTS + STT + Telephony-Carrier + Human-Ops-QA/Handover)
  ──────────────────────────────────────────────────────────────────────────────────
  COUNT(outcome='CONNECTED_QUALIFIED_BOOKED'
        AND T(Booking) in Report-Month)
  ```
  *(Cohort-aligned: Meetings mit `T(Booking)` im Berichtsmonat; Kosten für dieselbe Kohorte (Calls derselben Leads). Human-Ops: anteilige Kosten für Warm-Handover-Bearbeitung + QA-Sampling; Telephony-Carrier: SIP-Trunk-Gebühren + Carrier-Fees)*
- **Messintervall:** Monatlich (Cohort-basiert), wöchentliches Trend-Tracking (Rolling)
- **Alarm:**
  - **Absolut:** > 80 € über **4 Wochen** → Kostenanalyse (Provider-Wechsel, Prompt-Optimierung, Talk-Time-Reduktion)
  - **Trend:** Anstieg **> 20 % WoW** über 2 Wochen → sofortige Root-Cause (LLM-Turn-Explosion, Provider-Pricing-Änderung)

---

#### 4. **Opt-Out-Fehlgriffe**

- **Baseline:** ~1–2 % (Beschwerden, manuell; nicht gemessen)
- **Ziel:** **≤ 0,5 %**
- **Formel:**
  ```
  COUNT(Call placed WHERE Lead in DNC/Opt-Out-List at T(CallStart))
  ──────────────────────────────────────────────────────────────────────
  Total Calls (Dial Attempts, excluding outcome='TECHNICAL_FAILURE')
  ```
- **Messintervall:** Täglich (Echtzeit-Monitoring)
- **Alarm:**
  - **Schwelle:** > 0,5 % an **einem Tag** → **sofortiger Kampagnen-Stopp** + Root-Cause-Analyse (Race-Condition DNC-Sync, List-Upload-Fehler)
  - **Trend:** > 0,3 % an **2 aufeinanderfolgenden Tagen** → Pre-Eskalation (Check DNC-Pipeline-Latenz)

---

### 1) Business Goals

| Ziel | Baseline | Zielwert (6–12 Monate) | Messmethode | Messintervall |
|------|----------|------------------------|-------------|---------------|
| **ARR-Wachstum** | 0 € (Pre-Launch) | 500k–1M € ARR (Mid-Market DACH, 20–40 Tenants à 25–50k €/Jahr) | `∑(MRR * 12)` aller aktiven Tenants | Monatlich |
| **CAC (Customer Acquisition Cost)** | — | **< 15k €** (Sales + Marketing + Onboarding CSM-Aufwand) | `∑(Sales/Marketing Spend + Onboarding-Stunden * Stundensatz) / New Customers (Monat)` | Monatlich |
| **LTV (Lifetime Value)** | — | **> 100k €** (angenommene Retention 24+ Monate, ARPU 40k €/Jahr) | `ARPU * Avg. Customer Lifetime (Monate) * Gross Margin` | Quartalsweise (Rolling Cohort) |
| **Payback Period** | — | **< 12 Monate** | `CAC / (ARPU * Bruttomarge)` | Quartalsweise (Tenant-Cohort) |
| **Gross Margin (nach variablen AI-Kosten)** | — | **≥ 70 %** | `(Revenue − ∑(STT + LLM + TTS + Telephony-Carrier + Human-Ops)) / Revenue` *(Human-Ops: QA + Warm-Handover-Bearbeitung anteilig; Telephony-Carrier: SIP-Trunk + Carrier-Fees)* | Monatlich (Tenant-aggregiert) |
| **Time-to-Revenue** | — | **≤ 10 Business-Days** (Tenant-lokale Business-Hours: Mo–Fr, 8–18h CET/CEST) | Timestamp-Tracking: `T(Tenant-Setup) → T(Go-Live Batch 1) → T(Booking #10)` *(nur Business-Hours-Clock: Mo–Fr, 8–18h CET; Wochenenden/Feiertage ausgeschlossen)* | Pro Tenant (Cohort-Aggregation monatlich) |
| **Churn-Rate (Logo)** | — | **< 10 % jährlich** (Mid-Market) | `COUNT(Churned Tenants in Monat) / COUNT(Active Tenants Start-of-Month)` *(annualisiert)* | Monatlich |

---

### 2) Product Goals

| Ziel | Baseline | Zielwert (MVP) | Messmethode | Messintervall |
|------|----------|----------------|-------------|---------------|
| **Kontaktquote binnen 48h** (strikte Definition: nur CONNECTED) | 10–20 % | **35–50 %** | `COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK'] AND T(FirstConnected) <= T(Ingestion)+48h) / Total Leads in Cohort` *(Lead-lokale Zeitzone; Denominator = alle Leads in Cohort)* | Täglich |
| **Terminrate (aus Gesamt-Leads)** | ~1 % | **1–3 %** (branchenabhängig: Telekom 2–3 %, Solar 1,5–2,5 %, B2B-SaaS 1–2 %) | `COUNT(outcome='CONNECTED_QUALIFIED_BOOKED') / Total Leads in Cohort` | Wöchentlich (pro Branche/Vertical) |
| **No-Show-Rate** | 25–40 % | **< 15 %** | `COUNT(meetingStatus='NO_SHOW') / COUNT(outcome='CONNECTED_QUALIFIED_BOOKED' AND T(EventCreated) IS NOT NULL)` *(Grace-Period: +24h)* | Wöchentlich (Termin-Cohort Vorwoche) |
| **Cost-per-Meeting** | 150–200 € | **50–70 €** | `(Dial + LLM + TTS + STT + Telephony + Human-Ops) / COUNT(outcome='CONNECTED_QUALIFIED_BOOKED' AND T(Booking) in Report-Month)` *(Cohort-aligned)* | Monatlich (wöchentliches Trend-Tracking) |
| **Time-to-First-Contact** | 5–14 Tage | **< 24h (P50), < 48h (P90)** | `PERCENTILE(T(Ingestion) → T(FirstConnected), [50, 90])` *(Lead-lokale Zeitzone; nur outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK'])* | Wöchentlich |
| **Handover-Conversion (SDR/BDR)** | 20–30 % | **> 50 %** | `COUNT(Handover → Meeting/Opportunity) / COUNT(Handover WHERE handoverStatus='HANDOVER_ACCEPTED')` *(nur angenommene Handovers im Denominator; Split nach Kontext-Format: kurz vs. ausführlich für A/B-Analyse)* | Wöchentlich (zu validieren) |
| **Kalender-Buchungserfolg (technisch)** | — | **≥ 95 %** | `COUNT(T(IcsDelivered) IS NOT NULL AND T(EventCreated) IS NOT NULL) / COUNT(outcome='CONNECTED_QUALIFIED_BOOKED')` | Täglich (Fehler-Alerting bei < 90 %) |
| **Kalender-Annahme (wirkungsvoll)** | — | **≥ 85 %** | `COUNT(T(EventAccepted) IS NOT NULL AND T(EventAccepted) <= T(IcsDelivered)+24h) / COUNT(T(EventCreated) IS NOT NULL)` <br> **Fallback-Handling:** Wenn kein ACCEPTED binnen 24h → System-Reminder/E-Mail; zusätzlicher KPI: **Post-24h-Acceptance-Lift** (Ziel: +5–10 % Acceptance nach Reminder) | Wöchentlich |
| **Termin-Lead-Time-Compliance** | — | **≥ 98 %** | `COUNT(Appointments ≥ 48h Lead-Time WHERE overrideFlag=false) / COUNT(Appointments)` <br> + **Ausnahme-Zähler:** `COUNT(Appointments < 48h WITH overrideFlag=true AND consentDocumented=true) / COUNT(Appointments)` *(Ziel Ausnahmen: ≤ 2 %)* | Täglich (Alarm bei Compliance < 95 % oder Ausnahmen > 5 %) |
| **Invalid-Number-Rate (Data-Quality Guardrail)** | — | **≤ 5 %** | `COUNT(outcome='TECHNICAL_FAILURE' WHERE reason IN ['INVALID_NUMBER','NO_SUCH_NUMBER','PREVALIDATION_INVALID']) / Total Leads in Cohort` <br> *(Pre-validation-Treffer (HLR/Carrier-Lookup) werden als reason='PREVALIDATION_INVALID' geloggt; Post-Dial-Fehler als reason ∈ {'INVALID_NUMBER','NO_SUCH_NUMBER'})* | Wöchentlich (Alarm bei > 10 % → Lead-Source-Review) |

---

### 3) Operational Goals

| Ziel | Baseline | Zielwert | Messmethode | Messintervall |
|------|----------|----------|-------------|---------------|
| **Durchsatz (Leads/Tag/Tenant)** | — | **MVP: ≥ 2.000 Leads/Tag/Tenant** <br> **@M6 (Skalierungsziel): ≥ 10.000 Leads/Tag/Tenant** (horizontale Worker) | `COUNT(Calls initiated) / Tenant / Day` | Täglich |
| **Connect-Rate %** | 10–20 % | **35–50 %** (= Kontaktquote; nur CONNECTED, ohne VOICEMAIL/TECHNICAL_FAILURE) | `COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']) / COUNT(Dial Attempts WHERE outcome != 'TECHNICAL_FAILURE')` | Täglich |
| **Avg. Talk-Time (qualifizierte Gespräche)** | 5–8 Min. (manuell) | **3–5 Min.** (KI-Effizienz) | `AVG(Call Duration WHERE outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK'])` | Wöchentlich |
| **Retry-Success-Rate (Attempts 2–3)** | — | **≥ 15 %** (zweiter/dritter Versuch führt zu CONNECTED) | `COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK'] WHERE attempt IN [2,3]) / COUNT(Retry Attempts 2+3 WHERE outcome != 'TECHNICAL_FAILURE')` | Wöchentlich |
| **System-Latenz: STT** | — | **< 500ms (P95), < 700ms (P99)** | WebSocket-Latenz `T(Audio-Chunk received) → T(Transcript emitted)` | Echtzeit (P50/P95/P99 täglich) |
| **System-Latenz: Orchestrator** | — | **< 1s (P50), < 1,5s (P95), < 2,5s (P99)** | `T(STT-Final) → T(LLM-Response-Start)` | Echtzeit (P50/P95/P99 täglich) |
| **Uptime/Verfügbarkeit (SLA)** | — | **≥ 99,5 %** (SLA Mid-Market, monatlich) | Uptime-Monitoring (Call-Initiierung + Kalender-Sync + DNC-Check-Verfügbarkeit) | Monatlich (SLA-Report) |
| **Uptime/SLO (Service-Level Objective)** | — | **≥ 99,0 % (Rolling 7-Day)** mit Error-Budget-Policy (1 % = ~100 Min./Woche) | Rolling-Window 7 Tage; Error-Budget-Alarm bei < 99,0 % | Wöchentlich (SLO-Dashboard) |
| **Warm-Handover-SLA** | — | **P90 ≤ 10 Min. (Business-Hours-Clock)** | `PERCENTILE(T(Handover-Request) → T(Human-Contact), 90)` *(nur Business-Hours Mo–Fr 8–18h CET; Nacht/Wochenende ausgeschlossen)* | Täglich (Business-Days) |
| **Fallback-Quote zu Mensch (auf Wunsch)** | — | **Rate messen** (Baseline); **CSAT ≥ 4/5** nach Handover | `COUNT(Handover-Requests) / COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK'])` + Post-Handover-CSAT-Umfrage | Wöchentlich (Rate), monatlich (CSAT) |

---

### 4) Compliance Goals

| Ziel | Baseline | Zielwert (MVP) | Messmethode | Messintervall |
|------|----------|----------------|-------------|---------------|
| **Opt-Out-Fehlgriffe** | ~1–2 % (Beschwerden, manuell) | **≤ 0,5 %** | `COUNT(Call placed & Lead in DNC/Opt-Out at T(CallStart)) / Total Calls (excluding TECHNICAL_FAILURE)` | Täglich (Echtzeit-Alarm) |
| **Opt-Out-Processing-Latency** | — | **< 5 Min. (P95)** (vom Opt-Out-Eingang bis System-Wirksamkeit) | `PERCENTILE(T(optOutTs) → T(dncUpdateConfirmedTs), 95)` | Täglich (Alarm bei P95 > 10 Min.) |
| **DNC-Check-Coverage** | — | **100 %** (vor jedem Call) | `COUNT(dncCheckTs IS NOT NULL AND dncCheckTs < T(CallStart)) / COUNT(Dial Attempts)` | Täglich (Audit-Log; Alarm bei < 100 %) |
| **Termin-Lead-Time-Compliance** | — | **≥ 98 %** (Termine ≥ 48h ohne override-flag) | `COUNT(Appointments ≥ 48h & overrideFlag=false) / COUNT(Appointments)` + Ausnahme-Zähler (s. Product Goals) | Täglich |
| **DPA-Abschlussquote** | — | **100 %** (obligatorisch für alle Tenants vor Go-Live) | `COUNT(Tenants mit signed DPA) / COUNT(Active Tenants)` *(DPA-Gate: kein Go-Live ohne signed DPA)* | Wöchentlich (Pre-Launch-Check) |
| **Audit-Trail-Vollständigkeit** | — | **100 %** (Calls, Opt-Outs, Policy-Änderungen, Termine) | `COUNT(Events logged) / COUNT(Events expected)` *(Integrity-Check via Event-Sourcing-Hashes)* | Täglich |
| **KI-Transparenz-Ansage gespielt** | — | **100 %** (Disclosure bei jedem CONNECTED-Call) | `COUNT(disclosureFlag=true) / COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK'])` | Täglich |
| **KI-Disclosure-Miss-Alarm** | — | **≤ 0,1 %** | `COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK'] WHERE disclosureFlag=false) / COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK'])` | Täglich (**Alarm:** ≥ 0,1 % an 1 Tag → sofortiger Stopp betroffener Kampagne + Audit) |
| **Recording-Consent-Coverage** (falls Recording aktivierbar) | — | **≥ 99,9 %** (nur wenn Tenant Recording ON setzt) | `COUNT(recordingConsent=true OR recordingEnabled=false) / COUNT(Calls)` *(nur bei Tenants mit recordingEnabled=true)* | Täglich (Alarm bei < 99,0 % → Consent-Flow-Review) |

---

### 5) Validierungsexperimente (3)

**Experiment-Guardrail-Budget (für alle 3 Experimente):**
- **Keine Guardrail-Verletzung** (Opt-Out-Fehlgriffe > 0,5 %, 48h-Kontakt < 30 %) während Experiment-Laufzeit; sonst sofortiger Abbruch.
- **Power-Analyse:** α=0,05, Power ≥80 % für alle Experimente.

---

#### **Experiment 1: Slot-Vorschläge-Optimierung (2 vs. 3 Slots, 48h-Minimum)**

- **Hypothese:** 3 Slot-Vorschläge (statt 2) erhöhen Buchungsrate um ≥ 10 % (relativ), da mehr Flexibilität; alle Slots ≥ 48h Lead-Time.
- **Ziel:** **North-Star verbessern** (mehr Meetings/1.000 Leads) **UND/ODER Guardrail „No-Show-Rate" senken** (falls längere Lead-Times bevorzugt werden).
- **Testdesign:**
  - **Sample:** 2.000 Leads (je 1.000 in Gruppe A/B)
  - **Gruppe A:** 2 Slot-Vorschläge (48h + 72h)
  - **Gruppe B:** 3 Slot-Vorschläge (48h + 72h + 96h)
  - **Randomisierung:** Lead-ID Modulo 2; **Stratifizierung:** Branche (Telekom/Solar/B2B-SaaS) + Lead-Größe (MA-Buckets: <50, 50–200, 200+)
  - **Power-Analyse:** α=0,05, Power ≥80 %, MDE (min. detektierbarer Effekt) = 10 % relative Buchungsrate-Steigerung (z. B. Baseline 20 % → 22 % in Gruppe B)
- **Erfolgskriterium:**
  - **Primär:** Buchungsrate (Gruppe B) ≥ Gruppe A + 10 % (relativ), p < 0,05 (Chi²-Test)
  - **Sekundär:** No-Show-Rate (Gruppe B) ≤ Gruppe A (bei längeren Lead-Times)
  - **Guardrail-Check:** Opt-Out-Rate (Gruppe B) ≤ Gruppe A (kein Anstieg durch längere Gesprächsdauer)
- **Laufzeit:** 7–10 Tage (bis 2.000 Calls mit Slot-Vorschlag-Phase abgeschlossen)
- **Messmethode:**
  ```
  COUNT(outcome='CONNECTED_QUALIFIED_BOOKED' WHERE slotProposalPhaseCompleted=true)
  ────────────────────────────────────────────────────────────────────────────────
  COUNT(Calls reaching Slot-Proposal-Phase)
  ```
  *pro Gruppe A/B*

---

#### **Experiment 2: Retry-Backoff-Timing (3–4h vs. 5–6h nach erstem Fehlversuch)**

- **Hypothese:** Retry nach 3–4h (statt 5–6h) erhöht Connect-Rate bei Attempt 2 um ≥ 8 % (relativ), da Lead noch im Büro/erreichbar.
- **Ziel:** **Guardrail „48h-Kontaktquote" verbessern** (mehr CONNECTED binnen 48h) **UND North-Star** (mehr Meetings/1.000 Leads).
- **Testdesign:**
  - **Sample:** 3.000 Leads mit `outcome='NO_ANSWER'` bei Attempt 1 (je 1.500 in Gruppe A/B)
  - **Gruppe A:** Retry nach 3–4h (Zufalls-Jitter ±15 Min.)
  - **Gruppe B:** Retry nach 5–6h (Zufalls-Jitter ±15 Min.)
  - **Randomisierung:** Lead-ID Modulo 2; **Stratifizierung:** Zeitzone (DACH-Regionen), Branche
  - **Power-Analyse:** α=0,05, Power ≥80 %, MDE = 8 % relative Connect-Rate-Steigerung (z. B. Baseline 12 % Attempt-2-Connect → 13 % in Gruppe A)
- **Erfolgskriterium:**
  - **Primär:** Connect-Rate Attempt 2 (Gruppe A) ≥ Gruppe B + 8 % (relativ), p < 0,05 (Chi²-Test)
  - **Sekundär:** Gesamtkontaktquote binnen 48h (Gruppe A) ≥ Gruppe B + 5 % (absolut)
  - **Guardrail-Check:** Opt-Out-Rate (Gruppe A) ≤ Gruppe B (kein Anstieg durch "aggressiveres" Retry)
- **Laufzeit:** 5–7 Tage (2 Retry-Wellen: Attempt 1 → Attempt 2 → Auswertung)
- **Messmethode:**
  ```
  COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']
        WHERE attempt=2)
  ──────────────────────────────────────────────────────────────────────────────────────────────────
  COUNT(Retry Attempt 2 initiated WHERE outcome != 'TECHNICAL_FAILURE')
  ```
  *pro Gruppe A/B*

---

#### **Experiment 3: Voicemail-Skript A/B (Rückrufquote optimieren)**

- **Hypothese:** Voicemail-Variante B (kürzer, Termin-Nutzen betont, Callback-Nummer prominent) erhöht Rückrufquote binnen 24h um ≥ 12 % (relativ) vs. Variante A (Standard-Skript).
- **Ziel:** **Guardrail „48h-Kontaktquote" indirekt verbessern** (mehr Rückrufe = zusätzliche CONNECTED-Chancen) **UND North-Star** (mehr Meetings/1.000 Leads bei erfolgreichen Rückrufen).
- **Testdesign:**
  - **Sample:** 2.000 Leads mit `outcome='VOICEMAIL'` (je 1.000 Variante A/B)
  - **Variante A (Baseline):** „Guten Tag, hier [Firma], wir rufen bzgl. [Thema]. Bitte zurückrufen unter [Nummer]."
  - **Variante B (Optimiert):** „Hallo [Name], [Firma] hier – wir haben einen Termin-Vorschlag für Sie zu [konkreter Nutzen]. Rückruf unter [Nummer] binnen 24h sichert Ihren Wunschtermin."
  - **Randomisierung:** Lead-ID Modulo 2; **Stratifizierung:** Branche, Lead-Größe (MA-Buckets)
  - **Power-Analyse:** α=0,05, Power ≥80 %, MDE = 12 % relative Rückrufquote-Steigerung (z. B. Baseline 8 % → 9 % in Variante B)
- **Erfolgskriterium:**
  - **Primär:** Rückrufquote binnen 24h (Variante B) ≥ Variante A + 12 % (relativ), p < 0,05 (Chi²-Test)
  - **Sekundär:** Conversion Rückruf → Meeting (Variante B) ≥ Variante A (qualitativ tracked)
  - **Guardrail-Check:** Opt-Out-Rate (Variante B) ≤ Variante A (kein Anstieg durch aggressiveren Ton)
- **Laufzeit:** 10–14 Tage (Voicemail-Hinterlegung + 48h Rückruf-Fenster + Auswertung)
- **Messmethode:**
  ```
  COUNT(Inbound-Call from Lead binnen 24h nach T(Voicemail))
  ──────────────────────────────────────────────────────────────
  COUNT(outcome='VOICEMAIL')
  ```
  *pro Variante A/B*

---

### 6) Offene Annahmen & Risiken

| Annahme/Risiko | Implikation | Validierungsstrategie | Zeitrahmen | Segmentierung |
|----------------|-------------|----------------------|------------|---------------|
| **Cost-per-Meeting 50–70 €** basiert auf Provider-Pricing (Dial ~0,05 €/Min., LLM ~0,02 €/Turn, TTS/STT ~0,01 €/Min.) + Avg. Talk-Time 3–5 Min. | Providerwechsel, ungünstige Talk-Time (> 6 Min.), LLM-Turn-Explosion → Ziel verfehlt (> 80 €) | **Wöchentliches Kosten-Tracking** pro Provider + Tenant; Pilot 500 Leads → Hochrechnung; Fallback-Provider vorqualifizieren; Prompt-Optimierung (weniger LLM-Turns) | Woche 1–4 (MVP) | Pro Vertical (Telekom/Solar/B2B-SaaS) |
| **Terminrate 1–3 %** branchenabhängig (Telekom > Solar > B2B-SaaS) | Falsche Zielgruppe, schwache Wissensbasis, Lead-Qualität → Terminrate < 1 % | **Vertical-Segmentierung** im Reporting; A/B-Test Branchen-Templates (Telekom/Solar/B2B-SaaS); frühes Kundenfeedback (Woche 2–6); KB-Quality-Score | Monat 1–3 (MVP) | Pro Branche + Tenant-Cohort |
| **Retry-Effizienz: Optimale Backoff-Strategie** (T+3–4h vs. T+2d für Attempt 3) unklar | Zu aggressive Retries → Opt-Out-Anstieg; zu konservativ → niedrige Kontaktquote | **Experiment 2** (s.o.) + Langzeit-Cohort-Analyse (3 Versuche über 5 Tage); Opt-Out-Korrelation mit Retry-Frequenz | Monat 2 (MVP) | DACH-Regionen (Zeitzone) |
| **No-Show-Reduktion <15 %** durch 48h-Regel + Reminder (T-24h/T-2h) | Baseline 25–40 % → Annahme, dass 48h + Double-Confirm ausreicht; ggf. externe Faktoren (Branche, Leadqualität, Jahreszeit) dominieren | **Cohorten-Vergleich:** Termine mit/ohne Reminder; Termine 48–72h vs. 72h+ (Lead-Time-Korrelation); Branchenvergleich; Saisonalität (Q4 vs. Q1) | Monat 2–4 (erste Termine + Follow-up) | Pro Branche + Lead-Time-Bucket |
| **Handover-Conversion (SDR/BDR) >50 %** (Baseline 20–30 %) | KI-Kontext unvollständig, SDR-Schulung fehlt, Timing suboptimal → Conversion bleibt niedrig | **Handover-Briefing-Template** + Post-Handover-CSAT; SDR/BDR-Schulung (Woche 1); A/B-Test Kontext-Format (kurz vs. detailliert); SLA-Tracking (Zeit bis SDR-Kontakt) | Monat 1–3 (erste Handovers) | Pro Tenant + SDR-Team |
| **Gross Margin ≥ 70 %** bei Skalierung (angenommen: variable AI-Kosten ~20–25 % Revenue, Ops ~5–10 %) | LLM-Pricing-Änderungen (GPT-5, Claude Opus), Talk-Time-Explosion, Telephony-Carrier-Anstieg → Marge < 60 % | **Monatliches Margin-Tracking** je Tenant; Prompt-Optimierung (weniger Turns); TTS/STT-Provider-Wechsel bei Bedarf; Hedging-Strategie (Multi-Provider) | Quartalsweise (ab Monat 3) | Pro Tenant-Cohort |
| **DPA-Abschluss vor Go-Live = 100 %** (alle Tenants) | Verzögerung durch Legal-Review (Tenant-Seite) → Go-Live-Verzug oder Compliance-Risiko | **DPA-Template** mit DACH-Standard-Klauseln vorvalidiert (Rechtsberatung); automatisiertes DocuSign/Onboarding-Gate; Eskalationspfad bei Verzögerung > 5 Tage | Pre-Launch (Woche -2 bis 0) | Alle Tenants (kein Go-Live ohne DPA) |

---

### 7) Segmentierung & Kohorten (Cross-Cutting)

**Alle Kernmetriken (North Star + Guardrails + Product Goals) werden zusätzlich segmentiert nach:**

1. **Vertical/Branche:** Telekom-Partner, Solar/Energie/Wärmepumpen, B2B-SaaS, IT/Managed Services
2. **Tenant-Cohort:** Startmonat (M1, M2, M3, …) für LTV/Churn/Onboarding-Analysen
3. **Lead-Größe (MA-Buckets):** <50, 50–200, 200–500, 500+ (falls im Lead-Datensatz vorhanden)
4. **Zeitzone (DACH-Regionen):** CET/CEST (DE/AT/CH); bei internationaler Expansion: alle Metriken in Lead-lokaler Zeitzone berechnen

**Reporting-Cadence:**
- **Täglich:** Guardrails (48h-Kontakt, Opt-Out-Fehlgriffe, Compliance-Metriken) + Operational KPIs (Durchsatz, Latenz, Invalid-Number-Rate)
- **Wöchentlich:** North Star (rollierend 14d), Product Goals (Terminrate, No-Show, Handover-Conversion), Experimente, SLO (Rolling-7d-Uptime)
- **Monatlich:** Business Goals (ARR, CAC, LTV, Payback, Gross Margin, Churn), Cohort-Analysen, Trend-Reports, SLA-Report (Uptime ≥99,5 %)

---

## ✅ Zusammenfassung (Quick Reference)

- **North Star:** Qualified Meetings/1.000 Leads (Baseline ~10 → **Ziel M7: ≥20**, Stretch M12: 20–30, branchenabhängig)
- **Guardrails (4):**
  1. **48h-Kontakt:** 35–50 % (nur CONNECTED_QUALIFIED_BOOKED, CONNECTED_DISQUALIFIED, CONNECTED_QUALIFIED_CALLBACK; Denominator = Total Leads in Cohort; Alarm < 30 % an 3 Tagen)
  2. **No-Show:** < 15 % (Alarm ≥ 20 % über 2 Wochen)
  3. **Cost-per-Meeting:** 50–70 € (Cohort-aligned; Alarm > 80 € über 4 Wochen ODER +20 % WoW)
  4. **Opt-Out-Fehlgriffe:** ≤ 0,5 % (Alarm > 0,5 % an 1 Tag → Stopp)

- **Business:** ARR 500k–1M €, CAC <15k €, Payback <12 Mo., Gross Margin ≥70 % (inkl. Telephony + Human-Ops), Time-to-Revenue ≤10 Business-Days (Tenant-lokale Business-Hours CET)
- **Product:** Kontakt 35–50 % (nur CONNECTED_QUALIFIED_BOOKED, CONNECTED_DISQUALIFIED, CONNECTED_QUALIFIED_CALLBACK; Denominator = Total Leads in Cohort), Termin 1–3 %, No-Show <15 %, Handover-Conversion >50 % (nur HANDOVER_ACCEPTED), Kalender-Buchung ≥95 % (technisch) + ≥85 % (ACCEPTED binnen 24h), Termin-Lead-Time ≥98 %, Invalid-Number-Rate ≤5 % (Pre-validation + Post-Dial)
- **Operational:** MVP 2k Leads/Tag/Tenant (@M6: 10k), STT <500ms P95/<700ms P99, Orchestrator <1s P50/<1,5s P95/<2,5s P99, SLA Uptime ≥99,5 % (monatlich) + SLO ≥99,0 % (Rolling-7d), Handover-SLA P90 ≤10 Min. (Business-Hours)
- **Compliance:** DNC 100 %, Opt-Out-Latency <5 Min. P95, DPA 100 % (obligatorisch), KI-Disclosure 100 % (Miss ≤0,1 %), Recording-Consent ≥99,9 % (falls aktiviert), Audit-Trail 100 %
- **Experimente (3):** Slot-Vorschläge (2 vs. 3, Power ≥80 %, MDE +10 %, Guardrail-Budget) | Retry-Backoff (3–4h vs. 5–6h, MDE +8 %) | Voicemail A/B (MDE +12 % Rückruf); alle mit Guardrail-Check (Opt-Out ≤ 0,5 %, 48h-Kontakt ≥ 30 %)
- **Event-Schema v1:** outcome ∈ {CONNECTED_QUALIFIED_BOOKED, CONNECTED_DISQUALIFIED, CONNECTED_QUALIFIED_CALLBACK, VOICEMAIL, NO_ANSWER, OPT_OUT, CALL_BACK_LATER, TECHNICAL_FAILURE}, attempt, T(CallStart), T(FirstConnected), T(Booking), T(IcsDelivered), T(EventCreated), T(EventAccepted), disclosureFlag, dncCheckTs, optOutTs, dncUpdateConfirmedTs, leadIngestionTs, leadTimezone

---

