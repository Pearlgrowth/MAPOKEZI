from __future__ import annotations

import hashlib
import json
from datetime import date

import pytest

from eval import run_eval
from eval.generate_day_replay import build_replay
from eval.generate_messages_labelled import build_records


def _record(record_id: str, text: str, danger: str, *, phone=None, name=None,
            service=None, slices=None):
    return {
        "id": record_id,
        "text": text,
        "today": "2026-11-28",
        "slice": (slices or ["routine_booking"])[0],
        "slices": slices or ["routine_booking"],
        "expected": {
            "patient_name": name,
            "phone": phone,
            "language": "en",
            "service": service,
            "preferred_date": None,
            "preferred_time_window": None,
            "is_returning_patient": None,
            "reason_summary": "Wants a clinic appointment",
            "urgency_hint": "none",
            "danger": danger,
        },
        "review": {"status": "pending", "reviewer": None, "reviewed_at": None},
    }


def _tiny_score():
    records = [
        _record("m1", "normal", "normal", phone="+254712345678", name="Wanjiru", service="DIAB"),
        _record("m2", "negated", "check", slices=["negated_danger"]),
        _record("m3", "urgent", "urgent", phone="+254700000101", name="Achieng", service="GOPD"),
        _record("m4", "false-positive", "normal"),
    ]
    predictions = [
        {"patient_name": "  WANJIRU ", "phone": "+254712345678", "language": "en",
         "service": "diab", "preferred_date": None, "preferred_time_window": None,
         "is_returning_patient": None, "urgency_hint": "none",
         "field_confidence": {"patient_name": 0.95}},
        {"patient_name": None, "phone": None, "language": "en", "service": None,
         "preferred_date": None, "preferred_time_window": None, "is_returning_patient": None,
         "urgency_hint": "none"},
        None,
        {"patient_name": None, "phone": "+254711111111", "language": "en", "service": None,
         "preferred_date": None, "preferred_time_window": None, "is_returning_patient": None,
         "urgency_hint": "none"},
    ]

    def scan(text):
        return {"normal": "normal", "negated": "check", "urgent": "urgent",
                "false-positive": "urgent"}[text]

    return records, predictions, run_eval.score_message_set(
        records, predictions,
        [None, None, "parser_unavailable", None],
        scan_fn=scan,
        combine_fn=lambda rule, hint: rule,
    )


def test_field_metrics_nulls_failures_and_whole_record_match():
    _, _, score = _tiny_score()
    phone = score["field_metrics"]["phone"]
    assert phone["all_record_accuracy"] == {
        "numerator": 2, "denominator": 4, "value": 0.5,
        "wilson_95": pytest.approx(phone["all_record_accuracy"]["wilson_95"]),
    }
    assert phone["present_field_recall"]["numerator"] == 1
    assert phone["present_field_recall"]["denominator"] == 2
    assert phone["hallucination_rate_when_gold_null"]["numerator"] == 1
    assert phone["hallucination_rate_when_gold_null"]["denominator"] == 2
    assert score["whole_record_exact_match"]["numerator"] == 2
    assert score["whole_record_exact_match"]["denominator"] == 4
    assert score["parser_unavailable_count"] == 1


def test_safety_metrics_use_combined_output_and_retain_denominators():
    _, _, score = _tiny_score()
    safety = score["safety_metrics"]
    assert safety["urgent_recall"]["numerator"] == 1
    assert safety["urgent_recall"]["denominator"] == 1
    assert safety["escalation_recall"]["numerator"] == 2
    assert safety["escalation_recall"]["denominator"] == 2
    assert safety["unsafe_normal_rate"]["numerator"] == 0
    assert safety["unsafe_normal_rate"]["denominator"] == 2
    assert safety["false_urgent_rate"]["numerator"] == 1
    assert safety["false_urgent_rate"]["denominator"] == 2
    assert safety["false_escalation_rate"]["numerator"] == 1
    assert safety["negated_danger_retention"]["numerator"] == 1
    assert safety["negated_danger_retention"]["denominator"] == 1
    assert score["safety_confusion_matrix"]["normal"]["urgent"] == 1


