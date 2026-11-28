# Eval sets (fictional, team-written)

| File | Owner | Contents |
|---|---|---|
| `messages_labelled.jsonl` | Abdi | 150 labelled messages (EN/SW/Sheng, typos, planted danger + negated danger). A person checks every label. |
| `messages_holdout.jsonl` | **Pearl only** | 30 messages written WITHOUT seeing the parser prompt. Run once at the end. |
| `day_replay.json` | Abdi | 1 simulated day: 200 requests, 150 arrivals. |

One JSON object per line, e.g.:

```json
{"id": "m001", "text": "Habari, nataka kuona daktari wa sukari Jumanne asubuhi, ni Wanjiru 0712 345 678", "today": "2026-11-28", "expected": {"patient_name": "Wanjiru", "phone": "+254712345678", "service": "DIAB", "preferred_date": "2026-12-01", "preferred_time_window": "morning", "danger": "normal"}}
```
