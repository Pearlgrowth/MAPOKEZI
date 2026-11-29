"""Queue ordering, recalls and wait estimates. Owner: Evans. Spec: README 8.3 + config/queue.yaml.

On "Call next" (README 8.3 flowchart):
  1. oldest staff-marked URGENT ticket
  2. if this is the Nth call since a walk-in was last called (walk_in_every_nth_call)
     -> longest-waiting walk-in                                  (anti-starvation)
  3. oldest staff-marked PRIORITY ticket (elderly, pregnant, disability)
  4. booked patient whose slot time has come (slot start <= now + booked_grace_minutes)
     -> earliest slot
  5. oldest walk-in
  6. nobody else left: earliest booked patient, even if early (never idle a free counter)

Staff press the button; this module only proposes which ticket. It never calls anyone.
All functions are PURE (no DB, no clock reads unless passed `now`) so they're easy to test.

A waiting ticket is a mapping with at least:
    id, kind ("booked" | "walk_in"), priority ("normal" | "priority" | "urgent"),
    issued_at (aware datetime), slot_start_at (aware datetime or None, for booked)
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal

from backend.app.config import load_rules

Ticket = Mapping[str, Any]
Reason = Literal["urgent", "anti_starvation", "priority", "booked_due", "walk_in", "booked_early"]


@dataclass(frozen=True)
class QueueRules:
    booked_grace_minutes: int = 15
    walk_in_every_nth_call: int = 3
    max_recalls: int = 3

    @classmethod
    def from_config(cls, cfg: Mapping[str, Any] | None = None) -> QueueRules:
        c = load_rules("queue") if cfg is None else cfg
        rules = cls(
            booked_grace_minutes=int(c.get("booked_grace_minutes", 15)),
            walk_in_every_nth_call=int(c.get("walk_in_every_nth_call", 3)),
            max_recalls=int(c.get("max_recalls", 3)),
        )
        if rules.booked_grace_minutes < 0 or rules.walk_in_every_nth_call < 1 or rules.max_recalls < 0:
            raise ValueError("config/queue.yaml: grace >= 0, walk_in_every_nth_call >= 1, max_recalls >= 0")
        return rules


def _issued(t: Ticket) -> tuple[datetime, Any]:
    return (t["issued_at"], t["id"])


def _slot(t: Ticket) -> tuple[datetime, datetime, Any]:
    return (t.get("slot_start_at") or t["issued_at"], t["issued_at"], t["id"])


def choose_next_with_reason(
    waiting: Sequence[Ticket],
    calls_since_walk_in: int,
    now: datetime,
    rules: QueueRules | None = None,
) -> tuple[Ticket | None, Reason | None]:
    """Pick the next ticket and say which rule picked it (for the audit log)."""
    r = rules or QueueRules.from_config()
    if not waiting:
        return None, None

    urgent = [t for t in waiting if t["priority"] == "urgent"]
    if urgent:
        return min(urgent, key=_issued), "urgent"

    walk_ins = [t for t in waiting if t["kind"] == "walk_in"]
    # calls_since_walk_in = calls made since a walk-in was last called.
    # With N=3, after 2 other calls the 3rd call goes to the longest-waiting walk-in.
    if walk_ins and calls_since_walk_in >= r.walk_in_every_nth_call - 1:
        return min(walk_ins, key=_issued), "anti_starvation"

    priority = [t for t in waiting if t["priority"] == "priority"]
    if priority:
        return min(priority, key=_issued), "priority"

    due_by = now + timedelta(minutes=r.booked_grace_minutes)
    booked = [t for t in waiting if t["kind"] == "booked"]
    due = [t for t in booked if t.get("slot_start_at") is None or t["slot_start_at"] <= due_by]
    if due:
        return min(due, key=_slot), "booked_due"

    if walk_ins:
        return min(walk_ins, key=_issued), "walk_in"

    return min(booked, key=_slot), "booked_early"


def choose_next(
    waiting: Sequence[Ticket], calls_since_walk_in: int, now: datetime, rules: QueueRules | None = None
) -> Ticket | None:
    return choose_next_with_reason(waiting, calls_since_walk_in, now, rules)[0]


def next_calls_since_walk_in(called: Ticket, calls_since_walk_in: int) -> int:
    """Counter to store after a call: resets when a walk-in is called."""
    return 0 if called["kind"] == "walk_in" else calls_since_walk_in + 1


def predicted_order(
    waiting: Sequence[Ticket], calls_since_walk_in: int, now: datetime, rules: QueueRules | None = None
) -> list[Ticket]:
    """The order the engine would call everyone in if nobody new arrived.

    Positions shown on tickets and the board come from this, so they agree with Call next.
    """
    r = rules or QueueRules.from_config()
    remaining = list(waiting)
    order: list[Ticket] = []
    counter = calls_since_walk_in
    while remaining:
        nxt = choose_next(remaining, counter, now, r)
        assert nxt is not None
        order.append(nxt)
        remaining = [t for t in remaining if t["id"] != nxt["id"]]
        counter = next_calls_since_walk_in(nxt, counter)
    return order


def positions(
    waiting: Sequence[Ticket], calls_since_walk_in: int, now: datetime, rules: QueueRules | None = None
) -> dict[Any, int]:
    """ticket id -> 1-based position."""
    return {t["id"]: i for i, t in enumerate(predicted_order(waiting, calls_since_walk_in, now, rules), 1)}


def after_recall(recall_count: int, rules: QueueRules | None = None) -> tuple[int, Literal["called", "no_show"]]:
    """Staff pressed Recall. Returns (new recall_count, new status).

    After max_recalls recalls with no answer, the next press marks the ticket no-show.
    """
    r = rules or QueueRules.from_config()
    if recall_count >= r.max_recalls:
        return recall_count, "no_show"
    return recall_count + 1, "called"


def wait_estimate(position: int, median_service_minutes: float | None, open_counters: int) -> int | None:
    """Minutes until called: position x median service time / open counters (README 8.1 #6).

    None when there is nothing honest to show (no service history yet, or no counter open).
    """
    if position < 1:
        raise ValueError("position starts at 1")
    if median_service_minutes is None or median_service_minutes <= 0 or open_counters <= 0:
        return None
    return math.ceil(position * median_service_minutes / open_counters)
