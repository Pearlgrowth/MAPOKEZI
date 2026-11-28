# Frontend UI build order (Pearl)

What we build first, second, third on the UI, from the smallest building blocks up to full screens.
Each phase reuses what the phase before it made, so later screens go faster.

```mermaid
flowchart LR
    P1["1. Look & feel<br/>colours, type, spacing"] --> P2["2. Building blocks<br/>buttons, pills, inputs, cards"]
    P2 --> P3["3. App frame<br/>header, nav, login"]
    P3 --> P4["4. Inbox"]
    P4 --> P5["5. Request detail"]
    P5 --> P6["6. Check-in + ticket"]
    P6 --> P7["7. Counter"]
    P7 --> P8["8. Display board"]
    P8 --> P9["9. Dashboard + Audit"]
    P9 --> P10["10. Polish pass"]
```

**Why this order:** the booking screens (4–5) are judged first at check-in 2 (00:30) and are the start of the demo. The queue screens (6–8) follow the patient's journey. Dashboard and audit are proof screens, so they come last.

## UI rules for every screen

- **Look like a hospital tool, not an AI app:** warm paper background, dark ink text, one petrol accent. No gradients, glass, glowing shadows, emoji or big rounded "hero" cards.
- **Colour means "act on this".** Green / amber / red only for SLA timers and urgency, never decoration.
- **Big and plain:** body text 17 px or more, buttons at least 44 px tall, one main action per screen.
- **Keyboard first:** every action reachable with Tab, Enter and shortcuts, with a visible focus ring.
- **Offline:** system fonts and inline SVG icons only. Nothing loaded from the internet.
- **Two languages:** every label goes through `t("key")` so the EN/SW toggle works.
- **Codes only on the TV board.** Never a name.

---

## Phase 1: Look and feel ✅

The foundation every screen uses. Lives in `src/index.css`.

- [x] Colour tokens: `paper`, `surface`, `line`, `ink`, `ink-muted`, `petrol`, status colours, board colours (all WCAG AA)
- [x] System fonts, mono font for ticket codes and phone numbers, focus ring
- [x] Type scale: page title 28 px, section 20 px, body 17 px, small 14 px. Board code 140 px+.
- [x] Spacing: stick to Tailwind steps 2 / 3 / 4 / 6 / 8. Corner radius 6 px everywhere (`rounded-md`).
- [ ] Optional: Superdesign or Figma sketch of Inbox + Request detail with these tokens to agree the look

## Phase 2: Building blocks (`src/components/`) ✅

Small pieces, built once, used on every screen. Build these before any page.

| Component | What it looks like | Used on |
|---|---|---|
| `Button` | primary (petrol, white text), secondary (outline), danger (red outline), with an optional shortcut hint `[N]` | all |
| `PriorityPill` | `URGENT` solid red, `CHECK` amber tint, nothing for normal | Inbox, Detail, Counter |
| `TimerBadge` | `47 min` on green / amber / red tint, ticks live | Inbox, Detail |
| `StatusTag` | small grey label: drafted, confirmed, needs manual… | Inbox, Audit |
| `Field` | label + input + `[OK]` / `[CHECK] reason` marker, amber background when it needs checking | Detail, Check-in |
| `Card` | white surface, 1 px `line` border, no shadow | all |
| `EmptyState` | one line of text + one action | all lists |
| `Toast` | bottom-left message after an action ("Booked, SMS sent") | Detail, Check-in, Counter |
| `ConfirmDialog` | "You are about to book…" summary with Confirm / Cancel | Detail, Counter (no-show) |
| `LangToggle` | `EN | SW` segmented switch | header |

**Done when:** a scratch page shows every component in every state, in both languages. ✅ `/dev/components` (dev builds only)

## Phase 3: App frame and login ✅

```text
+--------------------------------------------------------------------+
| Mapokezi · Guru Nanak Ramgarhia     Inbox  Check-in      EN|SW  Amina (reception) [Log out] |
+--------------------------------------------------------------------+
|                                                                    |
|                         page content                               |
```

- [x] **Header:** name, nav for this role only, language toggle, who is logged in, log out
- [x] **Login:** large PIN pad in the centre, 4 dots, works with the number keys, error shake on a wrong PIN
- [x] Role → home screen: reception → Inbox, counter → Counter, admin → Dashboard
- [x] `/display` has no header at all

- [x] Route guard: not logged in → login (then back to the page you wanted); wrong role → your home
- [x] Logout and any 401 clear the token **and all cached patient data**; refresh = logged out (token in memory only)
- [x] 5 wrong PINs lock the pad for 30 s (speed bump only; the backend must rate-limit too)

