"""Tests for Evans's services: danger words, SLA, queue engine, parsers.

Run: pytest backend/tests -q      (no network: the Claude client is faked)
All data is fictional.
"""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2
import pytest

from backend.app.services import danger, parser, sla
from backend.app.services import queue_engine as qe

TODAY = date(2026, 11, 28)  # a Saturday
NOW = datetime(2026, 12, 1, 6, 0, tzinfo=UTC)  # 09:00 Nairobi


# ---------------------------------------------------------------------------
# danger.py (README 14.5)
# ---------------------------------------------------------------------------


def test_normalise() -> None:
    assert danger.normalise("I can't breathe!!!") == "i cant breathe"
    assert danger.normalise("Damuuu NYINGI") == "damu nyingi"
    assert danger.normalise("seizure?") == "seizure ?"


@pytest.mark.parametrize(
    "text",
    [
        "Please call me; I have chest pain right now.",
        "I CAN'T BREATHE",
        "Nina maumivu ya kifuaaa sasa",
        "Baba amezimia sasa hivi",
        "Blood inatoka mob sasa",
        "My child is unconscious",
        "Dada ana degedege",
    ],
)
def test_urgent(text: str) -> None:
    assert danger.scan(text) == "urgent"


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("No bleeding now; please book ANC.", "negated"),
        ("Sina maumivu ya kifua sasa", "negated"),
        ("I don't have severe pain now", "negated"),
        ("A leaflet that mentions the word seizure", "mention"),
        ("An old note says 'seizure?' please check", "mention"),
        ("My mum had heavy bleeding last week but none now", "past"),
        ("Mama alisema alizimia wiki iliyopita", "check_only"),
    ],
)
def test_lowered_to_check_never_dropped(text: str, reason: str) -> None:
    assert danger.scan(text) == "check"
    assert reason in {m.reason for m in danger.explain(text)}


@pytest.mark.parametrize("text", ["Book diabetes clinic Tuesday", "Habari, naomba miadi kesho", "pained", ""])
def test_normal(text: str) -> None:
    assert danger.scan(text) == "normal"


def test_whole_words_only() -> None:
    # "chest painting" must not match "chest pain"
    assert danger.scan("I do chest painting at school") == "normal"


def test_one_real_danger_beats_a_negated_one() -> None:
    assert danger.scan("No bleeding, but I have chest pain now") == "urgent"


@pytest.mark.parametrize(
    ("rule", "hint", "expected"),
    [
        ("normal", "none", "normal"), ("normal", None, "normal"), ("normal", "possible", "check"),
        ("normal", "likely", "urgent"), ("check", "none", "check"), ("check", "likely", "urgent"),
        ("urgent", "none", "urgent"), ("urgent", "possible", "urgent"),
    ],
)  # fmt: skip
def test_combine_raises_never_lowers(rule: danger.Level, hint: str | None, expected: str) -> None:
    assert danger.combine(rule, hint) == expected


def test_rules_come_from_config() -> None:
    rules = danger.build_rules({"en": ["snake bite"], "negations": ["no"]})
    assert danger.scan("snake bite!", rules) == "urgent"
    assert danger.scan("no snake bite", rules) == "check"
    assert danger.scan("chest pain", rules) == "normal"


# ---------------------------------------------------------------------------
# sla.py
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("age", "colour"), [(0, "green"), (59, "green"), (60, "amber"), (119, "amber"), (120, "red")])
def test_sla_colour_from_config_file(age: int, colour: str) -> None:
    assert sla.sla_colour(age) == colour  # config/sla.yaml: 60 / 120


def test_sla_custom_and_invalid_config() -> None:
    assert sla.sla_colour(10, {"amber_after_minutes": 5, "red_after_minutes": 30}) == "amber"
    with pytest.raises(ValueError):
        sla.thresholds({"amber_after_minutes": 120, "red_after_minutes": 60})
    with pytest.raises(ValueError):
        sla.thresholds({})


def test_age_minutes() -> None:
    assert sla.age_minutes(NOW - timedelta(minutes=47, seconds=30), NOW) == 47
    assert sla.age_minutes(NOW + timedelta(minutes=5), NOW) == 0
    with pytest.raises(ValueError):
        sla.age_minutes(datetime(2026, 12, 1, 9, 0), NOW)


# ---------------------------------------------------------------------------
# queue_engine.py (README 8.3)
# ---------------------------------------------------------------------------

RULES = qe.QueueRules(booked_grace_minutes=15, walk_in_every_nth_call=3, max_recalls=3)


def t(id_: str, kind: str = "walk_in", priority: str = "normal", issued: int = 0, slot: int | None = None) -> dict[str, Any]:
    """Ticket issued `issued` minutes before NOW; slot `slot` minutes from NOW."""
    return {
        "id": id_, "kind": kind, "priority": priority,
        "issued_at": NOW - timedelta(minutes=issued),
        "slot_start_at": None if slot is None else NOW + timedelta(minutes=slot),
    }  # fmt: skip