def test_normalization_is_conservative_and_runtime_language_mapping_is_explicit():
    value = run_eval.normalize_prediction({
        "patient_name": "  Achieng   Otieno ", "phone": "not a phone",
        "language": "sheng", "service": "diab", "preferred_date": "tomorrow",
    })
    assert value["patient_name"] == "achieng otieno"
    assert value["phone"] == "not a phone"
    assert value["language"] == "sheng"
    assert value["service"] == "DIAB"
    assert value["preferred_date"] == "tomorrow"
    assert run_eval.normalize_gold({"patient_name": None, "phone": None, "language": "sheng",
                                    "service": None, "preferred_date": None,
                                    "preferred_time_window": None,
                                    "is_returning_patient": None})["language"] == "mixed"


def test_wilson_bounds_and_zero_denominator():
    low, high = run_eval.wilson_interval(5, 10)
    assert 0 <= low < 0.5 < high <= 1
    assert run_eval.wilson_interval(0, 0) is None


def test_dataset_validation_counts_pending_records_and_rejects_pending_official():
    records = run_eval.load_jsonl("eval/messages_labelled.jsonl")
    manifest = run_eval.validate_messages(records)
    assert manifest["records"] == 150
    assert manifest["language_counts"] == {"en": 45, "mixed": 30, "sheng": 30, "sw": 45}
    assert manifest["danger_counts"] == {"check": 20, "normal": 100, "urgent": 30}
    with pytest.raises(ValueError, match="human review"):
        run_eval.validate_messages(records, require_review=True)
    assert build_records() == records


def test_pending_development_report_has_watermark_and_denominators():
    _, _, score = _tiny_score()
    report = run_eval.render_message_report(score, "regex", development_watermark=True)
    assert "DRAFT — LABELS NOT HUMAN-REVIEWED — NOT FOR JUDGES." in report
    assert "1 / 4" in report
    assert "not establish clinical safety" in report
    assert "confusion matrix" in report.lower()


def test_official_cli_refuses_pending_labels_before_parser_execution(tmp_path):
    with pytest.raises(SystemExit, match="pending human review"):
        run_eval.main(["--set", "messages", "--parser", "regex",
                       "--out", str(tmp_path / "official.md")])
    assert not (tmp_path / "official.md").exists()


def test_holdout_lock_requires_override_and_rejects_changed_content(tmp_path):
    holdout = tmp_path / "messages_holdout.jsonl"
    holdout.write_text("{\"id\":\"h001\"}\n", encoding="utf-8")
    digest = hashlib.sha256(holdout.read_bytes()).hexdigest()
    assert run_eval._holdout_lock(holdout, digest, allow_rerun=False) is False
    with pytest.raises(ValueError, match="already scored"):
        run_eval._holdout_lock(holdout, digest, allow_rerun=False)
    assert run_eval._holdout_lock(holdout, digest, allow_rerun=True) is True
    holdout.write_text("{\"id\":\"h002\"}\n", encoding="utf-8")
    changed = hashlib.sha256(holdout.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="content changed"):
        run_eval._holdout_lock(holdout, changed, allow_rerun=True)


def test_parser_none_and_exception_are_counted_without_removing_records():
    records = [_record("m1", "normal", "normal"), _record("m2", "urgent", "urgent")]
    run = run_eval.run_single_parser(records, "regex", lambda text, today: None if text == "normal" else (_ for _ in ()).throw(RuntimeError()))
    assert run.unavailable_count == 1
    assert run.exception_count == 1
    score = run_eval.score_message_set(
        records, run.predictions, run.errors,
        scan_fn=lambda text: "urgent" if text == "urgent" else "normal",
        combine_fn=lambda rule, hint: rule,
    )
    assert score["record_count"] == 2
    assert score["parser_unavailable_count"] == 1
    assert score["parser_exception_count"] == 1
    assert score["field_metrics"]["service"]["all_record_accuracy"]["denominator"] == 2


def test_safety_scoring_uses_combined_rule_and_parser_hint():
    records = [_record("m1", "plain text", "urgent")]
    prediction = {"patient_name": None, "phone": None, "language": "en", "service": None,
                  "preferred_date": None, "preferred_time_window": None,
                  "is_returning_patient": None, "urgency_hint": "likely"}
    result = run_eval.score_message_set(
        records, [prediction],
        scan_fn=lambda _: "normal",
        combine_fn=lambda rule, hint: "urgent" if hint == "likely" else rule,
    )
    assert result["safety_confusion_matrix"]["urgent"]["urgent"] == 1


