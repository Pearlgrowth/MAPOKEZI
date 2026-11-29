# Two-minute CORE V1 demo

## Before the demo

Use the seeded SQLite demo database and set `DEMO_MODE=true`,
`DEMO_DATE=2026-12-01`, `DEMO_TIME=08:20`, `CLAUDE_ENABLED=false`,
`SMS_ENABLED=false`, and `VITE_USE_MOCKS=false`. Start the API and built frontend.
The PINs are fictional demo credentials: reception `1111`, counter `2222`, and
admin `5555`. No external SMS or Claude service is needed.

## Click-by-click narration

**0:00–0:15 — Requests arrive**

1. Sign in as reception with `1111`.
2. Open **Inbox** and point out the urgent and check requests pinned above routine
   requests. The seeded urgent request is red; the negated bleeding request is
   amber for staff review.

**0:15–0:40 — Wanjiru SMS and staff confirmation**

1. Use **Simulate SMS** with the prefilled fictional Wanjiru number and message.
2. Open the new request. Show the original message and the offline draft; because
   Claude is disabled it stays `needs_manual` and remains in the inbox.
3. Confirm the patient name, phone, DIAB service, 1 December 2026 date, and morning
   window. Select the free Tuesday 09:00 slot, then click **Save staff edits** and
   **Confirm selected slot**. No request is booked before that click.

**0:40–0:55 — Safety routing**

1. Return to the inbox. Show the seeded urgent message in red and “No bleeding” in
   amber. Explain that negated or uncertain terms remain for staff review.

**0:55–1:20 — Check-in and queue call**

1. Open **Check-in**, search Wanjiru’s phone, select the confirmed DIAB appointment,
   and click **Issue ticket**. The printed ticket is **D007**; D001–D006 are seeded
   on the same demo date.
2. Open **Counter**, select Room D1, and click **Call next**. D007 becomes current.
3. Open `/display`. The public board shows ticket codes and room labels only.

**1:20–1:40 — Audit and generated evidence**

1. Sign in as admin with `5555`; open **Audit log** and point out the create, edit,
   confirm, check-in, and call events.
2. Open `reports/replay.md`. Describe it as deterministic synthetic replay evidence,
   not hospital outcomes or official accuracy.

**1:40–2:00 — Close**

Say: “Staff decide. Nothing is auto-booked. With Claude and SMS disabled, the request
stays visible for manual review, the queue still works, and the core journey runs
offline.”

The 150 development labels remain pending. Do not present an accuracy report as
official; human review, Pearl’s independent holdout, and clinician terminology review
are still external work.
