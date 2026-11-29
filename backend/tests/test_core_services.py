from datetime import datetime, timezone

import pytest

from backend.app.services import danger, queue_engine, sla
from backend.app.phone import normalise_phone
from eval.replay_sim import _queue_choose


@pytest.mark.parametrize("text", ["chest pain now", "Nina maumivu ya kifua", "damuuu"])
def test_danger_explicit_terms_route_urgent(text):
    assert danger.scan(text) == "urgent"


@pytest.mark.parametrize("text", ["no bleeding", "sina maumivu ya kifua"])
def test_negated_danger_is_check(text):
    assert danger.scan(text) == "check"


def test_other_person_still_routes_and_proofreading_is_uncertain():
    assert danger.scan("My sister has chest pain") == "urgent"
    assert danger.scan("Please proofread the phrase chest pain") == "check"
    assert danger.scan('The old note says "seizure"; please review it') == "check"


def test_claude_hint_only_raises_severity():
    assert danger.combine("normal", "possible") == "check"
    assert danger.combine("check", "likely") == "urgent"
    assert danger.combine("urgent", "none") == "urgent"


def test_queue_anti_starvation_selects_oldest_walkin():
    waiting = [
        {"id": "old", "kind": "walk_in", "priority": "normal", "arrival_at": 1},
        {"id": "new", "kind": "walk_in", "priority": "normal", "arrival_at": 4},
    ]
    assert queue_engine.choose_next(waiting, 2, 5, 3)["id"] == "old"
    assert _queue_choose(waiting, 5, "mapokezi", 2, 3, 15)["id"] == "old"


def test_queue_late_booking_and_ordered_classes_remain_callable():
    waiting = [
        {"id": "late", "kind": "booked", "priority": "normal", "arrival_at": 1, "slot_at": -30},
        {"id": "walk", "kind": "walk_in", "priority": "normal", "arrival_at": 2},
    ]
    assert queue_engine.choose_next(waiting, 0, 10, 3, 15)["id"] == "late"
    waiting.extend([
        {"id": "urgent", "kind": "walk_in", "priority": "urgent", "arrival_at": 9},
        {"id": "priority", "kind": "walk_in", "priority": "priority", "arrival_at": 3},
    ])
    assert queue_engine.choose_next(waiting, 0, 10, 3, 15)["id"] == "urgent"


def test_queue_wait_estimate_validates_open_counters():
    assert queue_engine.wait_estimate(4, 10, 2) == 20
    with pytest.raises(ValueError):
        queue_engine.wait_estimate(1, 10, 0)


def test_nondefault_sla_rules_are_used(tmp_path, monkeypatch):
    from backend.app import config

    (tmp_path / "sla.yaml").write_text("amber_minutes: 7\nred_minutes: 11\n")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    config.load_rules.cache_clear()
    try:
        assert sla.sla_colour(6) == "green"
        assert sla.sla_colour(7) == "amber"
        assert sla.sla_colour(11) == "red"
    finally:
        config.load_rules.cache_clear()


def test_eval_and_production_phone_normalisation_match():
    from eval.run_eval import normalize_prediction

    assert normalize_prediction({"phone": "0712 345 678"})["phone"] == normalise_phone("0712 345 678")