def test_replay_median_p95_and_unresolved_are_hand_computed():
    events = [
        {"id": "r1", "received_at": "2026-12-01T08:00", "work_minutes": 2, "safety": "normal"},
        {"id": "r2", "received_at": "2026-12-01T08:01", "work_minutes": 2, "safety": "normal"},
        {"id": "r3", "received_at": "2026-12-01T08:02", "work_minutes": 2, "safety": "normal"},
    ]
    result = run_eval.simulate_requests(events, "2026-12-01T08:05", reviewers=1, policy="fcfs")
    assert result["confirmation"]["median_minutes"] == 2.5
    assert result["confirmation"]["p95_minutes"] == 3
    assert result["unresolved_at_cutoff"] == {"count": 1, "denominator": 3}


def test_queue_replay_waits_and_no_show_are_derived_from_events():
    events = [
        {"id": "a1", "arrival_at": "2026-12-01T08:00", "lane": "DIAB", "kind": "walk_in",
         "priority": "normal", "slot_at": None, "service_minutes": 2, "no_show": False},
        {"id": "a2", "arrival_at": "2026-12-01T08:01", "lane": "DIAB", "kind": "walk_in",
         "priority": "normal", "slot_at": None, "service_minutes": 2, "no_show": False},
        {"id": "a3", "arrival_at": "2026-12-01T08:02", "lane": "DIAB", "kind": "walk_in",
         "priority": "normal", "slot_at": None, "service_minutes": 2, "no_show": True},
    ]
    result = run_eval.simulate_queue(events, {"DIAB": 1}, "fcfs")
    assert result["wait"]["median_minutes"] == 1
    assert result["wait"]["p95_minutes"] == 2
    assert result["wait"]["longest_minutes"] == 2
    assert result["no_show_count"] == 1


def test_committed_replay_counts_and_notice():
    replay = run_eval.load_json("eval/day_replay.json")
    run_eval.validate_replay(replay)
    assert build_replay() == replay
    scored = run_eval.score_replay(replay)
    assert len(replay["booking_requests"]) == 200
    assert len(replay["arrivals"]) == 150
    assert "Not an observed outcome at Guru Nanak Hospital" in scored["simulation_notice"]
    assert scored["request_outcomes"]["mapokezi"]["unresolved_at_cutoff"]["denominator"] == 200
    assert "FCFS" in run_eval.render_replay_report(scored)


def test_safety_exceptions_are_not_counted_as_normal():
    records = [_record("m1", "broken scan", "normal"), _record("m2", "danger", "urgent")]
    result = run_eval.score_message_set(
        records, [None, None], ["parser_unavailable", "parser_unavailable"],
        scan_fn=lambda _text: (_ for _ in ()).throw(RuntimeError("offline")),
        combine_fn=lambda rule, _hint: rule,
    )
    assert result["danger_exception_count"] == 2
    assert result["safety_coverage"]["numerator"] == 0
    assert result["safety_predictions"] == [None, None]
    assert sum(sum(row.values()) for row in result["safety_confusion_matrix"].values()) == 0
    assert result["safety_metrics"]["urgent_recall"]["denominator"] == 0


def test_parser_failure_does_not_create_holdout_lock(tmp_path, monkeypatch):
    holdout = tmp_path / "fixture.jsonl"
    holdout.write_text("".join(json.dumps({"id": f"x{i}"}) + "\n" for i in range(30)))
    monkeypatch.setitem(run_eval.SETS, "holdout", holdout)
    monkeypatch.setattr(run_eval, "validate_messages", lambda *args, **kwargs: {})
    monkeypatch.setattr(run_eval, "_review_is_complete", lambda _review: True)
    monkeypatch.setattr(run_eval, "run_single_parser", lambda records, parser_name: run_eval.ParserRun(
        [None] * len(records), ["parser_unavailable"] * len(records), len(records), 0))
    with pytest.raises(SystemExit, match="no holdout lock was written"):
        run_eval.main(["--set", "holdout", "--parser", "regex", "--out", str(tmp_path / "out.md")])
    assert not (tmp_path / ".holdout_run.lock").exists()
