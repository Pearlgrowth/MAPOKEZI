"""Pure deterministic replay simulation, separate from report scoring."""
from __future__ import annotations

import math
import statistics
from datetime import datetime
from typing import Any, Mapping, Sequence

def percentile(values: Sequence[float], percentile_value: float) -> float | None:
    if not values:
        return None
    if not 0 <= percentile_value <= 100:
        raise ValueError("percentile must be between 0 and 100")
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile_value / 100 * len(ordered)))
    return float(ordered[rank - 1])


def _parse_timestamp(value: str, field: str) -> datetime:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError) as exc:
        raise ValueError(f"{field} must be ISO datetime") from exc


def _timestamp_minutes(value: str, origin: datetime) -> float:
    timestamp = _parse_timestamp(value, "timestamp")
    if timestamp.tzinfo is not None and origin.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=None)
    return (timestamp - origin).total_seconds() / 60


def _format_duration_stats(values: Sequence[float]) -> dict[str, Any]:
    return {"count": len(values), "median_minutes": statistics.median(values) if values else None,
            "p95_minutes": percentile(values, 95), "longest_minutes": max(values) if values else None}


def simulate_requests(events: Sequence[Mapping[str, Any]], cutoff: str, reviewers: int,
                      policy: str) -> dict[str, Any]:
    if policy not in ("fcfs", "mapokezi") or reviewers < 1:
        raise ValueError("invalid request simulation policy or reviewer count")
    cutoff_dt = _parse_timestamp(cutoff, "observation_cutoff")
    origin = min(_parse_timestamp(str(e["received_at"]), "received_at") for e in events)
    pending = sorted(events, key=lambda e: (str(e["received_at"]), str(e["id"])))
    waiting: list[tuple[Mapping[str, Any], float]] = []
    busy: list[tuple[float, int, Mapping[str, Any]]] = []
    free_reviewers = list(range(reviewers))
    outcomes: dict[str, dict[str, Any]] = {}
    i = 0
    now = _timestamp_minutes(str(pending[0]["received_at"]), origin) if pending else 0.0
    cutoff_minutes = _timestamp_minutes(cutoff_dt.isoformat(), origin)
    while i < len(pending) or waiting or busy:
        next_received = _timestamp_minutes(str(pending[i]["received_at"]), origin) if i < len(pending) else math.inf
        next_finished = busy[0][0] if busy else math.inf
        now = min(next_received, next_finished, cutoff_minutes)
        while busy and busy[0][0] <= now:
            finished, reviewer_id, event = busy.pop(0)
            free_reviewers.append(reviewer_id)
            outcomes[str(event["id"])]["confirmed_at_minute"] = finished
        while i < len(pending) and _timestamp_minutes(str(pending[i]["received_at"]), origin) <= now:
            event = pending[i]
            received = _timestamp_minutes(str(event["received_at"]), origin)
            waiting.append((event, received))
            outcomes[str(event["id"])] = {"received_minute": received,
                                           "human_review_at_minute": None,
                                           "confirmed_at_minute": None}
            i += 1
        if now >= cutoff_minutes:
            break
        while free_reviewers and waiting:
            if policy == "fcfs":
                selected = min(range(len(waiting)), key=lambda j: (waiting[j][1], str(waiting[j][0]["id"])))
            else:
                selected = min(range(len(waiting)), key=lambda j: (
                    {"urgent": 0, "check": 1, "normal": 2}.get(str(waiting[j][0].get("safety", "normal")), 2),
                    waiting[j][1], str(waiting[j][0]["id"])))
            event, received = waiting.pop(selected)
            work = float(event["work_minutes"])
            reviewer_id = free_reviewers.pop()
            finish = now + work
            outcomes[str(event["id"])] = {"received_minute": received,
                                          "human_review_at_minute": now,
                                          "confirmed_at_minute": finish}
            busy.append((finish, reviewer_id, event))
            busy.sort(key=lambda item: (item[0], item[1]))
        if not math.isfinite(min(
            _timestamp_minutes(str(pending[i]["received_at"]), origin) if i < len(pending) else math.inf,
            busy[0][0] if busy else math.inf,
        )):
            break
    confirmations: list[float] = []
    unresolved = amber = red = 0
    urgent_review: list[float] = []
    check_review: list[float] = []
    urgent_case_count = sum(event.get("safety") == "urgent" for event in events)
    check_case_count = sum(event.get("safety") == "check" for event in events)
    for event in events:
        outcome = outcomes[str(event["id"])]
        received = outcome["received_minute"]
        confirmed = outcome["confirmed_at_minute"]
        if confirmed is not None and confirmed <= cutoff_minutes:
            confirmations.append(confirmed - received)
            elapsed = confirmed - received
        else:
            unresolved += 1
            elapsed = cutoff_minutes - received
        if elapsed >= 120:
            red += 1
        elif elapsed > 60:
            amber += 1
        reviewed = outcome["human_review_at_minute"]
        if reviewed is not None and event.get("safety") == "urgent":
            urgent_review.append(reviewed - received)
        if reviewed is not None and event.get("safety") == "check":
            check_review.append(reviewed - received)
    urgent_review_stats = _format_duration_stats(urgent_review)
    urgent_review_stats["case_denominator"] = urgent_case_count
    urgent_review_stats["not_reviewed_at_cutoff"] = urgent_case_count - len(urgent_review)
    check_review_stats = _format_duration_stats(check_review)
    check_review_stats["case_denominator"] = check_case_count
    check_review_stats["not_reviewed_at_cutoff"] = check_case_count - len(check_review)
    return {"confirmation": _format_duration_stats(confirmations),
            "unresolved_at_cutoff": {"count": unresolved, "denominator": len(events)},
            "amber_sla_breaches": {"count": amber, "denominator": len(events)},
            "red_sla_breaches": {"count": red, "denominator": len(events)},
            "urgent_time_to_human_review": urgent_review_stats,
            "check_time_to_human_review": check_review_stats,
            "outcomes": outcomes,
            "observation_cutoff": cutoff_dt.isoformat(),
            "policy": policy}