Roles: reception → Inbox, Check-in · counter → Counter · nurse → Check-in, Counter · admin → everything · lab → no core screens yet.

**Done when:** PIN 1111 shows the reception header and Inbox. PIN 2222 shows the Counter. ✅ `tests/login.spec.ts`

## Testing

`npm run test:ui` runs the Playwright tests in `frontend/tests/` against Vite with mocks on (no backend needed). Add a spec for every phase.

## Phase 4: Inbox (check-in 2) ✅

The first screen staff see. Copy the feel of a calm email list, not a dashboard.

```text
Booking inbox                       12 waiting · 3 over 2 h   [Simulate SMS]
[All] [Urgent] [Check] [Needs manual] [SMS] [Web] [Phone]
+--------------------------------------------------------------------+
|▌URGENT  8 min   SMS  SW  "Mama ana maumivu ya kifua..."     new     |  red left edge
|▌CHECK  22 min   SMS  EN  "No bleeding but I need ANC..."   drafted  |  amber left edge
|        47 min   SMS  SW  "Habari, nataka kuona daktari..." drafted  |
|       131 min   Web  EN  "Book eye clinic for my dad..."   manual   |  timer red
+--------------------------------------------------------------------+
```

- [x] Pinned order: urgent → check → oldest first
- [x] Row: priority pill, timer, channel, language, first line of message, status
- [x] Filter chips, waiting counter
- [x] **Simulate SMS** panel (demo mode): text box + 3 sample buttons (Kiswahili booking, danger, negated danger)

- [x] Open requests by default; confirmed/declined under "Closed". Refetch every 15 s so backend SLA colours stay current
- [x] Simulate SMS only shows when `/health` says `demo_mode`; the frontend never decides urgency (backend safety net does)
- ✅ `tests/inbox.spec.ts`

## Phase 5: Request detail + slot picker (check-in 2) ✅

The README §7.3 screen. Two columns on a laptop: message and fields on the left, slots on the right.

```text
< Back   Request #1    [47 min]  SMS · Kiswahili
+-------------------------------+  +--------------------------+
| "Habari, nataka kuona daktari |  | Free slots · Diabetes    |
|  wa sukari Jumanne asubuhi,   |  | Tue 1 Dec                |
|  ni Wanjiru 0712 345 678"     |  | (08:30) (09:00) (10:30)  |
+-------------------------------+  | Wed 2 Dec                |
| Name      Wanjiru     [CHECK] |  | (08:30) (11:00)          |
| Phone     +254712...  [OK]    |  +--------------------------+
| Service   Diabetes    [OK]    |  [ Confirm and send SMS ]
| Preferred Tue, morning [OK]   |  [ Decline ]
| Returning unknown     [CHECK] |
+-------------------------------+
```

- [x] Fields highlighted when unsure or missing; all editable
- [x] No draft (offline) → same layout, empty fields = manual form
- [x] Urgent → red banner across the top: "Call the patient now" + large phone number
- [x] Slots closest to the patient's preference first; arrow keys to move; selected slot filled petrol
- [x] Confirm opens `ConfirmDialog`; nothing books without that click

- [x] Edits saved before booking; 409 (slot taken) refreshes slots; Decline needs a reason
- ✅ `tests/request-detail.spec.ts`

## Phase 6: Check-in + printed ticket ✅

```text
Check-in              [ Booked patient ] [ Walk-in ]
Phone: [ 0712 345 678      ] [Find]
+-------------------------------------------+      +-----------------+
| Wanjiru K. · Diabetes clinic · Tue 09:00  |      |  GURU NANAK     |
| Priority: (•) normal ( ) priority ( ) urgent|    |     D007        |
|                         [ Check in ]      |      | Diabetes clinic |
+-------------------------------------------+      | ~18 min · 08:52 |
                                                   +-----------------+
                                                    80 mm print preview
```

- [x] Booked tab (search by phone) and Walk-in tab (name, phone, lane)
- [x] Staff choose priority
- [x] Issued ticket shown large, with a **Print** button (58/80 mm print CSS)

- [x] Ticket in the patient's language, code only (no name); printing outputs just the ticket (1 page, no blank feed)
- [x] Booking checked in once only; lane from clinic, staff can change; paper width remembered per PC
- ✅ `tests/checkin.spec.ts`

## Phase 7: Counter screen ✅

