<div align="center">

# Mapokezi

### One front desk. Nothing slips.

**A staff-first booking, check-in queue and outreach system for Guru Nanak Ramgarhia Sikh Hospital, Nairobi**

Built at **Claude Impact Lab: Health, Nairobi** | Hackhouse Africa | 28-29 November 2026
**Track 2 of 3: Front desk and outreach**

Team: Solomon | Abdi | Evans | Pearl | Phidel

</div>

> [!IMPORTANT]
> **Hackathon rules we build by:**
> 1. Fictional data only. Never real patient data.
> 2. Open source, donated to the hospital.
> 3. **Staff decide, not the tool.** Every booking, queue call, call outcome, escalation and transfer in Mapokezi is confirmed by a person.

> [!WARNING]
> **Scope gate.** The slides say "Pick one" for the nine hospital problems. Before building past the core, an organiser must confirm whether a team may solve more than one problem. **The core (Booking inbox + Check-in queue) answers one problem: "Booking requests that slip."** Everything in the Stretch tier is built only after the core passes check-in 2 and only if the organisers allow it.

---

## Table of contents

1. [The problem](#1-the-problem)
2. [Our solution](#2-our-solution)
3. [Build tiers: what we build first](#3-build-tiers-what-we-build-first)
4. [What makes Mapokezi different](#4-what-makes-mapokezi-different)
5. [How it scores on the rubric](#5-how-it-scores-on-the-rubric)
6. [System architecture](#6-system-architecture)
7. [Core module A: Booking inbox](#7-core-module-a-booking-inbox)
8. [Core module B: Check-in queue tickets](#8-core-module-b-check-in-queue-tickets)
9. [Stretch module C: Result status](#9-stretch-module-c-result-status)
10. [Stretch module D: Camp tracker](#10-stretch-module-d-camp-tracker)
11. [Stretch module E: Hospital-to-hospital transfer](#11-stretch-module-e-hospital-to-hospital-transfer)
12. [Data model](#12-data-model)
13. [API contract](#13-api-contract)
14. [Claude integration](#14-claude-integration)
15. [Privacy, security and staff review](#15-privacy-security-and-staff-review)
16. [What works offline and what does not](#16-what-works-offline-and-what-does-not)
17. [Accuracy evaluation](#17-accuracy-evaluation)
18. [Tech stack](#18-tech-stack)
19. [Repository structure](#19-repository-structure)
20. [Team and task division](#20-team-and-task-division)
21. [Build timeline](#21-build-timeline)
22. [Tooling: plugins, MCP servers and skills per member](#22-tooling-plugins-mcp-servers-and-skills-per-member)
23. [Getting started](#23-getting-started)
24. [Deployment](#24-deployment)
25. [Git workflow](#25-git-workflow)
26. [Demo script (2-minute video)](#26-demo-script-2-minute-video)
27. [Judge Q&A prep](#27-judge-qa-prep)
28. [Known limitations and honest claims](#28-known-limitations-and-honest-claims)
29. [Risks and cut list](#29-risks-and-cut-list)
30. [Definition of done](#30-definition-of-done)
31. [Sources](#31-sources)
32. [Licence](#32-licence)

---

## 1. The problem

**Hospital problem (Track 2): "Booking requests that slip."** Requests come in by phone or online, in English or Kiswahili. Staff need to see free slots and confirm.

```mermaid
flowchart LR
    subgraph TODAY["Today at the front desk"]
        A1["Calls, SMS, web forms<br/>in English and Kiswahili"] --> A2["Written in a book<br/>or left on someone's phone"]
        A2 --> A3["No owner, no timer<br/>Patient never gets a slot"]
        B1["Patient arrives"] --> B2["Crowd at the counter<br/>no order, no wait estimate"]
        B2 --> B3["Booked patients wait behind walk-ins<br/>Frustration, people leave"]
    end
```

The rest of Track 2 has the same root cause: **front-desk work has no owner, no status and no timer.**

| Track 2 problem | What goes wrong today |
|---|---|
| Booking requests that slip (**our core**) | Requests are lost between channels and people |
| Lost after the health camp (stretch) | Camp referral lists go uncalled |
| "Where's my result?" (stretch) | Reception phones the lab and waits; lost samples go unnoticed |

**Why the system must survive network problems:** on 1 March 2026 a critical failure took down SHA's digital platform and halted pre-authorisation nationwide. A front desk can't stop working when a national system does (see [Sources](#31-sources)).

---

## 2. Our solution

**Mapokezi** (Kiswahili for *reception*) takes a patient **from request to being seen** without anything slipping:

```mermaid
flowchart LR
    R["Request arrives<br/>SMS, web, phone"] --> D["Claude drafts the booking<br/>staff check highlighted fields"]
    D --> C["Staff pick a free slot<br/>and confirm"]
    C --> S["Confirmation SMS<br/>in the patient's language"]
    S --> K["Patient arrives<br/>checks in, gets a ticket"]
    K --> Q["Fair queue<br/>display board, wait estimate"]
    Q --> V["Called to the room<br/>seen"]
```

**In one sentence:** *Every request becomes a tracked task that a person confirms, and every arriving patient gets a numbered ticket in a fair queue, so nobody is forgotten between the phone call and the consulting room.*

Every item in Mapokezi has an **owner, a status and a timer**, and **staff confirm every action**.

---

## 3. Build tiers: what we build first

```mermaid
flowchart TB
    subgraph CORE["CORE - must be excellent - one problem: Booking requests that slip"]
        A["A. Booking inbox<br/>any channel, Claude draft, staff confirm, SMS"]
        B["B. Check-in queue tickets<br/>numbered tickets, fair ordering, display board"]
        A --> B
    end
    subgraph STRETCH["STRETCH - only after check-in 2, only if organisers allow"]
        C["C. Result status<br/>stage timeline, overdue and missing flags"]
        D["D. Camp tracker<br/>ranked call list, funnel"]
        E["E. Hospital-to-hospital transfer<br/>consented, signed, encrypted package"]
    end
    CORE --> GATE{"Core passes check-in 2<br/>and organiser says yes?"}
    GATE -- yes --> STRETCH
    GATE -- no --> POLISH["Polish the core<br/>more accuracy testing, better UX"]
```

**Rule:** one excellent core beats five shallow modules. If the organisers say one problem per team, we stop at the core and spend the rest of the night making it better.

---

## 4. What makes Mapokezi different

| | Today: paper book, WhatsApp, a generic HMS appointment screen | Typical AI chatbot entry | **Mapokezi** |
|---|---|---|---|
| **Who decides** | Whoever picks up the phone | The bot books on its own | **Staff confirm every booking** |
| **Languages** | Depends on the receptionist | Usually English only | **English, Kiswahili, Sheng and mixtures**, parsed by Claude |
| **Requests slipping** | Invisible until a patient complains | Not addressed | **Every request has a timer**: amber at 1 h, red at 2 h |
| **Arrival** | Crowd at the counter | Not addressed | **Numbered ticket, fair ordering, display board, wait estimate** |
| **Booked vs walk-in** | Booked patients wait behind walk-ins | Not addressed | **Booked patients slot in at their time; walk-ins can't be starved** |
| **Emergencies in messages** | Missed in a busy inbox | AI gives medical advice | **Possible danger words go to the top for staff to call**. No medical advice, ever |
| **Moving between hospitals** | Patient carries papers, or starts again | Not addressed | **Stretch: consented, signed, encrypted transfer package** in FHIR format |
| **Network down** | Back to paper | Stops working | **Core keeps running on the hospital network**. Manual form replaces Claude |
| **Cost** | Licence fees | API-heavy | **Free, open source, SQLite, one existing PC, smallest Claude model** |

> **Pitch line:** *"Other tools either leave the front desk on paper or let an AI book patients on its own. Mapokezi lets Claude do the reading and drafting in any language, a person makes every decision, and patients wait in a fair, visible queue."*

---

## 5. How it scores on the rubric

These weights are from the judging slide: one rubric for every problem, one winner, ties decided by the hospital judge.

```mermaid
pie
    title Judging rubric - 100 points
    "Task improvement 30" : 30
    "Accuracy 25" : 25
    "Privacy and staff review 20" : 20
    "Usability 15" : 15
    "Cost and upkeep 10" : 10
```

| Criterion | Points | How we earn them | Proof in the demo |
|---|---|---|---|
| **Task improvement** | 30 | Track request status and queue work with explicit outcomes | Synthetic replay: unresolved at observation cutoff, confirmation time, SLA breaches, and queue waits |
| **Accuracy** | 25 | Labelled synthetic test set; accuracy for each extracted field; held-out set written by a teammate who doesn't tune the parser | `reports/accuracy.md` produced by `eval/run_eval.py`, compared with a regex-only baseline |
| **Privacy and staff review** | 20 | Staff confirm everything; role-based screens; insert-only audit log; only message text goes to Claude; display board shows ticket numbers, never names | Audit log screen; display board; reception view |
| **Usability** | 15 | One queue, one screen per job, keyboard-friendly, English/Kiswahili labels, colour-coded timers, printable tickets | Hospital staff test at 6 AM with no training |
| **Cost and upkeep** | 10 | SQLite, one PC, offline fallback, smallest Claude model, rules in plain YAML files, MIT licence | `deploy/` folder: one command on a hospital laptop |

---

## 6. System architecture

### 6.1 High-level architecture

```mermaid
flowchart TB
    subgraph CH["Intake channels"]
        SMS["Inbound SMS<br/>Africa's Talking - needs internet"]
        SIM["Simulate SMS button<br/>demo and offline testing"]
        WEB["Web booking form"]
        PHONE["Phone call<br/>typed in by receptionist"]
        KIOSK["Check-in desk or kiosk"]
    end

    subgraph FE["Frontend - React + Vite - Pearl"]
        UI1["Inbox and slot picker"]
        UI2["Check-in, counter and display board"]
        UI3["Dashboard and audit log"]
        UI4["Stretch screens"]
    end

    subgraph BE["Backend - FastAPI - Phidel"]
        API["REST API /api/v1"]
        WS["WebSocket /ws/queue"]
        AUTH["Staff login and roles"]
        AUDIT["Audit writer"]
        WH["SMS webhook and sender"]
    end

    subgraph ENG["Feature engines - Evans"]
        PARSE["Claude request parser"]
        DANGER["Danger-word safety net"]
        SLA["SLA timer rules"]
        QORD["Queue ordering and wait estimate"]
        FALLBACK["Offline fallback"]
        STR["Stretch engines<br/>result stages, camp risk, transfer packaging"]
    end

    subgraph DATA["Data - SQLite - Solomon and Abdi"]
        DB[("mapokezi.db")]
        CFG["config/*.yaml<br/>SLA, queue, danger words, turnaround, risk"]
        SEED["Fictional seed data<br/>and labelled eval sets"]
    end

    CLAUDE{{"Claude API<br/>claude-haiku-5-5"}}

    SMS --> WH
    SIM --> API
    WEB --> API
    PHONE --> UI1
    KIOSK --> UI2
    UI1 <--> API
    UI2 <--> API
    UI2 <--> WS
    UI3 <--> API
    UI4 <--> API
    API --> AUTH
    API --> AUDIT
    WH --> API
    API --> PARSE
    API --> DANGER
    API --> SLA
    API --> QORD
    API --> STR
    PARSE <-.->|"message text only"| CLAUDE
    PARSE -.->|"Claude unreachable"| FALLBACK
    API <--> DB
    ENG --> CFG
    SEED --> DB
```

### 6.2 Deployment on the hospital network

```mermaid
flowchart LR
    subgraph LAN["Hospital local network"]
        SERVER["One hospital PC<br/>FastAPI + built frontend + SQLite"]
        R1["Reception PC<br/>inbox and check-in"]
        R2["Consulting rooms<br/>counter screen"]
        TV["Waiting-room TV<br/>display board"]
        PR["Receipt printer<br/>tickets"]
        R1 -->|"http://server:8000"| SERVER
        R2 -->|"http://server:8000"| SERVER
        TV -->|"http://server:8000/display"| SERVER
        R1 --> PR
    end
    SERVER -.->|"needs internet"| CLAUDE{{"Claude API"}}
    SERVER -.->|"needs internet + public webhook URL"| AT["Africa's Talking SMS"]
    SERVER -.->|"stretch, needs internet or a file"| OTHER["Another hospital"]
```

**Design principle:** queue, timers, slots, check-in and the display board run on the hospital network. Claude, SMS and live transfers are **add-ons that need internet**. When they are unreachable, staff fill in a manual form and the desk keeps working. See [section 16](#16-what-works-offline-and-what-does-not).

### 6.3 Request lifecycle

```mermaid
stateDiagram-v2
    [*] --> New: request arrives
    New --> Urgent: possible danger words
    New --> Drafted: Claude parsed it
    New --> NeedsManual: offline or low confidence
    Urgent --> Drafted: staff called patient
    NeedsManual --> Drafted: receptionist completes form
    Drafted --> Confirmed: staff choose slot and confirm
    Drafted --> Declined: duplicate or not a booking
    Confirmed --> CheckedIn: patient arrives, ticket issued
    Confirmed --> NoShow: did not arrive
    CheckedIn --> Seen: called and served
    Seen --> [*]
    NoShow --> [*]
    Declined --> [*]
```

---

## 7. Core module A: Booking inbox

### 7.1 Features

| # | Feature | Detail |
|---|---|---|
| 1 | **Unified inbox** | SMS (Africa's Talking webhook), web form, receptionist-typed phone calls, and a **Simulate SMS** button all land in one list |
| 2 | **Claude drafts the booking** | Name, phone, service or clinic, preferred day and time, new or returning patient, language. Low-confidence fields are **highlighted** for the receptionist to check |
| 3 | **Free slots beside the draft** | Next free slots for the requested clinic, closest to the patient's preference first |
| 4 | **Confirm, then SMS** | Receptionist clicks a slot and **Confirm**. Confirmation SMS in the patient's language. **Nothing is ever booked automatically** |
| 5 | **SLA timers** | Every request shows its age. **Amber after 60 min, red after 120 min** (`config/sla.yaml`). Counter of waiting requests always visible |
| 6 | **Danger-word safety net** | Possible emergencies go to the top for staff to call. A safety net, not a diagnosis. See [14.5](#145-danger-word-safety-net) |
| 7 | **Offline fallback** | If Claude is unreachable, the request opens as a blank form. The queue never stops |
| 8 | **Duplicate request check** | Same phone number twice within 24 h is grouped, not double-booked |

### 7.2 Booking flow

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
    API->>DW: scan normalised text
    alt possible danger words
        DW-->>API: urgent or check
        API->>DB: set priority
    end
    API->>CL: message text and today's date
    alt Claude reachable
        CL-->>API: structured fields, confidence, urgency hint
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

### 7.3 What the receptionist sees

```text
+----------------------------------------------------------------------+
| [AMBER] 47 min | SMS | Kiswahili                                      |
| "Habari, nataka kuona daktari wa sukari Jumanne asubuhi,             |
|  ni Wanjiru 0712 345 678"                                            |
+----------------------------------------------------------------------+
| Name        Wanjiru                         [CHECK] surname missing    |
| Phone       +254 712 345 678                [OK]                       |
| Service     Diabetes clinic                 [OK]                       |
| Preferred   Tue 1 Dec, morning              [OK]                       |
| Returning?  unknown                         [CHECK] ask patient        |
+----------------------------------------------------------------------+
| Free slots: [Tue 08:30] [Tue 09:00] [Tue 10:30] [Wed 08:30]          |
|                                  [ Confirm and send SMS ] [ Decline ] |
+----------------------------------------------------------------------+
```

---

## 8. Core module B: Check-in queue tickets

Like a bank queue: patients take a number, wait in order, and see their number called on a screen. Unlike a bank, **booked patients are slotted in at their appointment time** and **walk-ins can't be pushed back forever**.

### 8.1 Features

| # | Feature | Detail |
|---|---|---|
| 1 | **Check-in** | Receptionist (or a self-service kiosk) finds today's booking by phone number, or registers a walk-in. One click issues a ticket |
| 2 | **Ticket** | Lane prefix plus number, e.g. **A014** (General OPD), **D007** (Diabetes clinic). Printed on a receipt printer from the browser; optional SMS with the ticket and position |
| 3 | **Fair ordering** | Staff-set urgent first, then staff-set priority (elderly, pregnant, disability), then booked patients whose time has come, then walk-ins in arrival order. **Anti-starvation rule:** every 3rd call goes to the longest-waiting walk-in (configurable) |
| 4 | **Counter screen** | Each room or counter has **Call next**, **Recall**, **Skip**, **Start**, **Done**. After 3 recalls with no answer the ticket becomes *no-show* |
| 5 | **Display board** | Full-screen page for the waiting-room TV: "Now serving A014, Room 3" plus the next five tickets. **Ticket numbers only, never names.** Chime and spoken announcement in English and Kiswahili (browser speech, works offline where the computer has voices installed) |
| 6 | **Wait estimate** | Position in line x recent median service time for that lane, divided by open counters. Shown on the ticket and the board |
| 7 | **Near-turn SMS** | Optional: "You are 3rd in line, please come to Room 3" when internet is available |
| 8 | **Queue metrics** | Median wait, longest wait, patients served per hour, no-shows, by lane |
| 9 | **Live updates** | WebSocket pushes changes to every screen at once |

### 8.2 Ticket lifecycle

```mermaid
stateDiagram-v2
    [*] --> Waiting: ticket issued at check-in
    Waiting --> Called: counter presses Call next
    Called --> Serving: patient arrives at room
    Called --> Called: recall, max 3
    Called --> NoShow: 3 recalls, no answer
    Called --> Waiting: staff skip, back in line
    Serving --> Done: staff press Done
    Done --> [*]
    NoShow --> [*]
```

### 8.3 Queue ordering rule (Evans implements, staff configure)

```mermaid
flowchart TB
    START["Counter presses Call next"] --> U{"Any staff-marked<br/>urgent tickets?"}
    U -- yes --> CU["Call oldest urgent"]
    U -- no --> F{"Is this the 3rd call<br/>since a walk-in was served?"}
    F -- yes --> CW["Call longest-waiting walk-in"]
    F -- no --> PR{"Any staff-marked<br/>priority tickets?"}
    PR -- yes --> CP["Call oldest priority"]
    PR -- no --> BK{"Any booked patient whose<br/>slot started within 15 min?"}
    BK -- yes --> CB["Call earliest slot"]
    BK -- no --> CW2["Call oldest walk-in"]
```

```yaml
# config/queue.yaml (EXAMPLE VALUES, the hospital sets these)
lanes:
  - { code: GOPD, prefix: A, name: "General outpatient" }
  - { code: DIAB, prefix: D, name: "Diabetes clinic" }
  - { code: HTN,  prefix: H, name: "Hypertension clinic" }
  - { code: ANC,  prefix: M, name: "Antenatal clinic" }
booked_grace_minutes: 15
walk_in_every_nth_call: 3
max_recalls: 3
near_turn_sms_position: 3
```

### 8.4 Check-in to consulting room

```mermaid
sequenceDiagram
    autonumber
    actor P as Patient
    actor R as Receptionist
    participant API as FastAPI backend
    participant Q as Queue engine
    participant WS as WebSocket
    participant TV as Display board
    actor D as Doctor at Room 3

    P->>R: "I have a 9:00 booking"
    R->>API: check in by phone number
    API->>Q: issue ticket for booked patient
    Q-->>API: D007, position 4, about 18 min
    API-->>R: print ticket D007
    API->>WS: queue changed
    WS-->>TV: update waiting list
    D->>API: Call next
    API->>Q: choose next ticket by rule
    Q-->>API: D007
    API->>WS: D007 to Room 3
    WS-->>TV: "Now serving D007, Room 3" with chime
    P->>D: arrives
    D->>API: Start, then Done
    API->>API: record service time for wait estimates
```

---

## 9. Stretch module C: Result status

**Problem:** "Where's my result?" Reception needs the test's latest step, and a flag if it's old or missing.

| # | Feature | Detail |
|---|---|---|
| 1 | **Stage timeline** | ordered, sample collected, received in lab, processing, verified, ready |
| 2 | **Reception search** | By name, phone or request number. Latest stage, when, and who handled it |
| 3 | **Overdue flag** | A stage is past that test's expected turnaround (`config/turnaround.yaml`) |
| 4 | **Missing flag** | Sample collected but not received in lab within 4 h, so it may be lost |
| 5 | **One-click escalation** | Pre-filled note to the lab, logged |
| 6 | **Status, never values** | Mapokezi never stores or shows result values |

```mermaid
stateDiagram-v2
    [*] --> Ordered
    Ordered --> SampleCollected
    SampleCollected --> ReceivedInLab
    ReceivedInLab --> Processing
    Processing --> Verified
    Verified --> Ready
    Ready --> [*]
    SampleCollected --> MissingFlag: not received within limit
    Processing --> OverdueFlag: past expected turnaround
    MissingFlag --> Escalated: reception escalates
    OverdueFlag --> Escalated: reception escalates
    Escalated --> ReceivedInLab: lab finds sample
    Escalated --> Processing: lab resumes
```

```yaml
# config/turnaround.yaml (EXAMPLE VALUES, the lab sets these)
defaults:
  sample_collected_to_received_hours: 4
tests:
  FBC:     { name: "Full blood count", ready_within_hours: 4 }
  HBA1C:   { name: "HbA1c", ready_within_hours: 24 }
  UECS:    { name: "Urea, electrolytes, creatinine", ready_within_hours: 6 }
  CULTURE: { name: "Culture and sensitivity", ready_within_hours: 72 }
```

---

## 10. Stretch module D: Camp tracker

**Problem:** diabetes or blood-pressure camp referrals go uncalled.

| # | Feature | Detail |
|---|---|---|
| 1 | **Import** | Camp list from CSV or Excel only. (No photo import: it would send names and readings to an AI.) |
| 2 | **Match** | Checked against existing patients by phone and name similarity, staff confirm matches |
| 3 | **Ranked call list** | Hospital-set thresholds in `config/risk.yaml` push higher readings up the list |
| 4 | **Call screen** | Short script in English and Kiswahili. One-tap outcomes |
| 5 | **Books through Module A** | Same slot picker |
| 6 | **Funnel** | Screened, referred, called, booked, attended |

```mermaid
stateDiagram-v2
    [*] --> NotCalled: imported
    NotCalled --> NoAnswer: call failed
    NoAnswer --> NoAnswer: retry, max 3
    NoAnswer --> SmsReminder: 3 attempts failed
    NotCalled --> Booked: patient agrees
    NoAnswer --> Booked: patient agrees
    SmsReminder --> Booked: patient replies
    SmsReminder --> Lost: no response in 7 days
    NotCalled --> Declined: patient declines
    Booked --> Attended
    Booked --> NoShow
    Attended --> [*]
    Declined --> [*]
    Lost --> [*]
    NoShow --> [*]
```

> [!WARNING]
> Risk thresholds are **placeholders for the demo**. Real values must be set by the hospital's clinicians. The tool orders a call list. It never diagnoses.

---

## 11. Stretch module E: Hospital-to-hospital transfer

**Need:** a patient moves to another hospital, or arrives at Guru Nanak from one. Their front-desk record (who they are, upcoming bookings, referral reason, pending test stages) should travel with them **with their consent**, instead of starting from zero.

> [!NOTE]
> **Scope, honestly:** Mapokezi holds front-desk data, not the clinical record. Full clinical records move through the hospital's HMS and Kenya's national Health Information Exchange. Mapokezi's package uses the **HL7 FHIR R4** standard so it can plug into that exchange later. In production, the hospital's Data Protection Officer must approve the consent process under the Data Protection Act 2019 and the Digital Health Act 2023.

### 11.1 How it works

| Step | Sending hospital | Receiving hospital |
|---|---|---|
| 1 | Staff open the patient and choose **Transfer to facility** | |
| 2 | Choose the receiving facility (from a facility list with registry codes) and the reason | |
| 3 | **Record consent**: patient agrees, staff name and time logged. (When online: optional SMS code to the patient's phone) | |
| 4 | Mapokezi builds a **FHIR R4 Bundle**: Patient, upcoming Appointments, referral reason, pending test stages. **Minimum necessary data only** | |
| 5 | Package is **signed** with the sending hospital's private key (Ed25519) and **encrypted** to the receiving hospital's public key | |
| 6 | Delivered by **direct push** when both are online, or as an **encrypted file** handed over | Package appears in **Incoming transfers** |
| 7 | | Mapokezi **verifies the signature**: "Signed by Guru Nanak Ramgarhia Sikh Hospital" |
| 8 | | Staff **match** it to an existing patient or create a new one, then **confirm** a booking. Nothing is created automatically |
| 9 | Both sides write audit entries. Package expires after 7 days and can be imported **once** | |

### 11.2 Transfer flow

```mermaid
sequenceDiagram
    autonumber
    actor S as Staff at Guru Nanak
    participant A as Mapokezi at Guru Nanak
    participant B as Mapokezi at receiving hospital
    actor T as Staff at receiving hospital

    S->>A: start transfer, choose facility, record consent
    A->>A: build FHIR bundle, minimum data
    A->>A: sign with Guru Nanak private key
    A->>A: encrypt to receiving hospital public key
    alt both online
        A->>B: POST /api/v1/transfers/inbound
    else offline
        A-->>S: download encrypted transfer file
        S-->>T: hand over file
        T->>B: upload file
    end
    B->>B: decrypt, verify signature, check expiry and one-time use
    B-->>T: incoming transfer, verified sender
    T->>B: match or create patient, confirm booking
    B->>B: audit entry
```

### 11.3 Security rules for transfers

- Each hospital has an Ed25519 signing key pair and an X25519 encryption key pair (PyNaCl). Private keys never leave that hospital's server.
- Hospitals exchange **public keys once**, out of band, stored in `config/facilities.yaml`.
- Each package has a unique ID and expiry. The receiver rejects expired, reused, tampered or unsigned packages.
- Packages contain no result values (Mapokezi never stores them).

---

## 12. Data model

```mermaid
erDiagram
    STAFF ||--o{ AUDIT_LOG : performs
    PATIENT ||--o{ BOOKING_REQUEST : makes
    CLINIC ||--o{ SLOT : offers
    BOOKING_REQUEST |o--o| SLOT : "booked into"
    QUEUE_LANE ||--o{ QUEUE_TICKET : issues
    QUEUE_LANE ||--o{ COUNTER : has
    COUNTER |o--o{ QUEUE_TICKET : serves
    PATIENT |o--o{ QUEUE_TICKET : holds
    BOOKING_REQUEST |o--o| QUEUE_TICKET : "checked in as"
    PATIENT ||--o{ LAB_TEST : has
    LAB_TEST ||--o{ TEST_EVENT : "moves through"
    CAMP ||--o{ CAMP_REFERRAL : produces
    CAMP_REFERRAL ||--o{ CALL_ATTEMPT : has
    FACILITY ||--o{ TRANSFER : "sends or receives"
    PATIENT ||--o{ TRANSFER : "subject of"

    STAFF {
        int id PK
        string name
        string role "reception, counter, nurse, lab, admin"
        string pin_hash
    }
    PATIENT {
        int id PK
        string full_name
        string phone "E.164 +2547..."
        date dob
        string language "en or sw"
        datetime created_at
    }
    BOOKING_REQUEST {
        int id PK
        int patient_id FK
        string channel "sms, web, phone, simulated, camp, transfer"
        text raw_text
        json parsed_json
        float confidence
        string priority "normal, check, urgent"
        string status
        int owner_staff_id FK
        int slot_id FK
        datetime created_at
        datetime confirmed_at
    }
    CLINIC {
        int id PK
        string code "GOPD, DIAB, HTN, ANC"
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
    QUEUE_LANE {
        int id PK
        string code
        string prefix "A, D, H, M"
        string name
    }
    COUNTER {
        int id PK
        int lane_id FK
        string name "Room 3"
        bool is_open
    }
    QUEUE_TICKET {
        int id PK
        int lane_id FK
        int number
        string display_code "A014"
        int patient_id FK
        int booking_request_id FK
        string kind "booked or walk_in"
        string priority "normal, priority, urgent"
        string status "waiting, called, serving, done, no_show"
        int counter_id FK
        int recall_count
        datetime issued_at
        datetime called_at
        datetime served_at
        datetime done_at
    }
    LAB_TEST {
        int id PK
        int patient_id FK
        string test_code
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
    CAMP {
        int id PK
        string name
        date held_on
    }
    CAMP_REFERRAL {
        int id PK
        int camp_id FK
        string name
        string phone
        json readings
        string risk_level
        string stage
        int attempts
    }
    CALL_ATTEMPT {
        int id PK
        int referral_id FK
        int staff_id FK
        string outcome
        datetime at
    }
    FACILITY {
        int id PK
        string registry_code
        string name
        text sign_public_key
        text box_public_key
    }
    TRANSFER {
        string id PK "uuid"
        string direction "outbound or inbound"
        int facility_id FK
        int patient_id FK
        string consent_by "staff name"
        datetime consent_at
        string status "created, sent, received, imported, rejected, expired"
        datetime expires_at
    }
    AUDIT_LOG {
        int id PK
        int staff_id FK
        string action
        string entity
        string entity_id
        json details
        datetime at
    }
```

**Rules Solomon enforces in the schema:**
- Phone numbers stored in E.164 format (`+2547XXXXXXXX`).
- Indexes on `booking_request(status, created_at)`, `patient(phone)`, `queue_ticket(lane_id, status, issued_at)`, `test_event(lab_test_id, at)`.
- One confirmed request per slot (partial unique index on `booking_request(slot_id)` where status is `confirmed`).
- Ticket numbers unique per lane per day (`UNIQUE(lane_id, number, date(issued_at))`).
- `AUDIT_LOG` is insert-only: no update or delete anywhere in code.
- **No result values are stored anywhere.**
- `TRANSFER.id` is unique, so the same package can't be imported twice.

---

## 13. API contract

Base URL `/api/v1`. JSON in, JSON out. **Phidel owns this contract and freezes v1 early so Pearl can build against it.** FastAPI generates docs at `/docs`.

### 13.1 Core

| Method | Endpoint | Purpose | Role |
|---|---|---|---|
| `POST` | `/auth/login` | Staff PIN login, returns token | all |
| `GET` | `/requests?status=&priority=` | Inbox list with ages and SLA colour | reception |
| `POST` | `/requests` | Create request (web form or typed phone call) | reception, public form |
| `GET` | `/requests/{id}` | Request detail and parsed draft | reception |
| `PATCH` | `/requests/{id}` | Staff edit parsed fields | reception |
| `POST` | `/requests/{id}/reparse` | Re-run the Claude parser | reception |
| `POST` | `/requests/{id}/confirm` | Book a slot (`slot_id`), send SMS | reception |
| `POST` | `/requests/{id}/decline` | Decline with reason | reception |
| `GET` | `/slots?clinic=&from=&to=` | Free slots | reception |
| `POST` | `/webhooks/sms` | Africa's Talking inbound SMS | system |
| `POST` | `/dev/simulate-sms` | Inject a fake inbound SMS (only when `DEMO_MODE=true`) | admin |
| `POST` | `/queue/checkin` | Issue ticket for a booking or walk-in | reception |
| `GET` | `/queue/{lane}` | Waiting list with positions and estimates | reception, counter |
| `POST` | `/queue/counters/{id}/call-next` | Call next ticket by rule | counter |
| `POST` | `/queue/tickets/{id}/recall` | Recall a ticket | counter |
| `POST` | `/queue/tickets/{id}/skip` | Skip, back in line | counter |
| `POST` | `/queue/tickets/{id}/start` | Patient arrived at room | counter |
| `POST` | `/queue/tickets/{id}/done` | Finish service | counter |
| `PATCH` | `/queue/tickets/{id}/priority` | Staff set priority or urgent | reception |
| `GET` | `/display` | Public board data: ticket codes only | public on LAN |
| `WS` | `/ws/queue` | Live queue updates | all screens |
| `GET` | `/dashboard` | Headline metrics | admin |
| `GET` | `/audit?entity=&from=` | Audit log | admin |
| `GET` | `/health` | Liveness, Claude and SMS reachability | system |

### 13.2 Stretch

| Method | Endpoint | Purpose | Role |
|---|---|---|---|
| `GET` | `/results/search?q=` | Patient's tests with stage and flags | reception |
| `POST` | `/tests/{id}/events` | Lab records a stage change | lab |
| `POST` | `/tests/{id}/escalate` | Raise overdue or missing escalation | reception |
| `GET` | `/escalations?status=open` | Lab's escalation list | lab |
| `POST` | `/camps/{id}/import` | Upload CSV or Excel referrals | nurse |
| `GET` | `/camps/{id}/referrals?stage=` | Ranked call list | nurse |
| `POST` | `/referrals/{id}/attempts` | Log call outcome | nurse |
| `GET` | `/camps/{id}/funnel` | Funnel numbers | nurse, admin |
| `POST` | `/transfers` | Create outbound transfer with consent | reception, admin |
| `GET` | `/transfers/{id}/file` | Download encrypted package | reception, admin |
| `POST` | `/transfers/inbound` | Receive a package (push or upload) | system, reception |
| `POST` | `/transfers/{id}/import` | Staff confirm match and import | reception |

---

## 14. Claude integration

### 14.1 Where Claude is used

```mermaid
flowchart LR
    subgraph BUILD["While we build - Claude Code"]
        B1["Write and review code"]
        B2["Draft fictional patients,<br/>messages and timelines"]
        B3["Draft eval messages<br/>every label checked by a person"]
    end
    subgraph RUN["While the app runs - Claude API"]
        R1["Parse booking messages<br/>English, Kiswahili, Sheng, mixed"]
        R2["Second urgency signal<br/>alongside danger words"]
    end
    subgraph NEVER["Claude never"]
        N1["Books a slot or calls a ticket"]
        N2["Gives medical advice"]
        N3["Sees database records or result values"]
        N4["Approves a transfer"]
    end
```

### 14.2 Parser contract

- **Model:** `claude-haiku-5-5` (`ANTHROPIC_MODEL` in `.env`). Smallest and fastest model; the job is extraction, not reasoning.
- **Method:** forced tool use, so output is always JSON matching our schema.
- **Sent to Claude:** the message text and today's date. **Nothing from the database.**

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
  "urgency_hint": "none",
  "field_confidence": { "patient_name": 0.7, "phone": 0.99, "service": 0.93, "preferred_date": 0.9 },
  "missing_fields": ["surname", "is_returning_patient"]
}
```

### 14.3 Reference implementation (Evans)

```python
# backend/app/services/parser.py
import os
from datetime import date
from pathlib import Path
from anthropic import Anthropic

client = Anthropic()  # reads ANTHROPIC_API_KEY from the environment
MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
CLINICS = ["GOPD", "DIAB", "HTN", "ANC", "PAED", "DENTAL", "EYE"]
SYSTEM = (Path(__file__).parent.parent / "prompts" / "parse_request.md").read_text()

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
            "urgency_hint": {"type": "string", "enum": ["none", "possible", "likely"]},
            "field_confidence": {"type": "object", "additionalProperties": {"type": "number"}},
            "missing_fields": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["language", "reason_summary", "urgency_hint",
                     "field_confidence", "missing_fields"],
    },
}

def parse_request(text: str, today: date) -> dict | None:
    """Parsed fields, or None if Claude is unreachable (caller falls back to manual entry)."""
    if os.getenv("CLAUDE_ENABLED", "true").lower() != "true":
        return None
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
        return next(b.input for b in msg.content if b.type == "tool_use")
    except Exception:
        return None
```

### 14.4 System prompt (`backend/app/prompts/parse_request.md`)

```markdown
You extract booking details from messages sent to a Nairobi hospital's front desk.
Messages may be in English, Kiswahili, Sheng, or a mix, and may contain typos.

Rules:
- Only extract what the message says. Never invent a name, phone number or date.
- Resolve relative dates from "today" ("kesho" = tomorrow, "Jumanne ijayo" = next Tuesday).
- Map the service to one clinic code: GOPD (general), DIAB (sukari, diabetes),
  HTN (pressure, BP, presha), ANC (mimba, antenatal), PAED (mtoto, child),
  DENTAL (meno), EYE (macho).
- Normalise Kenyan phone numbers to +2547XXXXXXXX or +2541XXXXXXXX.
- urgency_hint: "likely" or "possible" if the message describes a possible emergency
  (for example chest pain, heavy bleeding, difficulty breathing, fainting, convulsions).
  You only flag. You never advise.
- Give each extracted field a confidence from 0 to 1. List anything missing.
- reason_summary: a neutral summary of what they want. Never a diagnosis or advice.
- Always call the record_booking_request tool.
```

### 14.5 Danger-word safety net

A **safety net for staff**, not a medical classifier. Two independent signals; a message is raised if **either** fires:

1. **Rules (work offline):** text is lower-cased, punctuation removed, repeated letters collapsed ("damuuu" becomes "damu"), then matched on **whole words and phrases** with common spelling variants from `config/danger_words.yaml`.
2. **Claude's `urgency_hint`** (when online).

**Negation:** if a negation word ("no", "not", "hakuna", "sina", "bila") appears up to three words before the phrase ("no bleeding", "sina maumivu ya kifua"), the message is marked **CHECK** (amber), not **URGENT** (red). It is never silently dropped: a missed emergency is worse than an extra check.

```yaml
# config/danger_words.yaml (starter list, the hospital extends it)
en: ["chest pain", "cant breathe", "can not breathe", "difficulty breathing",
     "heavy bleeding", "bleeding", "unconscious", "fainted", "seizure", "convulsion",
     "severe pain"]
sw: ["maumivu ya kifua", "siwezi kupumua", "kupumua kwa shida", "kutokwa na damu",
     "damu nyingi", "amezimia", "amezirai", "degedege", "maumivu makali"]
negations: ["no", "not", "never", "hakuna", "sina", "bila", "hana", "si"]
```

**When raised:** the request is pinned for staff to **call the patient now**. No automatic reply with medical content is ever sent.

---

## 15. Privacy, security and staff review

```mermaid
flowchart TB
    subgraph DECIDE["Staff decide"]
        D1["Every booking confirmed by a person"]
        D2["Every queue call made by a person"]
        D3["Every escalation and transfer approved by a person"]
    end
    subgraph MIN["Data minimisation"]
        M1["Only message text goes to Claude"]
        M2["Result values never stored or shown"]
        M3["Display board shows ticket numbers only"]
        M4["Transfers carry minimum necessary data"]
    end
    subgraph TRACE["Traceability"]
        T1["Insert-only audit log<br/>who, what, when, before and after"]
        T2["Role-based screens<br/>reception, counter, nurse, lab, admin"]
    end
    subgraph SAFE["Security"]
        S1["Hashed staff PINs, short-lived tokens"]
        S2["Signed and encrypted transfer packages"]
        S3["Secrets only in .env, never committed"]
        S4["Dependency and secret scanning before hand-in"]
    end
```

**Security checklist (owner: Evans, with Phidel on the backend items)**

- [ ] Staff PINs hashed (bcrypt via passlib or argon2); tokens expire after 8 hours
- [ ] Every route checks the role; the display endpoint exposes ticket codes only
- [ ] Pydantic validation on every input; SQLAlchemy queries only, no raw string SQL
- [ ] `/dev/simulate-sms` disabled unless `DEMO_MODE=true`
- [ ] Africa's Talking webhook only accepts expected fields; rate-limited
- [ ] CORS restricted to the hospital network origin
- [ ] `pip-audit` and `npm audit` clean of high-severity issues
- [ ] `gitleaks` scan finds no secrets in the repo history
- [ ] `.env` in `.gitignore`; `.env.example` has no real keys

**Law:** designed for data minimisation and purpose limitation under the Kenya Data Protection Act 2019. In production the hospital's Data Protection Officer approves the Claude API use, or runs Mapokezi with `CLAUDE_ENABLED=false`.

---

## 16. What works offline and what does not

| Feature | Hospital network only | Needs internet |
|---|---|---|
| Inbox, timers, manual entry | Yes | |
| Slot booking and confirmation | Yes | |
| Check-in, tickets, counter screens, display board | Yes | |
| Danger-word rules | Yes | |
| **Simulate SMS** (demo and testing) | Yes | |
| Claude parsing and urgency hint | | Yes |
| **Inbound SMS** | | Yes, plus a public webhook URL for Africa's Talking |
| Outbound SMS (confirmations, near-turn alerts) | | Yes |
| Transfer by encrypted file | Yes | |
| Transfer by direct push | | Yes |

**The demo never depends on the venue Wi-Fi:** inbound SMS is shown with the **Simulate SMS** button, and the whole demo also runs with `CLAUDE_ENABLED=false` as a backup.

---

## 17. Accuracy evaluation

**Owners:** Abdi builds the pending development data and scorer. Evans owns parser
integration and tuning. Pearl independently authors the holdout without seeing the
parser prompt; she shares it only for the final run. No holdout is committed on her
behalf.

| Set | Size | Contents | Reporting |
|---|---|---|---|
| eval/messages_labelled.jsonl | 150 | English, Kiswahili, Sheng and mixed messages; booking extraction, routing labels, and difficult slices | Per-field denominators, exact match, combined safety metrics, errors |
| eval/messages_holdout.jsonl | 30 | Pearl-authored, reviewed, hidden from tuning | Same metrics, separately locked after first run |
| eval/day_replay.json | 1 simulated day | 200 request events and 150 patient arrivals | Event-derived confirmation, unresolved, SLA, and queue outcomes |
| Stretch evaluation | Not enabled | Scope gate and stretch schema are not present | No stretch results |

The development set starts with all review statuses pending. An official message report
is blocked until a person has reviewed every record. The development-only
--allow-unreviewed option adds the watermark “DRAFT — LABELS NOT HUMAN-REVIEWED —
NOT FOR JUDGES.” See eval/README.md for the schema, review checklist, definitions,
denominators, and handoff contract.

~~~bash
# Development-only runner check; report is visibly watermarked
python eval/run_eval.py --set messages --parser both --allow-unreviewed --out /tmp/mapokezi-eval-draft.md

# Official development comparison, only after genuine review
python eval/run_eval.py --set messages --parser both --out reports/accuracy.md

# Pearl's first reviewed holdout run, after she provides the file
python eval/run_eval.py --set holdout --parser claude --out reports/accuracy.md --append

# Paired synthetic day replay
python eval/run_eval.py --set replay --out reports/accuracy.md --append
~~~

The parser comparison sends the same records to regex and Claude. Parser failures stay
in extraction denominators. Safety results combine danger.scan(text) with
danger.combine(rule_level, urgency_hint). Negated danger remains check. The set has
100 normal, 20 check, and 30 urgent routing labels; these are software-routing labels,
not clinically validated categories. The replay compares the same generated events
under FCFS and Mapokezi policies. FCFS is not an observed paper workflow and no
request loss rate is invented.

Every judge-facing number must come from a generated report and be described as
synthetic. Wilson 95% intervals show sampling uncertainty only. The small, authored
sets do not establish clinical safety, real-world accuracy, fairness, time saved, or
hospital impact. Do not commit reports/accuracy.md with hand-entered results.
## 18. Tech stack

| Layer | Choice | Why |
|---|---|---|
| Backend | Python 3.11+, FastAPI, Uvicorn | Fast to build, WebSockets built in, docs at `/docs` |
| Database | SQLite + SQLAlchemy 2.0 | One file, no server, runs on any hospital PC |
| AI | Anthropic Python SDK, `claude-haiku-5-5` | Cheap, fast extraction; forced tool use for clean JSON |
| SMS | Africa's Talking Python SDK (sandbox) | Kenyan SMS gateway; sandbox username is always `sandbox` |
| Crypto (stretch) | PyNaCl | Ed25519 signatures and sealed-box encryption for transfers |
| Matching | rapidfuzz | Name similarity for duplicate checks |
| File import | openpyxl, csv | Camp lists (stretch) |
| Frontend | React + Vite + TypeScript, Tailwind CSS, TanStack Query | Quick to build; WebSocket for the queue |
| Tickets | Browser print CSS for 58/80 mm receipt printers | No printer driver code needed |
| Testing | pytest + httpx; Playwright for the UI | API and UI checks before the freeze |
| Security tooling | pip-audit, npm audit, gitleaks | Dependency and secret scanning |
| Deploy | Docker Compose, or `run_offline.sh` | One command on a hospital laptop |

---

## 19. Repository structure

```text
mapokezi/
|-- README.md
|-- CLAUDE.md                   shared instructions for everyone's Claude Code
|-- LICENSE                     MIT
|-- .env.example
|-- .gitignore
|-- config/                     Evans - hospital-editable rules
|   |-- sla.yaml
|   |-- queue.yaml
|   |-- danger_words.yaml
|   |-- turnaround.yaml         stretch
|   |-- risk.yaml               stretch
|   `-- facilities.yaml         stretch
|-- database/                   Solomon + Abdi
|   |-- schema.sql              Solomon
|   |-- views.sql               Solomon
|   `-- seed/                   Abdi
|       |-- generate_fixtures.py
|       `-- data/
|-- backend/                    Phidel
|   |-- requirements.txt
|   |-- app/
|   |   |-- main.py
|   |   |-- config.py
|   |   |-- init_db.py          Solomon
|   |   |-- db.py               Solomon
|   |   |-- models.py           Solomon
|   |   |-- schemas.py
|   |   |-- auth.py
|   |   |-- audit.py
|   |   |-- ws.py               WebSocket hub
|   |   |-- routers/
|   |   |   |-- requests.py  slots.py  queue.py  display.py
|   |   |   |-- webhooks.py  dev.py    dashboard.py  audit.py
|   |   |   `-- results.py  camps.py  transfers.py      stretch
|   |   |-- services/           Evans
|   |   |   |-- parser.py  danger.py  sla.py  queue_engine.py  sms.py
|   |   |   `-- tat.py  risk.py  matching.py  transfer.py     stretch
|   |   `-- prompts/parse_request.md
|   `-- tests/
|-- frontend/                   Pearl
|   |-- package.json
|   `-- src/
|       |-- api/                client.ts, ws.ts, mocks/
|       |-- components/         TimerBadge, SlotPicker, TicketPrint, NowServing,
|       |                       StageTimeline, FlagChip, AuditTable
|       `-- pages/              Login, Inbox, RequestDetail, CheckIn, Counter,
|                               DisplayBoard, Dashboard, AuditLog, (stretch pages)
|-- eval/                       Abdi (data) + Evans (runner)
|   |-- messages_labelled.jsonl
|   |-- messages_holdout.jsonl  Pearl
|   |-- day_replay.json
|   `-- run_eval.py
|-- reports/accuracy.md         generated
|-- scripts/backup.sh           Solomon
|-- deploy/                     Evans
|   |-- Dockerfile
|   |-- docker-compose.yml
|   `-- run_offline.sh
`-- docs/
    |-- demo-script.md
    `-- screenshots/
```

---

## 20. Team and task division

### 20.1 Who owns what

```mermaid
flowchart TB
    subgraph M1["Member 1 - SOLOMON - Database lead"]
        S1["schema.sql, models.py, db.py, init_db.py"]
        S2["Indexes, constraints, views"]
        S3["Insert-only audit log"]
        S4["Backup script"]
    end
    subgraph M2["Member 2 - ABDI - Data and evaluation"]
        A1["Fictional data generator"]
        A2["Seed: patients, clinics, slots,<br/>lanes, counters, staff"]
        A3["Labelled eval set and day replay"]
        A4["Scoring logic in run_eval.py"]
    end
    subgraph M3["Member 3 - EVANS - Features and deployment"]
        E1["Claude parser and prompt"]
        E2["Danger words, SLA, queue engine,<br/>wait estimates"]
        E3["Offline fallback, security checks"]
        E4["Docker, run_offline.sh, LAN test"]
    end
    subgraph M4["Member 4 - PEARL - Frontend"]
        P1["All screens and design system"]
        P2["Inbox, slot picker, check-in,<br/>counter, display board, ticket print"]
        P3["Dashboard and audit log"]
        P4["Hold-out eval messages, 2-minute video"]
    end
    subgraph M5["Member 5 - PHIDEL - Backend"]
        F1["FastAPI app, routers, schemas"]
        F2["API contract v1, WebSocket hub"]
        F3["Auth, roles, audit writer"]
        F4["SMS webhook, sender, simulate SMS,<br/>finals pitch"]
    end
```

### 20.2 Hand-offs

```mermaid
flowchart LR
    SOL["Solomon<br/>schema and models"] -->|"models.py"| PHI["Phidel<br/>backend API"]
    SOL -->|"schema.sql"| ABD["Abdi<br/>seed data"]
    ABD -->|"seeded database"| PHI
    ABD -->|"eval sets"| EVA["Evans<br/>engines"]
    PHI -->|"API contract v1"| PEA["Pearl<br/>frontend"]
    EVA -->|"services"| PHI
    PHI -->|"working endpoints and WebSocket"| PEA
    PEA -->|"UI ready"| EVA
    EVA -->|"deployed build"| ALL(["Whole team<br/>code freeze"])
```

> **Until the API is live, Pearl builds against mock JSON** in `frontend/src/api/mocks/` matching [section 13](#13-api-contract). Nobody waits on anybody.

### 20.3 Detailed task lists

#### Member 1: Solomon (Database lead)

- [ ] `database/schema.sql` for all core tables in [section 12](#12-data-model); stretch tables in a separate block
- [ ] `backend/app/models.py` (SQLAlchemy 2.0), `db.py` (engine, session), `init_db.py`
- [ ] Indexes; one-confirmed-request-per-slot; unique ticket number per lane per day
- [ ] Insert-only `AUDIT_LOG` (no update or delete in models or API)
- [ ] `views.sql`: `v_inbox` (age in minutes, SLA colour), `v_queue_waiting` (position), `v_queue_metrics`
- [ ] Shared phone normaliser to E.164 (used by Evans and Phidel)
- [ ] `scripts/backup.sh`
- [ ] **First hand-off:** `models.py` to Phidel, `schema.sql` to Abdi
- [ ] Review every PR that touches `models.py`

#### Member 2: Abdi (Data and evaluation)

- [ ] `database/seed/generate_fixtures.py` with a fixed random seed:
  - [ ] 300 fictional patients with Kenyan names from many communities (Kikuyu, Luo, Luhya, Kamba, Kalenjin, Somali, Punjabi Sikh, coastal) and fictional numbers
  - [ ] 4 clinics and queue lanes, 6 counters, 2 weeks of slots
  - [ ] Staff accounts for every role with demo PINs
  - [ ] Stretch: lab tests with stage events; camp referrals; two fictional facilities with test key pairs
- [ ] `eval/messages_labelled.jsonl`: 150 messages with the correct answer for every field. Claude may draft, **a person checks every label**
- [ ] `eval/day_replay.json`: 200 requests and 150 arrivals over one simulated day
- [ ] Scoring functions in `eval/run_eval.py`
- [ ] Demo dataset: Wanjiru's full story seeded
- [ ] **Hand-offs:** seeded database to Phidel; eval sets to Evans

#### Member 3: Evans (Features and deployment)

- [ ] `services/parser.py` and `prompts/parse_request.md` ([section 14](#14-claude-integration))
- [ ] `services/danger.py`: normalisation, whole-word matching, negation window, combined with `urgency_hint`
- [ ] `services/sla.py`: age to green, amber, red
- [ ] `services/queue_engine.py`: ordering rule ([8.3](#83-queue-ordering-rule-evans-implements-staff-configure)), anti-starvation, recall limit, wait estimate from recent service times
- [ ] Offline fallback: parser returns `None`, request goes to `needs_manual`
- [ ] Regex baseline parser; run `eval/run_eval.py`; tune; publish `reports/accuracy.md`
- [ ] Security checklist ([section 15](#15-privacy-security-and-staff-review)): pip-audit, npm audit, gitleaks
- [ ] `deploy/`: Dockerfile, docker-compose.yml, run_offline.sh; test from a second laptop over the LAN
- [ ] Stretch engines: `tat.py`, `risk.py`, `matching.py`, `transfer.py` (FHIR bundle, PyNaCl sign and encrypt)
- [ ] **Owns merges to `main`** and the code freeze

#### Member 4: Pearl (Frontend)

- [ ] Vite + React + TypeScript + Tailwind; design tokens (calm palette, large readable type, high contrast for the TV board)
- [ ] `api/client.ts`, `api/ws.ts`, and mocks matching the contract
- [ ] **Login** with role
- [ ] **Inbox**: `TimerBadge`, urgent and check items pinned, filters, **Simulate SMS** button (demo mode)
- [ ] **Request detail**: raw message, parsed fields with low-confidence highlights, editable, `SlotPicker`, Confirm and Decline
- [ ] **Check-in**: find booking by phone or add walk-in, issue ticket, `TicketPrint` (receipt-printer CSS), set priority
- [ ] **Counter**: Call next, Recall, Skip, Start, Done
- [ ] **Display board**: full screen, `NowServing`, next five tickets, chime and spoken announcement, ticket codes only
- [ ] **Dashboard**: waiting requests, median time to confirm, unresolved requests at observation cutoff, median wait, served per hour
- [ ] **Audit log** table
- [ ] English and Kiswahili label toggle
- [ ] Playwright smoke test of the main flow
- [ ] Write `eval/messages_holdout.jsonl` (30 messages) without seeing the parser prompt
- [ ] Record the **2-minute video** with Evans

#### Member 5: Phidel (Backend)

- [ ] FastAPI skeleton, settings from `.env`, CORS for the LAN origin
- [ ] **Publish API contract v1 first** (Pydantic `schemas.py` + `/docs`)
- [ ] Core routers in [13.1](#131-core); stretch routers in [13.2](#132-stretch) after the scope gate
- [ ] `auth.py`: hashed PINs, token, role check on every route
- [ ] `audit.py`: audit entry for every create, update, confirm, call, escalate, transfer
- [ ] `ws.py`: WebSocket hub broadcasting queue changes
- [ ] `webhooks.py` (Africa's Talking inbound) and `dev.py` (simulate SMS, only in demo mode)
- [ ] `services/sms.py` wiring: confirmations and near-turn alerts in the patient's language, logged
- [ ] Wire Evans's services into the routers
- [ ] pytest: confirm flow; double booking blocked; ticket ordering; reception can't reach result values; audit written
- [ ] Serve the built frontend from FastAPI for single-machine deploy
- [ ] Lead the **finals pitch** with Evans

---

## 21. Build timeline

All times East Africa Time. **The checkpoints are fixed by the organisers. Shift the task bars to match when you actually start.**

```mermaid
gantt
    title Build night - Sat 28 to Sun 29 Nov 2026 (EAT)
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %H:%M

    section Checkpoints
    Check-in 1                 :milestone, c1, 2026-11-28 22:30, 0d
    Check-in 2 working skeleton :milestone, c2, 2026-11-29 00:30, 0d
    Code freeze                :milestone, c3, 2026-11-29 04:15, 0d
    Hand-in repo and video     :milestone, c4, 2026-11-29 05:00, 0d
    Hospital staff test        :milestone, c5, 2026-11-29 06:00, 0d
    Finals                     :milestone, c6, 2026-11-29 06:15, 0d

    section Solomon DB
    Schema and models          :s1, 2026-11-28 21:00, 2026-11-28 22:00
    Views and constraints      :s2, 2026-11-28 22:00, 2026-11-28 23:30
    Stretch tables and reviews :s3, 2026-11-28 23:30, 2026-11-29 04:15

    section Abdi Data
    Fixture generator          :a1, 2026-11-28 21:00, 2026-11-28 22:30
    Labelled eval and replay   :a2, 2026-11-28 22:30, 2026-11-29 01:00
    Scoring and demo story     :a3, 2026-11-29 01:00, 2026-11-29 03:30

    section Evans Features
    Parser, danger, SLA        :e1, 2026-11-28 21:00, 2026-11-28 23:30
    Queue engine and estimates :e2, 2026-11-28 23:30, 2026-11-29 01:30
    Eval tuning and report     :e3, 2026-11-29 01:30, 2026-11-29 03:00
    Security scan and deploy   :e4, 2026-11-29 03:00, 2026-11-29 04:15

    section Pearl Frontend
    Setup, mocks, login        :p1, 2026-11-28 21:00, 2026-11-28 22:00
    Inbox and request detail   :p2, 2026-11-28 22:00, 2026-11-29 00:30
    Check-in, counter, board   :p3, 2026-11-29 00:30, 2026-11-29 02:30
    Dashboard and polish       :p4, 2026-11-29 02:30, 2026-11-29 04:15
    Video                      :p5, 2026-11-29 04:15, 2026-11-29 05:00

    section Phidel Backend
    Skeleton and contract v1   :f1, 2026-11-28 21:00, 2026-11-28 22:00
    Inbox, confirm, SMS, sim   :f2, 2026-11-28 22:00, 2026-11-29 00:30
    Queue API and WebSocket    :f3, 2026-11-29 00:30, 2026-11-29 02:30
    Tests and hardening        :f4, 2026-11-29 02:30, 2026-11-29 04:15
```

| Checkpoint | Must be true |
|---|---|
| **Check-in 1 (10:30 PM)** | 1-minute pitch ready; schema live; seed data loaded; parser returns JSON for a sample message |
| **Check-in 2 (12:30 AM)** | **Module A end to end on screen:** simulated SMS, Claude draft, slot, confirm, SMS (sandbox). **Scope gate decided** |
| **2:30 AM** | **Module B:** check-in, ticket print, counter calls, display board live |
| **3:30 AM** | Accuracy report generated; stretch modules only if the gate allows |
| **4:15 AM freeze** | No new features. Bug fixes, README, screenshots, licence, security scan only |
| **5:00 AM** | Repo pushed and 2-minute video handed in |

---

## 22. Tooling: plugins, MCP servers and skills per member

> [!NOTE]
> **Claude Code** needs a paid Claude plan or an API key. Teammates on free accounts can use a teammate's account or the paid build stations at the front. Install guide: [Claude Code docs](https://code.claude.com/docs/en/overview). Reference: [installing plugins](https://code.claude.com/docs/en/plugins/install.md), [MCP](https://code.claude.com/docs/en/mcp.md), [skills](https://code.claude.com/docs/en/skills.md).
>
> **Keep it lean.** Every plugin adds instructions to every session, which costs tokens and can make plugins conflict. Install only what's listed for your role.

### 22.1 What each tool is for

```mermaid
flowchart LR
    subgraph QUALITY["Quality code with fewer tokens"]
        Q1["ponytail<br/>less code, YAGNI checks"]
        Q2["code-review<br/>review before merge"]
        Q3["feature-dev<br/>plan, build, review"]
        Q4["commit-commands<br/>clean commits and PRs"]
        Q5["CLAUDE.md<br/>shared rules, fewer repeated prompts"]
    end
    subgraph SECURE["Security"]
        X1["security-guidance<br/>warns on risky code"]
        X2["pr-review-toolkit<br/>errors, tests, types"]
        X3["pip-audit, npm audit, gitleaks"]
    end
    subgraph DESIGN["Design"]
        D1["frontend-design<br/>distinctive UI"]
        D2["Playwright MCP<br/>Claude checks the real screens"]
        D3["webapp-testing skill"]
    end
    subgraph CONTEXT["Correct, current docs"]
        C1["Context7 MCP<br/>library docs"]
        C2["GitHub MCP<br/>issues, PRs, branches"]
    end
```

### 22.2 Everyone installs

Run the `/plugin` commands inside Claude Code. **Send each `/plugin` command as its own prompt.** Run the `claude mcp` commands in your normal terminal.

```bash
# Official Anthropic plugins (the official marketplace is registered automatically)
/plugin install commit-commands@claude-plugins-official
/plugin install code-review@claude-plugins-official
/plugin install feature-dev@claude-plugins-official

# Ponytail: makes Claude write less, simpler code (third-party, open source)
/plugin marketplace add DietrichGebert/ponytail
/plugin install ponytail@ponytail
# Start a new session afterwards. /ponytail shows or changes the mode.
# Its hooks need Node.js on your PATH.

# Anthropic's skills marketplace
/plugin marketplace add anthropics/skills
```

```bash
# MCP servers (terminal, not inside Claude Code)

# GitHub: issues, PRs, branches. Needs a GitHub personal access token.
claude mcp add --transport http github https://api.githubcopilot.com/mcp/ \
  --header "Authorization: Bearer $GITHUB_PAT"
# If the header doesn't apply on Claude Code 2.1.1 or newer, GitHub's guide uses:
# claude mcp add-json github '{"type":"http","url":"https://api.githubcopilot.com/mcp","headers":{"Authorization":"Bearer YOUR_GITHUB_PAT"}}'

# Context7: up-to-date docs for FastAPI, SQLAlchemy, React, the Anthropic SDK
claude mcp add context7 -- npx -y @upstash/context7-mcp

# Check
claude mcp list
```

> **About token-saving plugins:** Ponytail's own benchmark claims about 22% fewer tokens; an independent JetBrains test measured about 10% lower cost. Treat it as a modest gain plus simpler code, not a miracle. **Don't stack several token-saving plugins** (for example Ponytail and Caveman together); they inject competing instructions. The biggest token savings come from habits: one task per session, `/clear` between tasks, point Claude at specific files, and keep `CLAUDE.md` short.

### 22.3 Per member

| Member | Role | Install | Command | Why |
|---|---|---|---|---|
| **Solomon** | Database | Python language server | Run `/plugin`, search "pyright" or "python", install the official LSP plugin | Type errors in `models.py` caught as you type |
| | | sqlite3 CLI or DB Browser for SQLite | OS package manager or sqlitebrowser.org | Inspect `mapokezi.db` directly |
| **Abdi** | Data and eval | Document skills | `/plugin install document-skills@anthropic-agent-skills` | Create and read Excel files for camp lists and data checks |
| | | Python language server | as above | Fixture and eval scripts |
| **Evans** | Features and deploy | Security guidance | `/plugin install security-guidance@claude-plugins-official` | Warns about secrets, injection and unsafe patterns while you code |
| | | PR review toolkit | `/plugin install pr-review-toolkit@claude-plugins-official` | Deeper review before he merges to `main` |
| | | Docker Desktop | docker.com | Build and test `deploy/` |
| | | pip-audit, gitleaks | `pip install pip-audit`; gitleaks from its GitHub releases | Dependency and secret scanning |
| **Pearl** | Frontend | Frontend design | `/plugin install frontend-design@claude-plugins-official` | Polished, distinctive UI instead of the generic AI look |
| | | Playwright MCP | `claude mcp add playwright -- npx -y @playwright/mcp@latest` | Claude opens your screens in a real browser to check them |
| | | Example skills | `/plugin install example-skills@anthropic-agent-skills` | Includes **webapp-testing** for testing local web apps with Playwright |
| | | TypeScript language server | Run `/plugin`, search "typescript", install the official LSP plugin | Type errors in React components caught as you type |
| **Phidel** | Backend | Security guidance | `/plugin install security-guidance@claude-plugins-official` | Auth, roles, webhook and token safety |
| | | PR review toolkit | `/plugin install pr-review-toolkit@claude-plugins-official` | Checks tests, error handling and types |
| | | Python language server | as above | FastAPI and Pydantic types |

### 22.4 Shared `CLAUDE.md` (commit this first)

```markdown
# Mapokezi - instructions for Claude Code

Front-desk booking inbox and check-in queue for a Nairobi hospital (hackathon, Track 2).
Read README sections 6, 12, 13 and 20 before changing code. Keep changes small.

## Non-negotiable rules
- Fictional data only. Never add real names, phone numbers or patient data.
- Staff decide: never write code that books, calls a ticket, escalates, transfers or sends
  SMS without a staff action.
- Never store or show test result values.
- Every create, update, confirm, call, escalate and transfer writes an audit entry.
- Claude receives message text only, never database records.
- Claude unreachable means manual entry. The core must work without internet.
- Display board shows ticket codes only, never names.

## Conventions
- Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic v2, type hints everywhere.
- Phone numbers in E.164 (+2547XXXXXXXX).
- API base path /api/v1. Match README section 13 exactly.
- Frontend: React + TypeScript + Tailwind; components in src/components, pages in src/pages.
- Thresholds live in config/*.yaml, never hard-coded.
- Prefer the standard library and existing code over new dependencies.
- Branch per task (db/, data/, feat/, deploy/, api/, ui/). PR to main. Evans merges.
```

---

## 23. Getting started

### 23.1 Prerequisites

- Python 3.11+, Node.js 20+, Git
- Anthropic API key (runtime parser)
- Africa's Talking **sandbox** API key (username is always `sandbox`)
- Optional: Docker Desktop, a receipt printer

### 23.2 Environment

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

DEMO_MODE=true
DATABASE_URL=sqlite:///./mapokezi.db
SECRET_KEY=change-me
TIMEZONE=Africa/Nairobi
ALLOWED_ORIGINS=http://localhost:5173
```

### 23.3 Run locally (all commands from the repo root)

```bash
# 1. Backend
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
python -m backend.app.init_db
python database/seed/generate_fixtures.py --seed 42
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
# API docs: http://localhost:8000/docs

# 2. Frontend (second terminal, from the repo root)
npm --prefix frontend install
npm --prefix frontend run dev
# App: http://localhost:5173   Display board: http://localhost:5173/display

# 3. Development-only evaluation check (labels remain pending)
python eval/run_eval.py --set messages --parser both --allow-unreviewed --out /tmp/mapokezi-eval-draft.md

# 4. Tests (from the repo root)
pytest backend/tests -q
```

**`backend/requirements.txt`**

```text
fastapi
uvicorn[standard]
sqlalchemy>=2.0
pydantic>=2
pydantic-settings
python-multipart
passlib[bcrypt]
anthropic
africastalking
rapidfuzz
pyyaml
openpyxl
pynacl
pytest
httpx
```

**Demo logins (fictional):** reception `1111`, counter `2222`, nurse `3333`, lab `4444`, admin `5555`.

---

### 23.5 Seeded demo data

Run these commands from the repository root with DEMO_MODE=true:

~~~bash
python -m backend.app.init_db
python database/seed/generate_fixtures.py --seed 42
python database/seed/generate_fixtures.py --seed 42 --reset
~~~

The generator creates 300 fictional patients, five staff, four clinics, four
configured queue lanes, six counters, 360 slots across ten weekdays, three booking
requests, and six earlier DIAB tickets. Seed 42 places Wanjiru's drafted request in
the inbox and leaves the 1 December 2026 DIAB 09:00 slot free. Look up her request
by its raw message. Look up the slot by joining slot to clinic on code DIAB and
start_at 2026-12-01 09:00.

Demo PINs are stored only as bcrypt hashes:

| Role | PIN |
|---|---:|
| reception | 1111 |
| counter | 2222 |
| nurse | 3333 |
| lab | 4444 |
| admin | 5555 |

Tickets D001–D006 use the fixed demo check-in date 29 November 2026. D007 is not
seeded; the next DIAB ticket from a working check-in flow should be D007. The current
queue API endpoint is still a Phidel TODO, so verify the flow after that handoff.
The reset option refuses non-demo settings, unmarked databases, or a generated
database whose contents changed after seeding. For an altered local demo, point
DATABASE_URL at a fresh demo database instead of erasing it.

Patient names are invented combinations associated with varied Kenyan communities;
they are not a fairness experiment. Synthetic phone numbers may belong to real
subscribers. Keep SMS disabled or use only the SMS sandbox during demonstrations.
Stretch fixtures are disabled: stretch models have not merged and the scope gate is
unresolved.

---

## 24. Deployment

**Owner: Evans.** Goal: *"Build like it goes live on Monday."*

```bash
# One command with Docker
docker compose -f deploy/docker-compose.yml up --build
# Open http://<this-pc-ip>:8000 from any PC on the hospital network
# Waiting-room TV: http://<this-pc-ip>:8000/display

# Without Docker
./deploy/run_offline.sh
# Builds the frontend once and serves it from FastAPI on 0.0.0.0:8000
```

**For a live inbound-SMS test only:** Africa's Talking must reach a public URL. Use a temporary tunnel to the laptop and set it as the SMS callback URL in the sandbox dashboard. **The judged demo uses the Simulate SMS button instead.**

**Going-live checklist for the hospital**

- [ ] Empty database; no fictional data
- [ ] Hospital sets `config/queue.yaml` and `config/sla.yaml`; lab sets `turnaround.yaml`; clinicians set `risk.yaml`
- [ ] New PINs, new `SECRET_KEY`, `DEMO_MODE=false`
- [ ] Data Protection Officer decides on Claude use (`CLAUDE_ENABLED`) and the transfer consent process
- [ ] Africa's Talking live account and sender ID
- [ ] Nightly `scripts/backup.sh`

---

## 25. Git workflow

```mermaid
flowchart LR
    MAIN(["main<br/>always runs"])
    DB["db/schema<br/>Solomon"] -->|PR| MAIN
    DATA["data/fixtures<br/>Abdi"] -->|PR| MAIN
    FEAT["feat/parser, feat/queue-engine<br/>Evans"] -->|PR| MAIN
    API["api/inbox, api/queue<br/>Phidel"] -->|PR| MAIN
    UI["ui/inbox, ui/display-board<br/>Pearl"] -->|PR| MAIN
    MAIN -->|"Evans merges after /code-review"| TAG(["v1.0 at code freeze"])
```

- Branch prefixes: `db/` Solomon, `data/` Abdi, `feat/` and `deploy/` Evans, `api/` Phidel, `ui/` Pearl.
- Small PRs, merged often. Run `/code-review` before asking Evans to merge.
- Commit style: `feat(queue): add anti-starvation rule`, `fix(api): block double booking`.
- **Never commit `.env` or any real data.**

**Rename the repository before hand-in** (it must be called `mapokezi`, not a placeholder name):

```bash
gh repo rename mapokezi          # run inside the repo; or GitHub > Settings > Repository name
git remote -v                    # check the remote now points to .../mapokezi.git
# if not: git remote set-url origin https://github.com/<owner>/mapokezi.git
```

---

## 26. Demo script (2-minute video)

**One patient, from message to consulting room.** Pearl records, Evans drives the screen, Phidel narrates.

```mermaid
flowchart LR
    S1["0:00 Problem<br/>requests slip, crowded desk"] --> S2["0:15 Wanjiru's Kiswahili SMS<br/>Simulate SMS button"]
    S2 --> S3["0:30 Claude draft<br/>highlights, slot, confirm, SMS"]
    S3 --> S4["0:55 Danger message<br/>pinned for staff to call"]
    S4 --> S5["1:05 Wanjiru checks in<br/>ticket D007 printed"]
    S5 --> S6["1:20 Display board<br/>Now serving D007, Room 3"]
    S6 --> S7["1:35 Proof<br/>accuracy report after human review,<br/>unresolved at cutoff, queue wait"]
    S7 --> S8["1:50 Close<br/>staff decide, works offline,<br/>free for Guru Nanak"]
```

| Time | Scene | On screen |
|---|---|---|
| 0:00-0:15 | **Problem** | "Booking requests slip between phones, SMS and paper, and arriving patients crowd the counter." |
| 0:15-0:55 | **Booking inbox** | Wanjiru's Kiswahili SMS (simulated), Claude draft with highlights, slot, Confirm, SMS sent |
| 0:55-1:05 | **Safety net** | A "maumivu ya kifua" message pinned red for staff to call; a "no bleeding" message shown amber |
| 1:05-1:35 | **Queue** | Check-in, ticket D007 printed, counter presses Call next, board shows "Now serving D007, Room 3" with chime |
| 1:35-1:50 | **Proof** | Generated extraction and safety report after human review, plus paired synthetic replay outcomes; state all denominators and limitations |
| 1:50-2:00 | **Close** | "Staff decide everything. The core works without internet. Free and open source for Guru Nanak." |

---

## 27. Judge Q&A prep

| Likely question | Our answer |
|---|---|
| *What if Claude gets a field wrong?* | Low-confidence fields are highlighted and nothing is booked until staff confirm. Our report shows the error rate for each field on our synthetic set. |
| *Does it work without internet?* | The inbox, manual entry, booking, check-in, tickets and display board all run on the hospital network. Claude parsing and SMS need internet; without them, staff use the manual form. |
| *Is patient data sent to an AI?* | Only the text of the patient's own message. Never database records. Claude can be switched off with one setting. |
| *Could it give dangerous advice?* | No. It never replies with medical content. Possible danger words raise the message for staff to call the patient. |
| *Isn't keyword matching naive?* | It's a safety net, not a classifier. We normalise spelling, handle negation as "check" rather than ignoring it, and combine it with Claude's urgency signal. We report it on our synthetic set and don't claim real-world accuracy. |
| *How is the queue fair?* | Staff-set urgent and priority first, booked patients at their time, and every third call goes to the longest-waiting walk-in, so nobody waits forever. |
| *How do you know it's accurate?* | Our development labels are pending human review. Once reviewed, reports compare extraction and combined safety routing on the synthetic set; Pearl authors the independently held-out set for a final run. We make no accuracy claim before those runs. |
| *Who maintains it?* | Rules are plain YAML files the hospital can edit. SQLite, one PC, MIT licence. |
| *Why not the HMS appointment module?* | Those need clean bookings. Mapokezi handles the messy part before that, free-text requests in Kiswahili, and the arrival queue after it. It can feed any HMS later. |

---

## 28. Known limitations and honest claims

| Claim we avoid | What we say instead |
|---|---|
| "Works fully offline" | "The core works on the hospital network. Claude, SMS and live transfers need internet." |
| "100% danger recall" | "On our synthetic set of N messages, the safety net caught X of Y planted cases." |
| Any accuracy number not in `reports/accuracy.md` | Only figures generated on the night |
| "Replaces the HMS" | "Sits in front of the HMS at the front desk" |
| "Secure transfer of medical records" | "Consented, signed, encrypted transfer of the front-desk record; clinical records move through the HMS and national exchange" |

**Other limits:** test data is synthetic and team-written; thresholds are placeholders until the hospital sets them; browser speech voices depend on the PC; inbound SMS needs a public callback URL.

---

## 29. Risks and cut list

| Risk | Mitigation |
|---|---|
| Organisers say one problem per team | Stop at the core; spend extra time on accuracy and UX |
| Claude rate limit or credits run out | Switch to a teammate's key; manual fallback still demos |
| Venue Wi-Fi drops | Simulate SMS button; `CLAUDE_ENABLED=false` backup demo on one laptop |
| Frontend falls behind | Pearl builds on mocks from the start; cut polish, keep flows |
| WebSocket trouble | Fall back to polling every 3 seconds |
| Merge conflicts near freeze | Small PRs; Evans merges; nothing new after 4:15 AM |

**If you fall behind, cut in this order:**

```mermaid
flowchart LR
    C1["1. Transfer module"] --> C2["2. Camp tracker"]
    C2 --> C3["3. Result status"]
    C3 --> C4["4. Spoken announcements"]
    C4 --> C5["5. Near-turn SMS"]
    C5 --> C6["6. Kiswahili UI toggle"]
    NEVER["NEVER CUT<br/>staff confirm step, audit log,<br/>danger safety net, Simulate SMS,<br/>accuracy report, ticket numbers only on the board"]
```

---

## 30. Definition of done

- [ ] Core: Booking inbox and Check-in queue work end to end on fictional data
- [ ] Every data-changing action writes an audit entry
- [ ] Double booking of a slot is impossible (tested)
- [ ] Display board shows ticket codes only (tested)
- [ ] Core works with `CLAUDE_ENABLED=false` and `SMS_ENABLED=false`
- [ ] A generated report exists only after human review and an authorized holdout run; no manually entered performance claims
- [ ] Security checklist done: pip-audit, npm audit, gitleaks clean
- [ ] Runs with one command on a second laptop over the LAN
- [ ] **Repository renamed to `mapokezi`**
- [ ] README current, screenshots in `docs/screenshots/`, MIT `LICENSE` present
- [ ] Repo pushed and 2-minute video handed in **by 5:00 AM**

---

## 31. Sources

- Hackathon brief: *Claude Impact Lab: Health, Nairobi* slides, Claude Community Kenya, 28 Nov 2026 (problems, rules, rubric, timeline)
- SHA platform failure on 1 March 2026, announced by SHA CEO Dr Mercy Mwangangi: [Capital FM via allAfrica, 2 March 2026](https://allafrica.com/stories/202603020651.html)
- Kenya's Health Information Exchange: [The Standard: Biometrics to replace OTP use in sweeping SHA reforms](https://standardmedia.co.ke/business/amp/health-science/article/2001526028/duale-biometrics-to-replace-otp-use-in-sweeping-sha-reforms)
- Africa's Talking Python SDK: [PyPI: africastalking](https://pypi.org/project/africastalking/)
- Claude Code: [plugins](https://code.claude.com/docs/en/plugins/install.md), [Anthropic marketplaces](https://code.claude.com/docs/en/plugins/anthropic-marketplaces.md), [MCP](https://code.claude.com/docs/en/mcp.md), [skills](https://code.claude.com/docs/en/skills.md)
- GitHub MCP server: [install guide for Claude](https://github.com/github/github-mcp-server/blob/main/docs/installation-guides/install-claude.md)
- Anthropic skills: [github.com/anthropics/skills](https://github.com/anthropics/skills)
- Ponytail: [github.com/DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail); independent test: [JetBrains AI blog, July 2026](https://blog.jetbrains.com/ai/2026/07/ponytail-skill-claude-tested/)
- HL7 FHIR R4: [hl7.org/fhir/R4](https://hl7.org/fhir/R4/)

> Check every source yourself before quoting it on a slide.

---

## 32. Licence

**MIT.** Open source and donated to **Guru Nanak Ramgarhia Sikh Hospital**, as required by the hackathon rules.

<div align="center">

**Team Mapokezi**: Solomon, Abdi, Evans, Pearl, Phidel

Built with Claude in one night at Hackhouse Africa, Nairobi.

</div>