def _queue_choose(waiting: list[Mapping[str, Any]], now: float, policy: str,
                  calls_since_walkin: int, every_nth: int, grace: float) -> Mapping[str, Any] | None:
    if not waiting:
        return None
    if policy == "fcfs":
        return min(waiting, key=lambda e: (float(e["_arrival_minute"]), str(e["id"])))
    urgents = [e for e in waiting if e.get("priority") == "urgent"]
    if urgents:
        return min(urgents, key=lambda e: (float(e["_arrival_minute"]), str(e["id"])))
    walkins = [e for e in waiting if e.get("kind") == "walk_in"]
    if walkins and every_nth > 0 and (calls_since_walkin + 1) % every_nth == 0:
        return max(walkins, key=lambda e: (float(e["_arrival_minute"]), str(e["id"])))
    priorities = [e for e in waiting if e.get("priority") == "priority"]
    if priorities:
        return min(priorities, key=lambda e: (float(e["_arrival_minute"]), str(e["id"])))
    booked = [e for e in waiting if e.get("kind") == "booked"]
    eligible = [e for e in booked if abs(float(e["_slot_minute"]) - now) <= grace]
    if eligible:
        return min(eligible, key=lambda e: (float(e["_slot_minute"]), float(e["_arrival_minute"])))
    late = [e for e in booked if float(e["_slot_minute"]) < now - grace]
    if late:
        # Late bookings enter the callable arrival-order fallback; they do not vanish.
        return min(late, key=lambda e: (float(e["_arrival_minute"]), str(e["id"])))
    if walkins:
        return min(walkins, key=lambda e: (float(e["_arrival_minute"]), str(e["id"])))
    return None