```text
Room 3 · Diabetes clinic                       [change room]
+---------------------------+   Next in line
|        D007               |   D008  booked   ~4 min
|   booked · called 1 min   |   D009  walk-in  ~9 min
|   recalls: 1 of 3         |   D010  booked   ~13 min
+---------------------------+
[Call next N] [Recall R] [Skip S] [Start ⏎] [Done D]
```

- [x] One big current-ticket card, five big buttons, only valid ones enabled
- [x] Warning before the 3rd recall (it becomes a no-show)
- [x] Next-in-line list on the side

- [x] Room remembered per PC; the expected next step is the one petrol button; shortcuts N/R/S/Enter/D work after clicks too
- [x] After 3 recalls, a 4th asks before marking no-show; 409 (someone else changed it) refreshes the screen
- ✅ `tests/counter.spec.ts`

## Phase 8: Display board (waiting-room TV) ✅

Dark board, yellow codes, readable from the back of the room. Think train-station board.

```text
+--------------------------------------------------------------------+
| GURU NANAK RAMGARHIA SIKH HOSPITAL                          09:14  |
|                                                                    |
|   NOW SERVING / SASA NI ZAMU YA                                    |
|   D007   → Room 3              A014   → Room 1                     |
|                                                                    |
|   NEXT / WANAOFUATA    D008   A015   H003   D009   M002            |
+--------------------------------------------------------------------+
```

- [x] Newly called code flashes for 5 s, chime, then speaks in English and Kiswahili
- [x] "Start board" click once to allow sound
- [x] Small live/polling dot in a corner
- [x] **Codes and room names only**

- [x] WebSocket = "something changed" signal only; the board refetches public `/display`. Backoff 1→30 s, polling every 3 s after 3 failures. Counter uses the same live hook
- [x] Only text shaped like a ticket code is rendered; a recall (new `called_at`) is announced again
- ✅ `tests/display-live.spec.ts` (real-API mode with a faked backend and socket)

## Phase 9: Dashboard + Audit log ✅

```text
Today                                                   [Refresh]
+-----------+ +-----------+ +-----------+ +-----------+ +-----------+
| 12        | | 18 min    | | 0         | | 14 min    | | 23        |
| waiting   | | to confirm| | dropped   | | median    | | served/h  |
+-----------+ +-----------+ +-----------+ +-----------+ +-----------+

Audit log            [entity ▾] [from date]
Time   Staff   Action    Entity        Details
09:02  Amina   confirm   request #1    slot 42
```

- [x] Use the `dataviz` skill before building tiles or charts
- [x] Plain number tiles, "—" when there is no data, never made-up numbers
- [x] Audit table is read only

- [x] Mock audit trail records every mock action with who did it; filters by type and date; details shown as text
- [x] Logout clears toasts and never sends the next user to the previous user's screen
- [x] Inclusive ticket: "watch the screen or listen", how the number sounds, "ask at reception"; staff prompt to read it aloud
- ✅ `tests/dashboard-audit.spec.ts` (mock + real-API mode)

## Phase 10: Polish pass ✅

- [x] Kiswahili labels fit everywhere; nothing overflows
- [x] Tab through every screen; check 125% zoom and a 1366×768 laptop
- [x] Loading, empty and error states on every list
- [ ] Check every screen with Claude and SMS switched off
- [x] Screenshots of each screen into `docs/screenshots/`

- [x] axe WCAG 2.1 A/AA scan clean on every screen; Tab reaches every control (`tests/polish.spec.ts`)
- [x] Claude + SMS off tested: manual form, "SMS is off" wording, edit saved before confirm (`tests/offline.spec.ts`)
- [x] One query retry so errors show in ~1 s; error states added to check-in search and counter
- [x] Mock backend moved to `src/api/mockServer.ts`, loaded only in mock mode: the hospital build has no demo PINs or mock patients
- [ ] `npm audit`: vite 5 dev-server findings (1 high) need vite 8: Evans to decide; dev server should not be exposed on the LAN
- [ ] A fluent Kiswahili speaker checks every `sw` label in `src/i18n.tsx` and on the ticket
- [ ] Remaining Pearl tasks: hold-out eval set (without reading the parser prompt), 2-minute video

---

**Short on time?** Cut in this order: Kiswahili toggle → spoken announcement (keep the chime) → filter chips → live timer tick → dashboard chart.
**Never cut:** the Confirm step, Simulate SMS, urgent pinning, codes-only board, ticket print, the audit table.

**Not UI, but also Pearl's:** the 30-message hold-out eval set (write it without reading the parser prompt), the Playwright smoke test and the 2-minute video.