def next_id(q: list[dict[str, Any]], counter: int = 0) -> str:
    chosen = qe.choose_next(q, counter, NOW, RULES)
    assert chosen is not None
    return chosen["id"]


def test_empty_queue() -> None:
    assert qe.choose_next([], 0, NOW, RULES) is None


def test_urgent_first_even_over_anti_starvation() -> None:
    q = [t("W1", issued=90), t("U1", priority="urgent", issued=1)]
    assert qe.choose_next_with_reason(q, 5, NOW, RULES) == (q[1], "urgent")


def test_priority_before_booked_and_walk_ins() -> None:
    q = [t("W1", issued=30), t("B1", "booked", issued=10, slot=-5), t("P1", priority="priority", issued=2)]
    assert next_id(q) == "P1"


def test_booked_due_within_grace_beats_walk_in() -> None:
    q = [t("W1", issued=30), t("B1", "booked", issued=5, slot=10)]
    assert qe.choose_next_with_reason(q, 0, NOW, RULES)[1] == "booked_due"


def test_booked_too_early_waits_behind_walk_in() -> None:
    q = [t("W1", issued=30), t("B1", "booked", issued=5, slot=60)]
    assert next_id(q) == "W1"


def test_earliest_slot_among_due_bookings() -> None:
    q = [t("B2", "booked", issued=40, slot=5), t("B1", "booked", issued=5, slot=-10)]
    assert next_id(q) == "B1"


def test_anti_starvation_every_third_call() -> None:
    # Many due bookings, one walk-in: walk-in is called on the 3rd call.
    q = [t(f"B{i}", "booked", issued=5, slot=-i) for i in range(1, 6)] + [t("W1", issued=60)]
    called, counter = [], 0
    for _ in range(3):
        nxt = qe.choose_next(q, counter, NOW, RULES)
        assert nxt is not None
        called.append(nxt["id"])
        q = [x for x in q if x["id"] != nxt["id"]]
        counter = qe.next_calls_since_walk_in(nxt, counter)
    assert called == ["B5", "B4", "W1"]
    assert counter == 0


def test_only_early_bookings_left_still_called() -> None:
    q = [t("B1", "booked", issued=1, slot=90)]
    assert qe.choose_next_with_reason(q, 0, NOW, RULES) == (q[0], "booked_early")


def test_positions_match_call_order() -> None:
    q = [t("W1", issued=30), t("U1", priority="urgent", issued=1), t("B1", "booked", issued=5, slot=0)]
    assert qe.positions(q, 0, NOW, RULES) == {"U1": 1, "B1": 2, "W1": 3}


@pytest.mark.parametrize(("count", "expected"), [(0, (1, "called")), (2, (3, "called")), (3, (3, "no_show"))])
def test_recall_limit(count: int, expected: tuple[int, str]) -> None:
    assert qe.after_recall(count, RULES) == expected


def test_wait_estimate() -> None:
    assert qe.wait_estimate(4, 9.0, 2) == 18
    assert qe.wait_estimate(1, 4.5, 1) == 5
    assert qe.wait_estimate(3, None, 2) is None
    assert qe.wait_estimate(3, 5.0, 0) is None
    with pytest.raises(ValueError):
        qe.wait_estimate(0, 5.0, 1)


def test_queue_rules_from_config_file() -> None:
    assert qe.QueueRules.from_config() == qe.QueueRules(15, 3, 3)
    with pytest.raises(ValueError):
        qe.QueueRules.from_config({"walk_in_every_nth_call": 0})


# ---------------------------------------------------------------------------
# parser.py - regex baseline
# ---------------------------------------------------------------------------


def test_regex_swahili_booking() -> None:
    out = parser.parse_request_regex(
        "Habari, nataka kuona daktari wa sukari Jumanne asubuhi, ni Wanjiru 0712 345 678", TODAY
    )
    assert out["patient_name"] == "Wanjiru"
    assert out["phone"] == "+254712345678"
    assert out["service"] == "DIAB"
    assert out["preferred_date"] == "2026-12-01"
    assert out["preferred_time_window"] == "morning"
    assert out["language"] == "sw"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("kesho", "2026-11-29"), ("tomorrow", "2026-11-29"), ("keshokutwa", "2026-11-30"),
        ("next Friday", "2026-12-04"), ("Saturday", "2026-12-05"), ("tarehe 8 Desemba 2026", "2026-12-08"),
        ("on 3rd January", "2027-01-03"), ("whenever", None),
    ],
)  # fmt: skip
def test_regex_dates(text: str, expected: str | None) -> None:
    assert parser.parse_request_regex(text, TODAY)["preferred_date"] == expected