def simulate_queue(events: Sequence[Mapping[str, Any]], counters_by_lane: Mapping[str, int],
                   policy: str, *, walk_in_every_nth_call: int = 3,
                   booked_grace_minutes: int = 15,
                   no_show_call_minutes: int = 3) -> dict[str, Any]:
    if policy not in ("fcfs", "mapokezi"):
        raise ValueError("invalid queue policy")
    timestamps = [_parse_timestamp(str(e["arrival_at"]), "arrival_at") for e in events]
    origin = min(timestamps)
    by_lane: dict[str, list[dict[str, Any]]] = {}
    for event in events:
        if event["lane"] not in counters_by_lane or counters_by_lane[event["lane"]] < 1:
            raise ValueError(f"no configured counter for lane {event['lane']}")
        enriched = dict(event)
        enriched["_arrival_minute"] = _timestamp_minutes(str(event["arrival_at"]), origin)
        enriched["_slot_minute"] = (_timestamp_minutes(str(event["slot_at"]), origin)
                                    if event.get("slot_at") else math.inf)
        by_lane.setdefault(str(event["lane"]), []).append(enriched)
    outcomes: dict[str, dict[str, Any]] = {}
    for lane, lane_events in by_lane.items():
        pending = sorted(lane_events, key=lambda e: (e["_arrival_minute"], str(e["id"])))
        waiting: list[Mapping[str, Any]] = []
        busy: list[tuple[float, int, Mapping[str, Any]]] = []
        available = list(range(counters_by_lane[lane]))
        calls_since_walkin = 0
        index = 0
        while index < len(pending) or waiting or busy:
            next_arrival = float(pending[index]["_arrival_minute"]) if index < len(pending) else math.inf
            next_finish = busy[0][0] if busy else math.inf
            next_release = math.inf
            if policy == "mapokezi":
                releases = [e["_slot_minute"] - booked_grace_minutes for e in waiting
                            if e.get("kind") == "booked"
                            and e["_slot_minute"] > e["_arrival_minute"] + booked_grace_minutes
                            and e["_slot_minute"] - booked_grace_minutes > now]
                if releases:
                    next_release = min(releases)
            now = min(next_arrival, next_finish, next_release)
            if not math.isfinite(now):
                break
            while busy and busy[0][0] <= now:
                finish, counter_id, event = busy.pop(0)
                available.append(counter_id)
                outcomes[str(event["id"])] ["completed_at_minute"] = finish
            while index < len(pending) and float(pending[index]["_arrival_minute"]) <= now:
                waiting.append(pending[index])
                index += 1
            while available and waiting:
                chosen = _queue_choose(waiting, now, policy, calls_since_walkin,
                                       walk_in_every_nth_call, booked_grace_minutes)
                if chosen is None:
                    break
                waiting.remove(chosen)
                counter_id = available.pop()
                called = now
                arrived = float(chosen["_arrival_minute"])
                outcomes[str(chosen["id"])] = {
                    "lane": lane, "kind": chosen["kind"], "priority": chosen["priority"],
                    "arrival_minute": arrived, "called_at_minute": called,
                    "wait_minutes": max(0.0, called - arrived),
                    "slot_at_minute": chosen["_slot_minute"],
                    "no_show": bool(chosen.get("no_show", False)),
                    "completed_at_minute": None,
                }
                if chosen.get("kind") == "walk_in":
                    calls_since_walkin = 0
                else:
                    calls_since_walkin += 1
                duration = no_show_call_minutes if chosen.get("no_show") else float(chosen["service_minutes"])
                busy.append((called + duration, counter_id, chosen))
                busy.sort(key=lambda item: (item[0], item[1]))
    all_waits = [value["wait_minutes"] for value in outcomes.values()]
    walkin_waits = [v["wait_minutes"] for v in outcomes.values() if v["kind"] == "walk_in"]
    booked = [v for v in outcomes.values() if v["kind"] == "booked"]
    within_slot = sum(abs(v["called_at_minute"] - v["slot_at_minute"]) <= 15 for v in booked)
    urgent_waits = [v["wait_minutes"] for v in outcomes.values() if v["priority"] == "urgent"]
    lane_stats: dict[str, Any] = {}
    for lane in sorted({str(e["lane"]) for e in events}):
        lane_stats[lane] = {}
        for kind in ("booked", "walk_in"):
            values = [v["wait_minutes"] for v in outcomes.values()
                      if v["lane"] == lane and v["kind"] == kind]
            lane_stats[lane][kind] = _format_duration_stats(values)
    kind_stats = {kind: _format_duration_stats([v["wait_minutes"] for v in outcomes.values()
                                                if v["kind"] == kind])
                  for kind in ("booked", "walk_in")}
    return {"wait": _format_duration_stats(all_waits),
            "walk_in_wait": _format_duration_stats(walkin_waits),
            "booked_called_within_15m_of_slot": {"count": within_slot, "denominator": len(booked)},
            "urgent_time_to_call": _format_duration_stats(urgent_waits),
            "no_show_count": sum(bool(v["no_show"]) for v in outcomes.values()),
            "by_lane": lane_stats, "by_patient_kind": kind_stats,
            "outcomes": outcomes, "policy": policy}



def derive_outcomes(replay: Mapping[str, Any]) -> dict[str, Any]:
    staff = replay["staffing"]
    requests = replay["booking_requests"]
    arrivals = replay["arrivals"]
    return {
        "request_outcomes": {
            "baseline_fcfs": simulate_requests(requests, replay["observation_cutoff"],
                                               int(staff["booking_reviewers"]), "fcfs"),
            "mapokezi": simulate_requests(requests, replay["observation_cutoff"],
                                           int(staff["booking_reviewers"]), "mapokezi"),
        },
        "queue_outcomes": {
            "baseline_fcfs": simulate_queue(arrivals, staff["queue_counters"], "fcfs"),
            "mapokezi": simulate_queue(
                arrivals, staff["queue_counters"], "mapokezi",
                walk_in_every_nth_call=int(replay["queue_rules"]["walk_in_every_nth_call"]),
                booked_grace_minutes=int(replay["queue_rules"]["booked_grace_minutes"]),
            ),
        },
    }
