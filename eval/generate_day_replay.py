"""Generate a deterministic synthetic one-day workload and queue replay."""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

OUT = Path(__file__).with_name("day_replay.json")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DAY = date(2026, 12, 1)
LANES = ("GOPD", "DIAB", "HTN", "ANC")


def _stamp(minute_of_day: int) -> str:
    return (datetime.combine(DAY, time(8, 0)) + timedelta(minutes=minute_of_day)).isoformat(timespec="minutes")


def _build_requests(rng: random.Random, seed: int) -> list[dict[str, Any]]:
    safety = ["urgent"] * 30 + ["check"] * 40 + ["normal"] * 130
    rng.shuffle(safety)
    languages = ["en"] * 60 + ["sw"] * 60 + ["sheng"] * 40 + ["mixed"] * 40
    rng.shuffle(languages)
    channels = ["sms", "web", "phone"]
    events = []
    for index in range(200):
        received = rng.randint(0, 8 * 60)
        events.append({
            "id": f"r{index + 1:03d}",
            "received_at": _stamp(received),
            "work_minutes": rng.choice((5, 6, 7, 8, 9, 10, 12)),
            "safety": safety[index],
            "language": languages[index],
            "channel": channels[rng.randrange(len(channels))],
            "request_kind": rng.choice(("new", "returning", "unknown")),
            "fictional_message_ref": f"synthetic-{seed:05d}-{index + 1:03d}",
        })
    return sorted(events, key=lambda event: (event["received_at"], event["id"]))


def _build_arrivals(rng: random.Random) -> list[dict[str, Any]]:
    plan: list[tuple[str, int, str]] = []
    plan.extend(("walk_in", 0, "long_wait_walk_in") for _ in range(12))
    plan.extend(("walk_in", rng.randint(0, 510), "walk_in") for _ in range(33))
    plan.extend(("booked", rng.randint(0, 480), "early_booked") for _ in range(20))
    plan.extend(("booked", rng.randint(0, 480), "on_time_booked") for _ in range(60))
    plan.extend(("booked", rng.randint(0, 480), "late_booked") for _ in range(25))
    rng.shuffle(plan)
    events = []
    for index, (kind, arrival_minute, relation) in enumerate(plan, start=1):
        lane = "GOPD" if relation == "long_wait_walk_in" else rng.choice(LANES)
        if kind == "walk_in":
            slot_at = None
        elif relation == "early_booked":
            slot_at = arrival_minute + rng.randint(25, 55)
        elif relation == "on_time_booked":
            slot_at = arrival_minute + rng.randint(-10, 10)
        else:
            slot_at = arrival_minute - rng.randint(21, 70)
        priority = "urgent" if index % 25 == 0 else "priority" if index % 10 == 0 else "normal"
        events.append({
            "id": f"a{index:03d}",
            "arrival_at": _stamp(arrival_minute),
            "lane": lane,
            "kind": kind,
            "priority": priority,
            "slot_at": _stamp(slot_at) if slot_at is not None else None,
            "arrival_relation": relation if kind == "booked" else None,
            "service_minutes": rng.randint(10, 24),
            "no_show": rng.random() < 0.08,
            "slices": [relation] if relation != "walk_in" else [],
        })
    return sorted(events, key=lambda event: (event["arrival_at"], event["id"]))


def build_replay(seed: int = 42026) -> dict[str, Any]:
    rng = random.Random(seed)
    requests = _build_requests(rng, seed)
    arrivals = _build_arrivals(rng)
    replay = {
        "schema_version": 1,
        "seed": seed,
        "date": DAY.isoformat(),
        "timezone": "Africa/Nairobi",
        "workload": {
            "seed": seed,
            "timezone": "Africa/Nairobi",
            "description": "Fixed synthetic stress workload: 200 requests and 150 arrivals distributed over one simulated day.",
            "request_window": {"start": _stamp(0), "end": _stamp(8 * 60)},
            "arrival_window": {"start": _stamp(0), "end": _stamp(8 * 60 + 30)},
            "request_safety_mix": {"normal": 130, "check": 40, "urgent": 30},
            "arrival_mix": {"booked": 105, "walk_in": 45,
                            "early_booked": 20, "on_time_booked": 60,
                            "late_booked": 25, "long_wait_walk_in": 12},
            "service_duration_minutes": "Uniform integer draw 10–24 for queue service; request work minutes drawn from 5, 6, 7, 8, 9, 10, 12.",
        },
        "staffing": {
            "booking_reviewers": 2,
            "queue_counters": {"GOPD": 2, "DIAB": 2, "HTN": 1, "ANC": 1},
        },
        "observation_cutoff": datetime.combine(DAY, time(17, 0)).isoformat(timespec="minutes"),
        "queue_rules": {"booked_grace_minutes": 15, "walk_in_every_nth_call": 3,
                        "late_booked_fallback": "Late-booked patients past the grace window remain callable by arrival order after urgency, staff priority, and in-window bookings."},
        "booking_requests": requests,
        "arrivals": arrivals,
        "limitations": [
            "All request, arrival, safety, patient-kind, staffing and service-time records are fictional simulation inputs.",
            "No paper-request loss rate is invented. Unresolved means unfinished at the stated observation cutoff.",
            "The paired outcomes use the same arrivals and service durations; baseline is FCFS, not observed hospital workflow.",
            "No clinical triage, real patient effects, time saved, fairness result, or hospital impact is inferred.",
        ],
    }
    from eval.replay_sim import derive_outcomes

    replay["simulation_notice"] = (
        "Deterministic synthetic workload simulation used to test software ownership and "
        "queue logic. Not an observed outcome at Guru Nanak Hospital."
    )
    replay["simulated_outcomes"] = derive_outcomes(replay)
    return replay


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42026)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    replay = build_replay(args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(replay, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(replay['booking_requests'])} requests and {len(replay['arrivals'])} arrivals; seed={args.seed}; out={args.out}")


if __name__ == "__main__":
    main()