@pytest.mark.parametrize(
    ("raw", "e164"),
    [("0712 345 678", "+254712345678"), ("+254 111-222-505", "+254111222505"), ("254700000101", "+254700000101"),
     ("call 020 123 4567", None), ("07123", None)],
)  # fmt: skip
def test_find_phone(raw: str, e164: str | None) -> None:
    assert parser.find_phone(raw) == e164


def test_regex_never_raises_on_junk() -> None:
    for junk in ["", "????", "1/45/9999", "x" * 5000, "Ni , ni"]:
        out = parser.parse_request_regex(junk, TODAY)
        assert set(out) >= {"patient_name", "phone", "service", "missing_fields"}


# ---------------------------------------------------------------------------
# parser.py - Claude parser with a fake client (no network)
# ---------------------------------------------------------------------------

GOOD_INPUT = {
    "patient_name": "Wanjiru", "phone": "0712 345 678", "language": "sw", "service": "diab",
    "preferred_date": "2026-12-01", "preferred_time_window": "morning", "is_returning_patient": None,
    "reason_summary": "Wants to see the diabetes doctor", "urgency_hint": "none",
    "field_confidence": {"patient_name": 0.7, "phone": 1.4, "service": 0.93}, "missing_fields": ["surname"],
}  # fmt: skip


class FakeMessages:
    def __init__(self, result: Any) -> None:
        self.result = result
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def fake_reply(tool_input: Any, stop_reason: str = "tool_use") -> SimpleNamespace:
    block = SimpleNamespace(type="tool_use", name=parser.TOOL_NAME, input=tool_input)
    return SimpleNamespace(content=[block], stop_reason=stop_reason, _request_id="req_test")


@pytest.fixture
def fake_claude(monkeypatch: pytest.MonkeyPatch):
    def install(result: Any) -> FakeMessages:
        messages = FakeMessages(result)
        monkeypatch.setattr(parser, "_client", lambda: SimpleNamespace(messages=messages))
        monkeypatch.setattr(parser, "get_settings", lambda: SimpleNamespace(
            claude_enabled=True, anthropic_model="claude-haiku-5-5", anthropic_api_key=""))
        return messages
    return install


def test_claude_success_is_cleaned(fake_claude) -> None:
    messages = fake_claude(fake_reply(GOOD_INPUT))
    out = parser.parse_request("Habari, ni Wanjiru 0712 345 678", TODAY)
    assert out is not None
    assert out["phone"] == "+254712345678"  # normalised
    assert out["service"] == "DIAB"
    assert out["field_confidence"]["phone"] == 1.0  # clamped
    call = messages.calls[0]
    assert call["tool_choice"] == {"type": "tool", "name": parser.TOOL_NAME}
    assert call["model"] == "claude-haiku-5-5"
    # Only the message text and today's date are sent.
    assert call["messages"] == [{"role": "user", "content":
                                 "Today is 2026-11-28 (Saturday).\n\nMessage:\nHabari, ni Wanjiru 0712 345 678"}]


def test_claude_bad_values_are_dropped_not_trusted(fake_claude) -> None:
    fake_claude(fake_reply({**GOOD_INPUT, "service": "CARDIO", "preferred_date": "next week", "phone": "12345"}))
    out = parser.parse_request("x", TODAY)
    assert out is not None
    assert out["service"] is None and out["preferred_date"] is None and out["phone"] is None
    assert {"service", "preferred_date", "phone"} <= set(out["missing_fields"])


_REQ = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


@pytest.mark.parametrize(
    "failure",
    [
        anthropic.APIConnectionError(request=_REQ),
        anthropic.APITimeoutError(request=_REQ),
        anthropic.RateLimitError("slow down", response=httpx2.Response(429, request=_REQ), body=None),
        anthropic.InternalServerError("boom", response=httpx2.Response(500, request=_REQ), body=None),
        anthropic.AuthenticationError("no key", response=httpx2.Response(401, request=_REQ), body=None),
    ],
)
def test_claude_failures_mean_manual_entry(fake_claude, failure: Exception) -> None:
    fake_claude(failure)
    assert parser.parse_request("Habari", TODAY) is None


def test_claude_refusal_or_garbage_means_manual_entry(fake_claude) -> None:
    fake_claude(fake_reply(GOOD_INPUT, stop_reason="refusal"))
    assert parser.parse_request("x", TODAY) is None
    fake_claude(fake_reply({"language": "klingon"}))
    assert parser.parse_request("x", TODAY) is None
    fake_claude(SimpleNamespace(content=[], stop_reason="end_turn", _request_id="r"))
    assert parser.parse_request("x", TODAY) is None


def test_claude_disabled_makes_no_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(parser, "get_settings", lambda: SimpleNamespace(claude_enabled=False))
    monkeypatch.setattr(parser, "_client", lambda: pytest.fail("Claude must not be called"))
    assert parser.parse_request("Habari", TODAY) is None
