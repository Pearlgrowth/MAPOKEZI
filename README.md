<div align="center">

# 🏥 Mapokezi

### *One front desk. Nothing slips.*

**A staff-first front-desk and outreach system for Guru Nanak Ramgarhia Sikh Hospital, Nairobi**

Built at **Claude Impact Lab: Health · Nairobi** · Hackhouse Africa · 28–29 November 2026
**Track 2 of 3: Front desk and outreach**

![Track](https://img.shields.io/badge/Track-2%20Front%20desk%20%26%20outreach-0a7d5a)
![Built with Claude](https://img.shields.io/badge/Built%20with-Claude-d97757)
![Data](https://img.shields.io/badge/Data-100%25%20fictional-blue)
![Licence](https://img.shields.io/badge/Licence-MIT%20%C2%B7%20donated%20to%20the%20hospital-green)
![Offline](https://img.shields.io/badge/Works-offline%20on%20the%20hospital%20LAN-555)

</div>

> [!IMPORTANT]
> **Hackathon rules we build by:** (1) Fictional data only, never real patient data. (2) Open source, donated to the hospital. (3) **Staff decide, not the tool.** Every booking, call outcome and escalation in Mapokezi is confirmed by a person.

---

## 📑 Table of contents

1. [The problem](#-1-the-problem)
2. [Our solution](#-2-our-solution)
3. [What makes Mapokezi different](#-3-what-makes-mapokezi-different)
4. [How it scores on the rubric](#-4-how-it-scores-on-the-rubric)
5. [System architecture](#-5-system-architecture)
6. [Module 1: Booking inbox](#-6-module-1--booking-inbox)
7. [Module 2: Camp tracker](#-7-module-2--camp-tracker)
8. [Module 3: Result status](#-8-module-3--result-status)
9. [Data model](#-9-data-model)
10. [API contract](#-10-api-contract)
11. [Claude integration](#-11-claude-integration)
12. [Privacy, safety and staff review](#-12-privacy-safety-and-staff-review)
13. [Accuracy evaluation](#-13-accuracy-evaluation)
14. [Tech stack](#-14-tech-stack)
15. [Repository structure](#-15-repository-structure)
16. [Team and task division](#-16-team-and-task-division)
17. [Build timeline](#-17-build-timeline)
18. [Tooling: plugins, MCP servers and skills per member](#-18-tooling-plugins-mcp-servers-and-skills-per-member)
19. [Getting started](#-19-getting-started)
20. [Deployment](#-20-deployment)
21. [Git workflow](#-21-git-workflow)
22. [Demo script (2-minute video)](#-22-demo-script-2-minute-video)
23. [Judge Q&A prep](#-23-judge-qa-prep)
24. [Risks and cut list](#-24-risks-and-cut-list)
25. [Definition of done](#-25-definition-of-done)
26. [Sources](#-26-sources)
27. [Licence](#-27-licence)

---

## 😩 1. The problem

The hospital's front desk handles three daily failures. Each one is a patient who falls through the cracks.

```mermaid
flowchart LR
    subgraph P1["Problem 1 · Booking requests that slip"]
        A1["📞 Calls · 💬 SMS · 🌐 web forms<br/>in English and Kiswahili"] --> A2["Written in a book<br/>or left on someone's phone"]
        A2 --> A3["❌ No owner, no timer<br/>❌ Patient never gets a slot"]
    end
    subgraph P2["Problem 2 · Lost after the health camp"]
        B1["🩺 Diabetes / blood-pressure<br/>camp screens hundreds"] --> B2["Referral list in a spreadsheet<br/>or on paper"]
        B2 --> B3["❌ Nobody knows who was called<br/>❌ High-risk people never come in"]
    end
    subgraph P3["Problem 3 · Where's my result?"]
        C1["❓ Patient calls or walks in"] --> C2["Reception phones the lab<br/>and waits"]
        C2 --> C3["❌ Slow answers<br/>❌ Lost samples go unnoticed"]
    end
```

**Why now:** Kenya's national systems are moving fast, but front desks still deal with outages. Hospitals have reported delays in the SHA one-time passwords used to identify patients, and in March 2026 a critical failure took SHA's digital platform down nationwide. A front desk can't stop working when the network does. See [Sources](#-26-sources).

---

## 💡 2. Our solution

**Mapokezi** (Kiswahili for *reception*) is **one front-desk work queue** that handles all three Track 2 problems. Every item has an **owner, a status and a timer**, and **staff confirm every action**.

```mermaid
flowchart TB
    Q(["🗂️ ONE SHARED WORK QUEUE<br/>owner · status · timer · audit trail"])
    M1["📥 Module 1 · Booking inbox<br/>Any channel → Claude drafts the booking<br/>→ staff pick a free slot → SMS confirmation"]
    M2["🩺 Module 2 · Camp tracker<br/>Camp list → ranked call list<br/>→ call outcomes → bookings → funnel"]
    M3["🧪 Module 3 · Result status<br/>Test stage timeline → overdue / missing flags<br/>→ one-click lab escalation · status, never values"]
    Q --- M1
    Q --- M2
    Q --- M3
    M2 -- "books through the same slot picker" --> M1
    M1 -- "attended patients get tests" --> M3
```

**In one sentence:** *Mapokezi turns every request, referral and result query into a tracked task that a person confirms, so nothing at the front desk is ever forgotten.*

---

## 🏆 3. What makes Mapokezi different

| | Today: paper book, WhatsApp, a generic HMS appointment screen | Typical hackathon AI chatbot | **Mapokezi** |
|---|---|---|---|
| **Who decides** | Whoever picks up the phone | The bot books by itself | **Staff confirm every booking, call outcome and escalation** |
| **Languages** | Depends on the receptionist | Usually English only | **English, Kiswahili, Sheng and mixtures**, parsed by Claude |
| **Requests slipping** | Invisible until a patient complains | Not addressed | **Every request has a timer**: amber at 1 h, red at 2 h |
| **Emergencies in messages** | Missed in a busy inbox | AI gives medical advice ⚠️ | **Danger words jump the queue** to "call now". The tool never gives medical advice |
| **Camp referrals** | Spreadsheet nobody owns | Not addressed | **Risk-ranked call list + drop-off funnel** |
| **"Where's my result?"** | Reception phones the lab | Not addressed | **Stage timeline + overdue/missing flags + escalation** |
| **Result privacy** | Values sometimes read out at the desk | Often shows values | **Reception sees status only, never values** |
| **Internet down** | Back to paper | Stops working | **Keeps running on the hospital LAN**. Plain form replaces Claude when offline |
| **Cost** | Licence fees | API-heavy | **Free, open source, SQLite, one existing PC**, smallest Claude model |

> **Pitch line:** *"Other tools either leave the front desk on paper or let an AI book patients by itself. Mapokezi lets Claude do the reading and the drafting in any language, while a person makes every decision, and it keeps working when the internet doesn't."*

---

## 🎯 4. How it scores on the rubric

All nine hospital problems are scored out of 100 on the same rubric. Ties go to the hospital judge.

```mermaid
pie showData
    title Judging rubric · 100 points
    "Task improvement" : 30
    "Accuracy" : 25
    "Privacy and staff review" : 20
    "Usability" : 15
    "Cost and upkeep" : 10
```

| Criterion | Points | How we earn them | Proof in the demo |
|---|---|---|---|
| **Task improvement** | 30 | Zero dropped requests, faster confirmation, camp follow-up rate, seconds per result query | Replay of a simulated day: before vs after metrics on the dashboard |
| **Accuracy** | 25 | Labelled test set of 150 fictional messages; field-level extraction accuracy; planted overdue/missing tests | `reports/accuracy.md` generated by `eval/run_eval.py`, compared with a regex-only baseline |
| **Privacy and staff review** | 20 | Staff confirm everything, status-not-values, role-based screens, full audit log, only message text goes to Claude | Audit log screen + reception view with no result values |
| **Usability** | 15 | One queue, one screen per module, keyboard-friendly, English/Kiswahili labels, colour-coded timers | Hospital staff test at 6 AM with no training |
| **Cost and upkeep** | 10 | SQLite, one PC, offline fallback, smallest Claude model, config in plain files, MIT licence | `deploy/` folder: one command to run on a hospital laptop |

---

## 🧱 5. System architecture

### 5.1 High-level architecture

```mermaid
flowchart TB
    subgraph CH["📡 Intake channels"]
        SMS["SMS<br/>Africa's Talking sandbox"]
        WEB["Web booking form"]
        PHONE["Phone call<br/>typed in by receptionist"]
        CAMPFILE["Camp list<br/>CSV / Excel upload"]
        LABEV["Lab stage updates<br/>lab screen or import"]
    end

    subgraph FE["🖥️ Frontend · React + Vite · Phidel"]
        UI1["Inbox + slot picker"]
        UI2["Camp tracker + call screen"]
        UI3["Result status search"]
        UI4["Dashboard + audit log"]
    end

    subgraph BE["⚙️ Backend · FastAPI · Pearl"]
        API["REST API /api/v1"]
        AUTH["Staff login + roles"]
        AUDIT["Audit middleware"]
        WH["SMS webhook + sender"]
    end

    subgraph ENG["🧠 Feature engines · Evans"]
        PARSE["Claude request parser"]
        DANGER["Danger-word triage"]
        SLA["SLA timer rules"]
        RISK["Camp risk ranking"]
        TAT["Result-stage engine"]
        FALLBACK["Offline fallback"]
    end

    subgraph DATA["🗄️ Data · SQLite · Solomon + Abdi"]
        DB[("mapokezi.db")]
        CFG["config/*.yaml<br/>SLA · risk · turnaround · danger words"]
        SEED["Fictional seed data<br/>+ labelled eval set"]
    end

    CLAUDE{{"☁️ Claude API<br/>claude-haiku-5-5"}}

    SMS --> WH
    WEB --> API
    PHONE --> UI1
    CAMPFILE --> UI2
    LABEV --> API
    UI1 & UI2 & UI3 & UI4 <--> API
    API --> AUTH
    API --> AUDIT
    WH --> API
    API --> PARSE & DANGER & SLA & RISK & TAT
    PARSE <-.->|"message text only"| CLAUDE
    PARSE -.->|"Claude unreachable"| FALLBACK
    API <--> DB
    ENG --> CFG
    SEED --> DB
    WH -->|"confirmation SMS"| SMS
```

### 5.2 Deployment on the hospital network

```mermaid
flowchart LR
    subgraph LAN["🏥 Hospital local network"]
        SERVER["💻 One hospital PC<br/>Docker or Python<br/>FastAPI + built frontend + SQLite"]
        R1["🧑‍💼 Reception PC<br/>browser"]
        R2["👩‍⚕️ Nurse station<br/>browser"]
        R3["🔬 Lab PC<br/>browser"]
        R1 & R2 & R3 -->|"http://server:8000"| SERVER
    end
    SERVER -.->|"optional · when internet is up"| CLAUDE{{"Claude API"}}
    SERVER -.->|"optional · when internet is up"| AT["Africa's Talking SMS"]
```

**Design principle:** everything critical runs on the hospital LAN. Claude and SMS are **enhancements**. If either is unreachable, the queue, timers, slot booking, camp tracker and result status keep working.

### 5.3 Request lifecycle (all modules share this pattern)

```mermaid
stateDiagram-v2
    [*] --> New: request arrives
    New --> Urgent: danger words found
    New --> Drafted: Claude parsed it
    New --> NeedsManual: offline or low confidence
    Urgent --> Drafted: staff call patient
    NeedsManual --> Drafted: receptionist completes form
    Drafted --> Confirmed: staff choose slot and confirm
    Drafted --> Declined: duplicate or not a booking
    Confirmed --> Attended
    Confirmed --> NoShow
    Attended --> [*]
    NoShow --> [*]
    Declined --> [*]
```

---

## 📥 6. Module 1 · Booking inbox

**Problem:** booking requests arrive by phone or online, in English or Kiswahili. Staff need to see free slots and confirm.

### 6.1 Features

| # | Feature | Detail |
|---|---|---|
| 1 | **Unified inbox** | SMS (Africa's Talking webhook), web form and receptionist-typed phone calls all land in one list |
| 2 | **Claude drafts the booking** | Pulls out name, phone, service/clinic, preferred day and time, new or returning patient, language. Uncertain fields are **highlighted yellow** for the receptionist to check |
| 3 | **Free slots beside the draft** | The slot picker shows the next free slots for the requested clinic, closest to the patient's preference first |
| 4 | **Confirm, then SMS** | The receptionist clicks a slot and **Confirm**. A confirmation SMS goes out in the patient's language. **Nothing is ever booked automatically** |
| 5 | **SLA timers** | Every request shows its age. **Amber after 60 min, red after 120 min** (configurable). A counter shows how many are waiting |
| 6 | **Danger-word triage** | Messages with danger words in English or Kiswahili are pinned at the top as **"Call this patient now"**. No medical advice is sent |
| 7 | **Offline fallback** | If Claude is unreachable, the request opens as a blank form for the receptionist to fill in. The queue never stops |
| 8 | **Duplicate request check** | The same phone number asking twice within 24 h is grouped, not double-booked |

### 6.2 Booking flow

```mermaid
sequenceDiagram
    autonumber
    actor P as Patient
    participant AT as Africa's Talking
    participant API as FastAPI backend
    participant DW as Danger-word check
    participant CL as Claude parser
    participant DB as SQLite
    actor R as Receptionist

    P->>AT: SMS "Habari, nataka kuona daktari wa sukari Jumanne asubuhi"
    AT->>API: POST /api/v1/webhooks/sms
    API->>DB: save raw request with status new
    API->>DW: scan text
    alt danger words found
        DW-->>API: urgent
        API->>DB: set priority urgent
    end
    API->>CL: parse message text and today's date
    alt Claude reachable
        CL-->>API: structured fields and confidence
        API->>DB: save draft with status drafted
    else offline or error
        API->>DB: set status needs_manual
    end
    R->>API: open inbox
    API-->>R: drafts, timers and free slots
    R->>API: choose slot and confirm
    API->>DB: book slot, status confirmed, write audit entry
    API->>AT: send confirmation SMS
    AT-->>P: "Umepangiwa Jumanne 9:00 asubuhi, Kliniki ya Kisukari"
```

### 6.3 Example: what the receptionist sees

```text
┌──────────────────────────────────────────────────────────────────────┐
│ 🟠 47 min · SMS · Kiswahili                                          │
│ "Habari, nataka kuona daktari wa sukari Jumanne asubuhi,             │
│  ni Wanjiru 0712 345 678"                                            │
├──────────────────────────────────────────────────────────────────────┤
│ Name        Wanjiru                         ⚠ surname missing         │
│ Phone       +254 712 345 678                ✓                          │
│ Service     Diabetes clinic                 ✓                          │
│ Preferred   Tue 1 Dec · morning             ✓                          │
│ Returning?  unknown                         ⚠ ask patient              │
├──────────────────────────────────────────────────────────────────────┤
│ Free slots: [Tue 08:30] [Tue 09:00] [Tue 10:30] [Wed 08:30]          │
│                                  [ Confirm & send SMS ]  [ Decline ] │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 🩺 7. Module 2 · Camp tracker

**Problem:** diabetes or blood-pressure camp referrals go uncalled. Who's booked, who's waiting?

### 7.1 Features

| # | Feature | Detail |
|---|---|---|
| 1 | **Import the camp list** | Upload CSV or Excel. Optional: photograph a paper register and Claude reads it into rows **for staff to check before saving** |
| 2 | **Match to existing patients** | Each referral is checked against existing patients by phone and name similarity, so nobody is added twice |
| 3 | **Risk-ranked call list** | Hospital-set thresholds (in `config/risk.yaml`) push the highest-risk referrals to the top |
| 4 | **Call screen** | Short script in English and Kiswahili. One-tap outcomes: *No answer · Wrong number · Booked · Declined · Call back on…* |
| 5 | **Books through Module 1** | "Booked" opens the **same slot picker** as the inbox |
| 6 | **Attempt rules** | After 3 unanswered calls the referral moves to *SMS reminder sent*, then *Lost* (configurable) |
| 7 | **Drop-off funnel** | Screened → referred → called → booked → attended. *"Of 120 referred, 31 were never called."* |

### 7.2 Referral stages

```mermaid
stateDiagram-v2
    [*] --> NotCalled: imported from camp list
    NotCalled --> NoAnswer: call attempt failed
    NoAnswer --> NoAnswer: retry, max 3
    NoAnswer --> SmsReminder: 3 attempts failed
    NotCalled --> Booked: patient agrees
    NoAnswer --> Booked: patient agrees
    SmsReminder --> Booked: patient replies
    SmsReminder --> Lost: no response in 7 days
    NotCalled --> Declined: patient declines
    Booked --> Attended: checked in
    Booked --> NoShow: missed appointment
    NoShow --> NotCalled: re-queue once
    Attended --> [*]
    Declined --> [*]
    Lost --> [*]
```

### 7.3 Example risk configuration

> [!WARNING]
> The numbers below are **placeholders for the demo only**. Real thresholds must be set by the hospital's clinicians. The tool ranks the call list. It never diagnoses.

```yaml
# config/risk.yaml (EXAMPLE VALUES, to be set by hospital clinicians)
blood_pressure:
  high:   { systolic_gte: 180, or_diastolic_gte: 110 }
  medium: { systolic_gte: 160, or_diastolic_gte: 100 }
blood_sugar_random_mmol:
  high:   { gte: 15.0 }
  medium: { gte: 11.1 }
attempts_before_sms: 3
days_before_lost: 7
```

---

## 🧪 8. Module 3 · Result status

**Problem:** reception needs the test's latest stage, and a flag if it's old or missing.

### 8.1 Features

| # | Feature | Detail |
|---|---|---|
| 1 | **Stage timeline** | Every test moves through *ordered → sample collected → received in lab → processing → verified → ready* |
| 2 | **Reception search** | Search by patient name, phone or request number. See the latest stage, **when** it happened and **who** handled it |
| 3 | **Overdue flag** 🟠 | A stage has taken longer than that test's expected turnaround (from `config/turnaround.yaml`) |
| 4 | **Missing flag** 🔴 | Something looks broken, e.g. *sample collected* with no *received in lab* after 4 h, so the sample may be lost |
| 5 | **One-click escalation** | Sends the lab a pre-filled note: patient, test, stuck stage, hours overdue. Logged |
| 6 | **Status, never values** | Reception **cannot** see result values. Results go to the clinician |
| 7 | **Optional patient SMS** | Patient texts `RESULT`; gets **status only**: "Your test is at the lab, expected tomorrow" |

### 8.2 Test stages and flags

```mermaid
stateDiagram-v2
    [*] --> Ordered
    Ordered --> SampleCollected
    SampleCollected --> ReceivedInLab
    ReceivedInLab --> Processing
    Processing --> Verified
    Verified --> Ready
    Ready --> [*]

    SampleCollected --> MissingFlag: not received in lab within limit
    Processing --> OverdueFlag: past expected turnaround
    MissingFlag --> Escalated: reception escalates
    OverdueFlag --> Escalated: reception escalates
    Escalated --> ReceivedInLab: lab finds sample
    Escalated --> Processing: lab resumes
```

### 8.3 Result-status flow

```mermaid
sequenceDiagram
    autonumber
    actor P as Patient
    actor R as Receptionist
    participant API as FastAPI backend
    participant TAT as Result-stage engine
    participant DB as SQLite
    actor L as Lab

    P->>R: "Where's my result?"
    R->>API: search patient
    API->>DB: load tests and stage events
    API->>TAT: evaluate against turnaround rules
    TAT-->>API: HbA1c at Processing for 30 h, limit 24 h, OVERDUE
    API-->>R: stage, time, handler, flag. No result values
    R->>API: escalate
    API->>DB: create escalation and audit entry
    API-->>L: escalation appears on lab screen
    R-->>P: "It's at the lab and running late. We've chased it."
```

### 8.4 Example turnaround configuration

```yaml
# config/turnaround.yaml (EXAMPLE VALUES, to be set by the lab)
defaults:
  sample_collected_to_received_hours: 4
tests:
  FBC:    { name: "Full blood count",  ready_within_hours: 4 }
  HBA1C:  { name: "HbA1c",             ready_within_hours: 24 }
  UECS:   { name: "Urea, electrolytes, creatinine", ready_within_hours: 6 }
  CULTURE:{ name: "Culture and sensitivity", ready_within_hours: 72 }
```

---

## 🗄️ 9. Data model

```mermaid
erDiagram
    STAFF ||--o{ AUDIT_LOG : performs
    PATIENT ||--o{ BOOKING_REQUEST : makes
    CLINIC ||--o{ SLOT : offers
    BOOKING_REQUEST |o--o| SLOT : "booked into"
    CAMP ||--o{ CAMP_REFERRAL : produces
    CAMP_REFERRAL }o--o| PATIENT : "matched to"
    CAMP_REFERRAL ||--o{ CALL_ATTEMPT : has
    CAMP_REFERRAL |o--o| BOOKING_REQUEST : "becomes"
    TEST_CATALOG ||--o{ LAB_TEST : defines
    PATIENT ||--o{ LAB_TEST : has
    LAB_TEST ||--o{ TEST_EVENT : "moves through"
    LAB_TEST ||--o{ ESCALATION : raises

    STAFF {
        int id PK
        string name
        string role "reception | nurse | lab | admin"
        string pin_hash
    }
    PATIENT {
        int id PK
        string full_name
        string phone "E.164 +2547..."
        date dob
        string language "en | sw"
        datetime created_at
    }
    BOOKING_REQUEST {
        int id PK
        int patient_id FK
        string channel "sms | web | phone | camp"
        text raw_text
        json parsed_json
        float confidence
        string priority "normal | urgent"
        string status "new | urgent | needs_manual | drafted | confirmed | declined | attended | no_show"
        int owner_staff_id FK
        int slot_id FK
        datetime created_at
        datetime confirmed_at
    }
    CLINIC {
        int id PK
        string code "DIAB | HTN | GOPD | ANC"
        string name
    }
    SLOT {
        int id PK
        int clinic_id FK
        string doctor
        datetime start_at
        datetime end_at
        bool is_booked
    }
    CAMP {
        int id PK
        string name
        date held_on
        string location
    }
    CAMP_REFERRAL {
        int id PK
        int camp_id FK
        int patient_id FK
        string name
        string phone
        json readings
        string risk_level "high | medium | low"
        string stage "not_called | no_answer | sms_reminder | booked | attended | no_show | declined | lost"
        int attempts
        int booking_request_id FK
    }
    CALL_ATTEMPT {
        int id PK
        int referral_id FK
        int staff_id FK
        string outcome
        text note
        datetime at
    }
    TEST_CATALOG {
        string code PK
        string name
        int ready_within_hours
    }
    LAB_TEST {
        int id PK
        int patient_id FK
        string test_code FK
        datetime ordered_at
        string current_stage
    }
    TEST_EVENT {
        int id PK
        int lab_test_id FK
        string stage
        datetime at
        int staff_id FK
    }
    ESCALATION {
        int id PK
        int lab_test_id FK
        int raised_by FK
        string reason "overdue | missing"
        string status "open | resolved"
        datetime raised_at
    }
    AUDIT_LOG {
        int id PK
        int staff_id FK
        string action
        string entity
        int entity_id
        json details
        datetime at
    }
```

**Rules Solomon enforces in the schema:**
- Phone numbers stored in E.164 format (`+2547XXXXXXXX`).
- Indexes on `booking_request(status, created_at)`, `patient(phone)`, `lab_test(patient_id)`, `test_event(lab_test_id, at)`.
- A slot can hold at most one confirmed request (unique constraint on `booking_request.slot_id` where status is `confirmed`).
- `AUDIT_LOG` is insert-only: no update or delete endpoints.
- Result values are **not stored in this system at all**. Mapokezi tracks stages only.

---

## 🔌 10. API contract

Base URL: `/api/v1`. JSON in, JSON out. **Pearl owns this contract. Freeze v1 by 9:00 PM so Phidel can build against it.** FastAPI auto-generates docs at `/docs`.

| Method | Endpoint | Purpose | Role |
|---|---|---|---|
| `POST` | `/auth/login` | Staff PIN login → token | all |
| `GET` | `/requests?status=&priority=` | Inbox list with ages and SLA colour | reception |
| `POST` | `/requests` | Create request (web form or typed phone call) | reception, public form |
| `GET` | `/requests/{id}` | Request detail + parsed draft | reception |
| `PATCH` | `/requests/{id}` | Staff edit parsed fields | reception |
| `POST` | `/requests/{id}/reparse` | Re-run the Claude parser | reception |
| `POST` | `/requests/{id}/confirm` | Book a slot (`slot_id`) and send SMS | reception |
| `POST` | `/requests/{id}/decline` | Decline with reason | reception |
| `GET` | `/slots?clinic=&from=&to=` | Free slots | reception |
| `POST` | `/webhooks/sms` | Africa's Talking incoming SMS | system |
| `POST` | `/camps` | Create camp | nurse, admin |
| `POST` | `/camps/{id}/import` | Upload CSV/Excel referrals | nurse, admin |
| `GET` | `/camps/{id}/referrals?stage=` | Ranked call list | nurse |
| `POST` | `/referrals/{id}/attempts` | Log call outcome | nurse |
| `GET` | `/camps/{id}/funnel` | Funnel numbers | nurse, admin |
| `GET` | `/results/search?q=` | Find patient's tests with stage + flags | reception |
| `POST` | `/tests/{id}/events` | Lab records a stage change | lab |
| `POST` | `/tests/{id}/escalate` | Raise overdue/missing escalation | reception |
| `GET` | `/escalations?status=open` | Lab's escalation list | lab |
| `GET` | `/dashboard` | Headline metrics | admin |
| `GET` | `/audit?entity=&from=` | Audit log | admin |
| `GET` | `/health` | Liveness + Claude/SMS reachability | system |

---

## 🤖 11. Claude integration

### 11.1 Where Claude is used

```mermaid
flowchart LR
    subgraph BUILD["🛠️ While we build · Claude Code"]
        B1["Generate fictional patients,<br/>messages, camps, test timelines"]
        B2["Write and review code<br/>across the repo"]
        B3["Generate the labelled<br/>150-message eval set"]
    end
    subgraph RUN["⚡ While the app runs · Claude API"]
        R1["Parse booking messages<br/>EN · SW · Sheng · mixed"]
        R2["Optional: read a photo of a<br/>paper camp register into rows"]
    end
    subgraph NEVER["🚫 Claude never"]
        N1["Books a slot"]
        N2["Gives medical advice"]
        N3["Sees result values"]
        N4["Decides who is high risk"]
    end
```

### 11.2 Parser contract

**Model:** `claude-haiku-5-5` (set in `.env` as `ANTHROPIC_MODEL`). This is the smallest, fastest model, and the task is extraction, not reasoning.
**Method:** forced tool use, so the output is always valid JSON matching our schema.
**Input sent to Claude:** the message text and today's date. **Nothing from the patient database.**

```json
{
  "patient_name": "Wanjiru",
  "phone": "+254712345678",
  "language": "sw",
  "service": "DIAB",
  "preferred_date": "2026-12-01",
  "preferred_time_window": "morning",
  "is_returning_patient": null,
  "reason_summary": "Wants to see the diabetes doctor",
  "field_confidence": {
    "patient_name": 0.7,
    "phone": 0.99,
    "service": 0.93,
    "preferred_date": 0.9
  },
  "missing_fields": ["surname", "is_returning_patient"]
}
```

### 11.3 Reference implementation (Evans)

```python
# backend/app/services/parser.py
import json, os
from datetime import date
from anthropic import Anthropic

client = Anthropic()  # reads ANTHROPIC_API_KEY from the environment
MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
CLINICS = ["DIAB", "HTN", "GOPD", "ANC", "PAED", "DENTAL", "EYE"]

TOOL = {
    "name": "record_booking_request",
    "description": "Record the structured fields of a hospital booking request.",
    "input_schema": {
        "type": "object",
        "properties": {
            "patient_name": {"type": ["string", "null"]},
            "phone": {"type": ["string", "null"], "description": "E.164, e.g. +254712345678"},
            "language": {"type": "string", "enum": ["en", "sw", "mixed"]},
            "service": {"type": ["string", "null"], "enum": CLINICS + [None]},
            "preferred_date": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
            "preferred_time_window": {"type": ["string", "null"],
                                      "enum": ["morning", "afternoon", "evening", None]},
            "is_returning_patient": {"type": ["boolean", "null"]},
            "reason_summary": {"type": "string", "description": "Max 12 words. No diagnosis."},
            "field_confidence": {"type": "object", "additionalProperties": {"type": "number"}},
            "missing_fields": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["language", "reason_summary", "field_confidence", "missing_fields"],
    },
}

SYSTEM = open(os.path.join(os.path.dirname(__file__), "../prompts/parse_request.md")).read()

def parse_request(text: str, today: date) -> dict | None:
    """Returns parsed fields, or None if Claude is unreachable (caller falls back to manual)."""
    try:
        msg = client.messages.create(
            model=MODEL,
            max_tokens=600,
            system=SYSTEM,
            tools=[TOOL],
            tool_choice={"type": "tool", "name": "record_booking_request"},
            messages=[{"role": "user",
                       "content": f"Today is {today.isoformat()} ({today:%A}).\n\nMessage:\n{text}"}],
        )
        block = next(b for b in msg.content if b.type == "tool_use")
        return block.input
    except Exception:
        return None
```

### 11.4 System prompt (`backend/app/prompts/parse_request.md`)

```markdown
You extract booking details from messages sent to a Nairobi hospital's front desk.
Messages may be in English, Kiswahili, Sheng, or a mix, and may contain typos.

Rules:
- Only extract what the message says. Never invent a name, phone number or date.
- Resolve relative dates from "today" (e.g. "kesho" = tomorrow, "Jumanne ijayo" = next Tuesday).
- Map the service to one clinic code: DIAB (sukari, diabetes), HTN (pressure, BP, presha),
  GOPD (general), ANC (mimba, antenatal), PAED (mtoto, child), DENTAL (meno), EYE (macho).
- Normalise Kenyan phone numbers to +2547XXXXXXXX or +2541XXXXXXXX.
- Give each extracted field a confidence from 0 to 1. List anything missing.
- reason_summary: a neutral summary of what they want. Never a diagnosis or advice.
- Always call the record_booking_request tool.
```

### 11.5 Danger-word triage (deterministic, runs before Claude)

Danger words are checked with plain rules, **not** AI, so urgent messages are caught even when offline. `config/danger_words.yaml`:

```yaml
en: ["chest pain", "can't breathe", "cannot breathe", "bleeding", "unconscious",
     "fainted", "seizure", "convulsion", "severe pain", "suicide"]
sw: ["maumivu ya kifua", "siwezi kupumua", "kutokwa na damu", "damu nyingi",
     "amezimia", "amezirai", "degedege", "maumivu makali"]
```

When a danger word is found, the request is pinned as **🔴 Call this patient now**. No automatic reply with medical content is ever sent.

---

## 🔐 12. Privacy, safety and staff review

```mermaid
flowchart TB
    subgraph DECIDE["👩‍💼 Staff decide"]
        D1["Every booking confirmed by a person"]
        D2["Every call outcome logged by a person"]
        D3["Every escalation raised by a person"]
        D4["Claude's camp-photo rows checked before saving"]
    end
    subgraph MIN["🔒 Data minimisation"]
        M1["Only message text goes to Claude"]
        M2["Result values never stored or shown"]
        M3["Fictional data only during the hackathon"]
    end
    subgraph TRACE["🧾 Traceability"]
        T1["Insert-only audit log:<br/>who · what · when · before/after"]
        T2["Role-based screens:<br/>reception · nurse · lab · admin"]
    end
    subgraph SAFE["🛟 Safety"]
        S1["Danger words → call now"]
        S2["No medical advice, ever"]
        S3["Offline fallback keeps the desk running"]
    end
```

- **Roles:** reception (inbox, results status), nurse (camp tracker), lab (stage updates, escalations), admin (dashboard, audit, config).
- **Kenya Data Protection Act 2019:** designed for data minimisation and purpose limitation. In production, the hospital's Data Protection Officer signs off on the Claude API use, or runs Mapokezi with Claude switched off (`CLAUDE_ENABLED=false`).
- **Secrets:** API keys live in `.env`, never committed. `.env.example` lists the variables.

---

## 📊 13. Accuracy evaluation

**Owners:** Abdi builds the labelled data. Evans runs and tunes against it.

### 13.1 Test sets

| Set | Size | What's inside | Metric |
|---|---|---|---|
| `eval/messages_labelled.jsonl` | 150 messages | ~40% Kiswahili, ~30% English, ~30% Sheng/mixed. Typos, missing phones, relative dates ("kesho", "wiki ijayo"), 15 planted danger messages | Accuracy for each field · exact-match rate · **danger recall (target 100%)** · false-urgent rate |
| `eval/test_timelines.json` | 200 tests | 20 planted overdue + 10 planted missing samples | Flag precision and recall |
| `eval/camp_referrals.csv` | 120 referrals | 15 who are already patients (phone/name variants) | Duplicate-match precision and recall |
| `eval/day_replay.json` | 1 simulated day | 200 requests across channels | Dropped requests · median time to confirmation |

### 13.2 Baseline comparison

`eval/run_eval.py` runs **two parsers on the same set**: a regex-only baseline and the Claude parser. It writes `reports/accuracy.md` with a side-by-side table. *"Regex got the service right 58% of the time; Mapokezi got it right 94%."* (fill in the real numbers on the night).

```bash
python eval/run_eval.py --set messages --parser both --out reports/accuracy.md
python eval/run_eval.py --set timelines --out reports/accuracy.md --append
```

---

## 🧰 14. Tech stack

| Layer | Choice | Why |
|---|---|---|
| Backend | **Python 3.11+, FastAPI, Uvicorn** | Fast to build, automatic API docs at `/docs` |
| Database | **SQLite + SQLAlchemy 2.0** | One file, no server, runs on any hospital PC |
| AI | **Anthropic Python SDK** · `claude-haiku-5-5` | Cheap, fast extraction with forced tool use for clean JSON |
| SMS | **Africa's Talking Python SDK** (sandbox) | Kenyan SMS gateway. Sandbox username is always `sandbox` |
| Matching | **rapidfuzz** | Fuzzy name matching for camp referral checks |
| File import | **openpyxl**, csv | Camp lists from Excel or CSV |
| Frontend | **React + Vite + TypeScript**, Tailwind CSS, TanStack Query | Quick to build; polling keeps timers live |
| Testing | **pytest + httpx**, Playwright (UI smoke test) | API and UI checks before the freeze |
| Deploy | **Docker Compose**, or a plain `run_offline.sh` | One command on a hospital laptop |

---

## 📁 15. Repository structure

```text
mapokezi/
├── README.md                   ← you are here
├── CLAUDE.md                   ← shared instructions for everyone's Claude Code
├── LICENSE                     ← MIT
├── .env.example
├── config/                     ← Evans · hospital-editable rules
│   ├── sla.yaml
│   ├── risk.yaml
│   ├── turnaround.yaml
│   └── danger_words.yaml
├── database/                   ← Solomon + Abdi
│   ├── schema.sql              ← Solomon
│   ├── views.sql               ← Solomon (inbox view, funnel view, overdue view)
│   └── seed/                   ← Abdi
│       ├── generate_fixtures.py
│       └── data/*.json
├── backend/                    ← Pearl
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── db.py               ← Solomon
│   │   ├── models.py           ← Solomon
│   │   ├── schemas.py          ← Pearl
│   │   ├── auth.py             ← Pearl
│   │   ├── audit.py            ← Pearl
│   │   ├── routers/            ← Pearl
│   │   │   ├── requests.py  slots.py  camps.py
│   │   │   ├── results.py   webhooks.py  dashboard.py  audit.py
│   │   ├── services/           ← Evans
│   │   │   ├── parser.py  danger.py  sla.py
│   │   │   ├── risk.py    tat.py     matching.py  sms.py
│   │   └── prompts/parse_request.md
│   └── tests/
├── frontend/                   ← Phidel
│   ├── package.json
│   └── src/
│       ├── api/client.ts
│       ├── components/  (TimerBadge, SlotPicker, StageTimeline, FlagChip, AuditTable)
│       └── pages/       (Login, Inbox, RequestDetail, CampTracker, CallScreen,
│                         ResultStatus, LabEscalations, Dashboard, AuditLog)
├── eval/                       ← Abdi (data) + Evans (runner)
│   ├── messages_labelled.jsonl
│   ├── test_timelines.json
│   ├── camp_referrals.csv
│   ├── day_replay.json
│   └── run_eval.py
├── reports/accuracy.md         ← generated
├── deploy/                     ← Evans
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── run_offline.sh
└── docs/
    ├── demo-script.md          ← Phidel
    └── screenshots/
```

---

## 👥 16. Team and task division

### 16.1 Who owns what

```mermaid
flowchart TB
    subgraph M1["🗄️ Member 1 · SOLOMON · Database lead"]
        S1["schema.sql · models.py · db.py"]
        S2["Indexes, constraints, views"]
        S3["Audit log table, insert-only"]
        S4["Backup / restore script"]
    end
    subgraph M2["🧬 Member 2 · ABDI · Data and evaluation"]
        A1["Fictional data generator"]
        A2["Seed: patients, clinics, slots,<br/>camps, tests, stage events"]
        A3["Labelled eval sets"]
        A4["Scoring logic for run_eval.py"]
    end
    subgraph M3["🧠 Member 3 · EVANS · Features + deployment"]
        E1["Claude parser + prompt"]
        E2["Danger words · SLA · risk ·<br/>turnaround engine · matching"]
        E3["Offline fallback"]
        E4["Docker · run_offline.sh · LAN setup"]
    end
    subgraph M4["⚙️ Member 4 · PEARL · Backend"]
        P1["FastAPI app + routers"]
        P2["API contract v1 · schemas"]
        P3["Auth + roles · audit middleware"]
        P4["Africa's Talking webhook + sender"]
    end
    subgraph M5["🎨 Member 5 · PHIDEL · Frontend + pitch"]
        F1["All screens · design system"]
        F2["Timers, slot picker, stage timeline"]
        F3["Dashboard + funnel charts"]
        F4["2-minute video + finals pitch"]
    end
```

### 16.2 Hand-offs between members

```mermaid
flowchart LR
    SOL["Solomon<br/>schema + models"] -->|"8:30 PM · models.py"| PEA["Pearl<br/>API"]
    SOL -->|"8:30 PM · schema.sql"| ABD["Abdi<br/>seed data"]
    ABD -->|"9:30 PM · seeded DB"| PEA
    ABD -->|"10:00 PM · eval sets"| EVA["Evans<br/>engines"]
    PEA -->|"9:00 PM · API contract v1"| PHI["Phidel<br/>frontend"]
    EVA -->|"services/*.py"| PEA
    PEA -->|"working endpoints"| PHI
    PHI -->|"UI ready"| EVA
    EVA -->|"deployed build"| ALL(["Whole team<br/>4:15 AM freeze"])
```

> **Until the API is live, Phidel builds against mock JSON** in `frontend/src/api/mocks/` that matches the contract in [section 10](#-10-api-contract). Nobody waits on anybody.

### 16.3 Detailed task lists

#### 🗄️ Member 1: Solomon (Database lead)

- [ ] Write `database/schema.sql` for all tables in [section 9](#-9-data-model)
- [ ] Write `backend/app/models.py` (SQLAlchemy 2.0) and `db.py` (engine, session, `init_db()`)
- [ ] Add indexes and the one-confirmed-request-per-slot constraint
- [ ] Make `AUDIT_LOG` insert-only (no update/delete in models or API)
- [ ] Write `views.sql`: `v_inbox` (age in minutes, SLA colour), `v_camp_funnel`, `v_tests_flagged`
- [ ] Phone normalisation helper to E.164 (shared with Evans)
- [ ] `scripts/backup.sh`: copy `mapokezi.db` with a timestamp
- [ ] **Hand-off 8:30 PM:** `models.py` to Pearl, `schema.sql` to Abdi
- [ ] Support Pearl on query performance; review every PR that touches `models.py`

#### 🧬 Member 2: Abdi (Data and evaluation)

- [ ] `database/seed/generate_fixtures.py` (deterministic with a fixed random seed):
  - [ ] 300 fictional patients with Kenyan names from many communities (Kikuyu, Luo, Luhya, Kamba, Kalenjin, Somali, Sikh/Punjabi, coastal) and fictional numbers
  - [ ] 7 clinics, 2 weeks of slots
  - [ ] 2 camps (diabetes, blood pressure) with 120 referrals and fictional readings
  - [ ] 200 lab tests with stage events, including planted overdue and missing cases
  - [ ] 4 staff accounts (one per role) with demo PINs
- [ ] `eval/messages_labelled.jsonl`: 150 messages with the correct answer for each field (use Claude to draft, **check every label by hand**)
- [ ] `eval/test_timelines.json`, `eval/camp_referrals.csv`, `eval/day_replay.json`
- [ ] Scoring functions in `eval/run_eval.py`: per-field accuracy, exact match, danger recall, flag precision/recall
- [ ] **Hand-off 9:30 PM:** seeded `mapokezi.db` to Pearl. **10:00 PM:** eval sets to Evans
- [ ] Prepare the demo dataset: Wanjiru's full story seeded (camp referral → SMS → booking → test → overdue)

#### 🧠 Member 3: Evans (Features + deployment)

- [ ] `services/parser.py` + `prompts/parse_request.md` (see [section 11](#-11-claude-integration))
- [ ] `services/danger.py`: deterministic danger-word scan from `config/danger_words.yaml`
- [ ] `services/sla.py`: age → green/amber/red from `config/sla.yaml`
- [ ] `services/risk.py`: referral risk level from `config/risk.yaml`
- [ ] `services/tat.py`: overdue/missing evaluation from `config/turnaround.yaml`
- [ ] `services/matching.py`: referral-to-patient matching (phone exact + rapidfuzz name score)
- [ ] Offline fallback: parser returns `None` → request goes to `needs_manual`
- [ ] Regex baseline parser for the accuracy comparison; run `eval/run_eval.py`, tune the prompt, publish `reports/accuracy.md`
- [ ] `deploy/Dockerfile`, `docker-compose.yml`, `run_offline.sh`; test on a second laptop over the LAN
- [ ] `/health` reports Claude and SMS reachability
- [ ] **Owns `main` branch merges** and the 4:15 AM freeze

#### ⚙️ Member 4: Pearl (Backend)

- [ ] FastAPI app skeleton, CORS, settings from `.env`
- [ ] **Publish the API contract v1 by 9:00 PM** (Pydantic `schemas.py` + `/docs`)
- [ ] Routers for every endpoint in [section 10](#-10-api-contract)
- [ ] `auth.py`: PIN login, token, role checks on every route
- [ ] `audit.py`: middleware/helper that writes an audit entry for every create, update, confirm, escalate
- [ ] `webhooks.py`: Africa's Talking incoming SMS → create request → danger check → parse
- [ ] `services/sms.py` wiring: send confirmation in patient's language (sandbox), log the send
- [ ] Wire Evans's services into the routers
- [ ] pytest suite: confirm flow, double-booking blocked, reception cannot see result values, audit written
- [ ] Serve the built frontend from FastAPI for the single-machine deploy

#### 🎨 Member 5: Phidel (Frontend + pitch)

- [ ] Vite + React + TypeScript + Tailwind setup; design tokens (calm hospital palette, large readable type)
- [ ] `api/client.ts` + mocks matching the contract (work before the API is live)
- [ ] **Login** with role selector
- [ ] **Inbox**: list with `TimerBadge` (green/amber/red), urgent pinned on top, filters
- [ ] **Request detail**: raw message, parsed fields with yellow highlights for low confidence, editable, `SlotPicker`, Confirm/Decline
- [ ] **Camp tracker**: ranked call list, `CallScreen` with EN/SW script and one-tap outcomes, funnel chart
- [ ] **Result status**: search, `StageTimeline`, `FlagChip` (overdue/missing), Escalate button. **No result values anywhere**
- [ ] **Lab escalations** screen
- [ ] **Dashboard**: waiting count, median time to confirm, dropped = 0, camp funnel, open escalations
- [ ] **Audit log** table
- [ ] English/Kiswahili label toggle
- [ ] Playwright smoke test of the main flow
- [ ] `docs/demo-script.md`, record the **2-minute video**, lead the **finals pitch** with Evans

---

## ⏱️ 17. Build timeline

All times East Africa Time. If you're behind schedule, keep the checkpoints and use the [cut list](#-24-risks-and-cut-list).

```mermaid
gantt
    title Build night · Sat 28 → Sun 29 Nov 2026 (EAT)
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %H:%M

    section Checkpoints
    Build starts               :milestone, c0, 2026-11-28 19:30, 0d
    Check-in 1 (1 min/team)    :milestone, c1, 2026-11-28 22:30, 0d
    Check-in 2 (working skeleton) :milestone, c2, 2026-11-29 00:30, 0d
    Code freeze                :milestone, c3, 2026-11-29 04:15, 0d
    Hand-in repo + video       :milestone, c4, 2026-11-29 05:00, 0d
    Hospital staff test        :milestone, c5, 2026-11-29 06:00, 0d
    Finals                     :milestone, c6, 2026-11-29 06:15, 0d

    section Solomon · DB
    Schema + models            :s1, 2026-11-28 19:30, 2026-11-28 20:30
    Views + constraints        :s2, 2026-11-28 20:30, 2026-11-28 22:00
    Query support + reviews    :s3, 2026-11-28 22:00, 2026-11-29 04:15

    section Abdi · Data + eval
    Fixture generator          :a1, 2026-11-28 19:30, 2026-11-28 21:30
    Labelled eval sets         :a2, 2026-11-28 21:30, 2026-11-29 00:30
    Scoring + demo story data  :a3, 2026-11-29 00:30, 2026-11-29 03:30

    section Evans · Features + deploy
    Parser + danger + SLA      :e1, 2026-11-28 19:30, 2026-11-28 23:00
    Risk + TAT + matching      :e2, 2026-11-28 23:00, 2026-11-29 02:00
    Eval tuning + report       :e3, 2026-11-29 02:00, 2026-11-29 03:30
    Docker + LAN test          :e4, 2026-11-29 03:00, 2026-11-29 04:15

    section Pearl · Backend
    Skeleton + contract v1     :p1, 2026-11-28 19:30, 2026-11-28 21:00
    Inbox + confirm + SMS      :p2, 2026-11-28 21:00, 2026-11-29 00:30
    Camps + results + audit    :p3, 2026-11-29 00:30, 2026-11-29 03:00
    Tests + hardening          :p4, 2026-11-29 03:00, 2026-11-29 04:15

    section Phidel · Frontend
    Setup + mocks + login      :f1, 2026-11-28 19:30, 2026-11-28 21:30
    Inbox + request detail     :f2, 2026-11-28 21:30, 2026-11-29 00:30
    Camp + results screens     :f3, 2026-11-29 00:30, 2026-11-29 02:30
    Dashboard + polish         :f4, 2026-11-29 02:30, 2026-11-29 04:15
    Video                      :f5, 2026-11-29 04:15, 2026-11-29 05:00
```

**Checkpoint goals**

| Checkpoint | Must be true |
|---|---|
| **Check-in 1 · 10:30 PM** | 1-minute pitch ready · schema live · seed data loaded · parser returns JSON for a sample message |
| **Check-in 2 · 12:30 AM** | **Module 1 end to end on screen:** SMS/typed message → Claude draft → slot → confirm → SMS sent (sandbox) |
| **2:30 AM** | Module 3: stage timeline, overdue/missing flags, escalation |
| **3:30 AM** | Module 2: call list, outcomes, funnel · accuracy report generated |
| **4:15 AM freeze** | No new features. Bug fixes, README, screenshots, MIT licence only |
| **5:00 AM** | Repo pushed + 2-minute video handed in |

---

## 🧩 18. Tooling: plugins, MCP servers and skills per member

> [!NOTE]
> **Claude Code** needs a paid Claude plan or an API key. The slides say free Claude accounts work for the night, so a teammate on a free account can use Claude in the browser, a teammate's account, or the paid build stations at the front. Log in **before 7:30 PM**.
> Install Claude Code: see the [official docs](https://code.claude.com/docs/en/overview). Plugin docs: [install plugins](https://code.claude.com/docs/en/plugins/install.md) · MCP docs: [MCP](https://code.claude.com/docs/en/mcp.md) · Skills docs: [skills](https://code.claude.com/docs/en/skills.md).

### 18.1 Everyone installs these

```bash
# ── Plugins (inside Claude Code; the official marketplace is registered automatically) ──
/plugin install commit-commands@claude-plugins-official    # clean commits, push, PRs
/plugin install code-review@claude-plugins-official        # review before merging
/plugin install feature-dev@claude-plugins-official        # guided feature workflow

# ── Anthropic's skills marketplace ──
/plugin marketplace add anthropics/skills

# ── MCP servers (run in your terminal, not inside Claude Code) ──
# GitHub: issues, PRs, branches. Needs a GitHub personal access token.
claude mcp add --transport http github https://api.githubcopilot.com/mcp/ \
  --header "Authorization: Bearer $GITHUB_PAT"

# Context7: up-to-date library docs (FastAPI, SQLAlchemy, React, Anthropic SDK)
claude mcp add context7 -- npx -y @upstash/context7-mcp

# Check everything is connected
claude mcp list
```

> On Claude Code 2.1.1 or newer, if the GitHub header doesn't apply, GitHub's own guide uses:
> `claude mcp add-json github '{"type":"http","url":"https://api.githubcopilot.com/mcp","headers":{"Authorization":"Bearer YOUR_GITHUB_PAT"}}'`

### 18.2 Per member

```mermaid
flowchart TB
    ALL["🌍 Everyone<br/>commit-commands · code-review · feature-dev<br/>GitHub MCP · Context7 MCP · CLAUDE.md"]

    SOL["🗄️ Solomon<br/>+ Python language-server plugin<br/>+ sqlite3 CLI / DB Browser for SQLite"]
    ABD["🧬 Abdi<br/>+ document-skills (xlsx for camp lists)<br/>+ Python language-server plugin"]
    EVA["🧠 Evans<br/>+ security-guidance plugin<br/>+ Docker Desktop<br/>+ Context7 for Anthropic SDK docs"]
    PEA["⚙️ Pearl<br/>+ security-guidance plugin<br/>+ pr-review-toolkit plugin<br/>+ Python language-server plugin"]
    PHI["🎨 Phidel<br/>+ frontend-design plugin<br/>+ Playwright MCP<br/>+ example-skills (webapp-testing)<br/>+ TypeScript language-server plugin"]

    ALL --> SOL & ABD & EVA & PEA & PHI
```

| Member | Install | Command | Why |
|---|---|---|---|
| **Solomon** | Python language server | `/plugin` → search *python* → install the official LSP plugin | Type errors in `models.py` caught as you type |
| | sqlite3 CLI or DB Browser for SQLite | OS package manager / sqlitebrowser.org | Inspect and query `mapokezi.db` directly |
| **Abdi** | Document skills | `/plugin install document-skills@anthropic-agent-skills` | Build and read Excel camp lists (xlsx skill) |
| | Python language server | as above | Fixture generator and eval scripts |
| **Evans** | Security guidance | `/plugin install security-guidance@claude-plugins-official` | Flags risky code (secrets, injection) while building parser and deploy |
| | Docker Desktop | docker.com | Build and test `deploy/` images |
| | Context7 | (already added) | Ask for current Anthropic SDK tool-use docs |
| **Pearl** | Security guidance | `/plugin install security-guidance@claude-plugins-official` | Auth, roles and webhook safety |
| | PR review toolkit | `/plugin install pr-review-toolkit@claude-plugins-official` | Deeper review of tests, error handling |
| | Python language server | as above | FastAPI and Pydantic types |
| **Phidel** | Frontend design | `/plugin install frontend-design@claude-plugins-official` | Distinctive, polished UI instead of generic AI look |
| | Playwright MCP | `claude mcp add playwright -- npx -y @playwright/mcp@latest` | Claude drives a real browser to check your screens |
| | Example skills | `/plugin install example-skills@anthropic-agent-skills` | Includes **webapp-testing** (Playwright testing of local apps) |
| | TypeScript language server | `/plugin` → search *typescript* → install the official LSP plugin | Type errors in React components caught as you type |

### 18.3 Shared `CLAUDE.md` (commit this first)

```markdown
# Mapokezi · instructions for Claude Code

Project: front-desk work queue for a Nairobi hospital (hackathon, Track 2).
Read README.md sections 5, 9, 10 and 16 before changing code.

## Non-negotiable rules
- Fictional data only. Never add real names, phone numbers or patient data.
- Staff decide: never write code that books, escalates or sends SMS without a staff action.
- Reception must never see result values. Mapokezi stores stages, not values.
- Every create/update/confirm/escalate writes an audit entry.
- Claude receives message text only, never database records.
- Claude unreachable → fall back to manual entry. The app must work offline.

## Conventions
- Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic v2. Type hints everywhere.
- Phone numbers in E.164 (+2547XXXXXXXX).
- API base path /api/v1. Match the contract in README section 10 exactly.
- Frontend: React + TypeScript + Tailwind; components in src/components, pages in src/pages.
- Config lives in config/*.yaml, never hard-coded thresholds.
- Branch per task (db/, data/, feat/, api/, ui/, deploy/). PR to main. Evans merges.
```

---

## 🚀 19. Getting started

### 19.1 Prerequisites

- Python 3.11+, Node.js 20+, Git
- An Anthropic API key (for the runtime parser)
- An Africa's Talking **sandbox** API key (username is always `sandbox`)
- Optional: Docker Desktop

### 19.2 Environment

```bash
cp .env.example .env
```

```ini
# .env.example
ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=claude-haiku-5-5
CLAUDE_ENABLED=true

AT_USERNAME=sandbox
AT_API_KEY=
AT_SENDER_ID=
SMS_ENABLED=true

DATABASE_URL=sqlite:///./mapokezi.db
SECRET_KEY=change-me
TIMEZONE=Africa/Nairobi
```

### 19.3 Run locally

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.init_db                                   # creates tables
python ../database/seed/generate_fixtures.py --seed 42  # loads fictional data
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
# API docs → http://localhost:8000/docs

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev
# App → http://localhost:5173

# 3. Accuracy report
python eval/run_eval.py --set all --parser both --out reports/accuracy.md

# 4. Tests
cd backend && pytest -q
```

**`backend/requirements.txt`**

```text
fastapi
uvicorn[standard]
sqlalchemy>=2.0
pydantic>=2
pydantic-settings
python-multipart
anthropic
africastalking
rapidfuzz
openpyxl
pyyaml
pytest
httpx
```

**Demo logins** (fictional): `reception / 1111` · `nurse / 2222` · `lab / 3333` · `admin / 4444`

---

## 📦 20. Deployment

**Owner: Evans.** Goal: *"build like it goes live on Monday."*

### 20.1 One command with Docker

```bash
docker compose -f deploy/docker-compose.yml up --build
# Open http://<this-pc-ip>:8000 from any PC on the hospital network
```

### 20.2 Without Docker (hospital PC, no admin rights)

```bash
./deploy/run_offline.sh
# builds the frontend once, serves it from FastAPI on 0.0.0.0:8000
```

### 20.3 Going live checklist for the hospital

- [ ] Replace fictional seed data with an empty database
- [ ] Clinicians set `config/risk.yaml`; lab sets `config/turnaround.yaml`
- [ ] Change all PINs and `SECRET_KEY`
- [ ] Decide on Claude use with the Data Protection Officer (`CLAUDE_ENABLED`)
- [ ] Switch Africa's Talking from sandbox to the hospital's live account and sender ID
- [ ] Nightly `scripts/backup.sh` via Task Scheduler / cron

---

## 🌿 21. Git workflow

```mermaid
gitGraph
    commit id: "init: README + CLAUDE.md"
    branch db/schema
    commit id: "schema + models"
    checkout main
    merge db/schema
    branch api/skeleton
    commit id: "FastAPI + contract v1"
    checkout main
    merge api/skeleton
    branch ui/inbox
    commit id: "inbox + request detail"
    checkout main
    branch feat/parser
    commit id: "Claude parser + danger words"
    checkout main
    merge feat/parser
    merge ui/inbox
    commit id: "check-in 2: Module 1 end to end"
```

- Branch prefixes: `db/` (Solomon) · `data/` (Abdi) · `feat/` and `deploy/` (Evans) · `api/` (Pearl) · `ui/` (Phidel)
- Small PRs, merged often. **Evans merges to `main`.** Run `/code-review` before asking for a merge.
- Commit style: `feat(inbox): add SLA timer badge`, `fix(api): block double booking`
- **Never commit `.env` or any real data.**

---

## 🎬 22. Demo script (2-minute video)

**One patient, all three problems.** Owner: Phidel. Evans drives the screen.

```mermaid
journey
    title Wanjiru's journey through Mapokezi
    section Camp
      Screened at diabetes camp: 3: Wanjiru
      Never called, shows red on tracker: 1: Wanjiru
    section Outreach
      Nurse calls from ranked list: 4: Nurse
      Wanjiru texts in Kiswahili to book: 4: Wanjiru
    section Front desk
      Claude drafts, receptionist confirms: 5: Receptionist
      Confirmation SMS arrives: 5: Wanjiru
    section Results
      Asks where her result is: 2: Wanjiru
      Reception sees overdue flag, escalates: 5: Receptionist
      Told status, not value: 4: Wanjiru
```

| Time | Scene | What's on screen |
|---|---|---|
| 0:00–0:15 | **The problem** | "Booking requests slip, camp referrals go uncalled, and reception can't answer *where's my result?*" |
| 0:15–0:35 | **Camp tracker** | Wanjiru, high risk, red, never called. Nurse logs the call |
| 0:35–1:05 | **Booking inbox** | Her Kiswahili SMS arrives → Claude draft with highlights → slot → Confirm → SMS sent. Also show a danger message pinned on top |
| 1:05–1:30 | **Result status** | "HbA1c at Processing for 30 h, expected 24 h, OVERDUE" → Escalate. No values on screen |
| 1:30–1:50 | **Proof** | Accuracy table vs regex baseline · zero dropped requests · audit log |
| 1:50–2:00 | **Close** | "Works offline. Staff decide everything. Free and open source for Guru Nanak." |

---

## 🎤 23. Judge Q&A prep

| Likely question | Our answer |
|---|---|
| *What if Claude gets a field wrong?* | Low-confidence fields are highlighted, and nothing is booked until staff confirm. Our accuracy report shows the error rate for each field. |
| *What happens when the internet is down?* | The queue, timers, slots, camp tracker and result status all run on the LAN. Requests open as a manual form. SMS sends when the connection returns. |
| *Is patient data sent to an AI?* | Only the text of the patient's own message, never database records. Claude can be switched off completely with one setting. |
| *Could this give dangerous advice?* | No. It never replies with medical content. Danger words make staff call the patient. |
| *How do you know it's accurate?* | 150 labelled fictional messages in three languages, compared against a regex baseline, plus planted overdue and missing samples. |
| *Who maintains it?* | Thresholds and word lists are plain YAML files that hospital staff can edit. SQLite, one PC, MIT licence. |
| *Why not just use the existing HMS appointment module?* | Those take bookings that are already clean. Mapokezi handles the messy part before that: free-text requests in Kiswahili, nothing slipping, camp follow-up and result chasing. It can feed any HMS later. |
| *What does it cost to run?* | One existing PC, free software, and the smallest Claude model for short messages. With Claude off, it costs nothing. |

---

## ⚠️ 24. Risks and cut list

| Risk | Mitigation |
|---|---|
| Claude rate limit or credits run out | Switch to a teammate's key; manual fallback still demos fine |
| Africa's Talking sandbox issues | Show the outgoing SMS in an on-screen "sent messages" panel |
| Frontend falls behind | Phidel builds on mocks from minute one; cut polish, keep flows |
| Merge conflicts near the freeze | Small PRs, Evans merges, nothing new after 4:15 AM |
| Wi-Fi drops at the venue | Run the whole demo from one laptop with `CLAUDE_ENABLED=false` as backup |

**If you fall behind, cut in this order:**

```mermaid
flowchart LR
    C1["1️⃣ Patient RESULT SMS"] --> C2["2️⃣ Camp register photo import"]
    C2 --> C3["3️⃣ Kiswahili UI toggle"]
    C3 --> C4["4️⃣ Funnel chart (keep numbers)"]
    C4 --> C5["5️⃣ Dashboard polish"]
    NEVER["🚫 NEVER CUT<br/>Staff confirm step · status-not-values ·<br/>audit log · danger words · accuracy report"]
```

---

## ✅ 25. Definition of done

- [ ] All three modules work end to end on fictional data
- [ ] Every action that changes data writes an audit entry
- [ ] Reception role cannot reach any result value (tested)
- [ ] Double booking of a slot is impossible (tested)
- [ ] App works with `CLAUDE_ENABLED=false` and `SMS_ENABLED=false`
- [ ] `reports/accuracy.md` generated with real numbers and the baseline comparison
- [ ] Runs with one command on a second laptop over the LAN
- [ ] README up to date, screenshots in `docs/screenshots/`, MIT `LICENSE` present
- [ ] Repo pushed and 2-minute video handed in **by 5:00 AM**

---

## 📚 26. Sources

- Hackathon brief: *Claude Impact Lab: Health · Nairobi* slides (Claude Community Kenya, 28 Nov 2026)
- SHA one-time-password delays and manual fallback at hospitals: [The Standard: How SHA system glitches are disrupting hospitals](https://www.standardmedia.co.ke/counties/article/2001551541/how-sha-system-glitches-are-disrupting-hospitals)
- SHA platform outage, March 2026: [allAfrica: System failure at SHA halts critical healthcare approvals](https://allafrica.com/stories/202603020651.html)
- 83% of hospitals reporting difficulty verifying patient eligibility: [The Standard: Private and mission hospitals halt SHA services](https://standardmedia.co.ke/main-staging/health/health-science/article/2001512481/sick-nation-crisis-as-private-and-mission-hospitals-halt-sha-services)
- Africa's Talking Python SDK: [PyPI: africastalking](https://pypi.org/project/africastalking/)
- Claude Code plugins: [Anthropic marketplaces](https://code.claude.com/docs/en/plugins/anthropic-marketplaces.md) · [Installing plugins](https://code.claude.com/docs/en/plugins/install.md)
- Claude Code MCP: [MCP docs](https://code.claude.com/docs/en/mcp.md) · [GitHub MCP server install guide](https://github.com/github/github-mcp-server/blob/main/docs/installation-guides/install-claude.md)
- Anthropic skills: [github.com/anthropics/skills](https://github.com/anthropics/skills)

---

## 📄 27. Licence

**MIT**. Open source and donated to **Guru Nanak Ramgarhia Sikh Hospital**, as required by the hackathon rules.

<div align="center">

**Team Mapokezi** · Solomon · Abdi · Evans · Pearl · Phidel

*Built with Claude in one night at Hackhouse Africa, Nairobi.*

</div>