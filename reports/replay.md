# Deterministic day replay

> Deterministic synthetic workload simulation used to test software ownership and queue logic. Not an observed outcome at Guru Nanak Hospital.

The baseline and Mapokezi outcomes use the same synthetic requests, arrivals, service durations, staffing counts, and observation cutoff. The baseline is FCFS; it does not represent measured paper workflow or a hospital loss rate.

## Request handling

| Measure | FCFS baseline | Mapokezi policy |
|---|---:|---:|
| Time to confirmation, minutes — median | 126.5 (N=134) | 20.0 (N=131) |
| Time to confirmation, minutes — p95 | 228.0 (N=134) | 324.0 (N=131) |
| Urgent time to human review, minutes — median | 79.5 (reviewed=20, eligible=30, not reviewed=10) | 2.0 (reviewed=30, eligible=30, not reviewed=0) |
| Urgent time to human review, minutes — p95 | 216.0 (reviewed=20, eligible=30, not reviewed=10) | 6.0 (reviewed=30, eligible=30, not reviewed=0) |
| Check time to human review, minutes — median | 128.0 (reviewed=29, eligible=40, not reviewed=11) | 7.5 (reviewed=40, eligible=40, not reviewed=0) |
| Check time to human review, minutes — p95 | 229.0 (reviewed=29, eligible=40, not reviewed=11) | 15.0 (reviewed=40, eligible=40, not reviewed=0) |
| Unresolved at observation cutoff | 66 / 200 | 69 / 200 |
| Amber SLA breaches (>60 min and <120 min) | 49 / 200 | 22 / 200 |
| Red SLA breaches (≥120 min) | 112 / 200 | 93 / 200 |

## Check-in queue

| Measure | FCFS baseline | Mapokezi policy |
|---|---:|---:|
| All-patient wait — median | 14.0 (N=150) | 6.0 (N=150) |
| All-patient wait — p95 | 117.0 (N=150) | 164.0 (N=150) |
| All-patient wait — longest | 142.0 (N=150) | 195.0 (N=150) |
| Walk-in wait — median | 32.0 (N=45) | 32.0 (N=45) |
| Walk-in wait — p95 | 122.0 (N=45) | 189.0 (N=45) |
| Walk-in wait — longest | 142.0 (N=45) | 195.0 (N=45) |
| Urgent time to call — median | 13.5 (N=6) | 1.0 (N=6) |
| Urgent time to call — p95 | 50.0 (N=6) | 11.0 (N=6) |
| Urgent time to call — longest | 50.0 (N=6) | 11.0 (N=6) |
| Booked called within 15 min of slot | 35 / 105 | 52 / 105 |
| No-show count | 11 | 11 |

### By lane and patient kind

- ANC booked: FCFS median/P95/longest 4.0/50.0/50.0 (N=17); Mapokezi 4.0/87.0/87.0 (N=17).
- ANC walk_in: FCFS median/P95/longest 33.0/53.0/53.0 (N=6); Mapokezi 20.5/53.0/53.0 (N=6).
- DIAB booked: FCFS median/P95/longest 0.0/15.0/16.0 (N=32); Mapokezi 0.0/12.0/13.0 (N=32).
- DIAB walk_in: FCFS median/P95/longest 0.0/4.0/4.0 (N=4); Mapokezi 0.5/9.0/9.0 (N=4).
- GOPD booked: FCFS median/P95/longest 20.0/75.0/77.0 (N=30); Mapokezi 6.0/58.0/60.0 (N=30).
- GOPD walk_in: FCFS median/P95/longest 22.0/70.0/78.0 (N=25); Mapokezi 16.0/146.0/163.0 (N=25).
- HTN booked: FCFS median/P95/longest 40.0/127.0/141.0 (N=26); Mapokezi 14.5/184.0/194.0 (N=26).
- HTN walk_in: FCFS median/P95/longest 113.0/142.0/142.0 (N=10); Mapokezi 169.5/195.0/195.0 (N=10).

## Assumptions and limitations

- Seed: `42026`; local timezone: `Africa/Nairobi`.
- Staffing: 2 booking reviewers; queue counters `{'GOPD': 2, 'DIAB': 2, 'HTN': 1, 'ANC': 1}`.
- Request service times are synthetic staff-work durations. Every resolved request assumes staff complete review and confirmation; no auto-booking, calls, escalation, or SMS is simulated.
- Late-booked patients use the documented arrival-order fallback after urgency, staff priority, and in-window bookings. Walk-ins receive every configured Nth anti-starvation call.
- No-show events consume the configured simulated call time and do not represent observed clinic behavior.
- This simulation tests ownership and queue logic. It does not establish time savings, a paper-request loss rate, fairness, or hospital impact.
