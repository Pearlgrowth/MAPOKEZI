"""Reproducible extraction, safety-net and synthetic replay scoring.

Parser and danger modules are imported only when a real run needs them. Their
absence or failure remains visible in each denominator and in exported errors.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SETS = {
    "messages": ROOT / "eval" / "messages_labelled.jsonl",
    "holdout": ROOT / "eval" / "messages_holdout.jsonl",
    "replay": ROOT / "eval" / "day_replay.json",
}
FIELDS = ("patient_name", "phone", "language", "service", "preferred_date",
          "preferred_time_window", "is_returning_patient")
LANGUAGES = {"en", "sw", "sheng", "mixed"}
DANGERS = ("normal", "check", "urgent")
SERVICE_CODES = {"GOPD", "DIAB", "HTN", "ANC", "PAED", "DENTAL", "EYE"}
SAFETY_MAP = {"normal": "normal", "check": "check", "urgent": "urgent"}
RUNTIME_LANGUAGE_MAP = {"en": "en", "sw": "sw", "sheng": "mixed", "mixed": "mixed"}
PHONE_RE = re.compile(r"^\+254[17]\d{8}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with Path(path).open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                raise ValueError(f"{path}:{line_number}: blank JSONL line is not allowed")
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{line_number}: each JSONL row must be an object")
            rows.append(value)
    return rows


def load_json(path: str | Path) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: JSON root must be an object")
    return value


def _iso_date(value: Any, context: str) -> None:
    if value is None:
        return
    if not isinstance(value, str) or not ISO_DATE_RE.fullmatch(value):
        raise ValueError(f"{context} must be null or YYYY-MM-DD")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{context} is not a real ISO date") from exc


def _review_is_complete(review: Any) -> bool:
    if not isinstance(review, dict) or review.get("status") != "reviewed":
        return False
    reviewer = review.get("reviewer")
    reviewed_at = review.get("reviewed_at")
    if not isinstance(reviewer, str) or not reviewer.strip() or not isinstance(reviewed_at, str):
        return False
    try:
        datetime.fromisoformat(reviewed_at.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _normalized_text(text: str) -> str:
    return " ".join(text.split()).casefold()


def _slices(record: Mapping[str, Any]) -> list[str]:
    values = record.get("slices", [])
    if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
        raise ValueError(f"{record.get('id', '<unknown>')}: slices must be a string list")
    primary = record.get("slice")
    return list(dict.fromkeys(([primary] if isinstance(primary, str) else []) + values))


def validate_messages(records: Sequence[Mapping[str, Any]], *,
                      holdout_records: Sequence[Mapping[str, Any]] | None = None,
                      expected_count: int | None = 150,
                      require_review: bool = False) -> dict[str, Any]:
    if expected_count is not None and len(records) != expected_count:
        raise ValueError(f"Expected {expected_count} records; found {len(records)}")
    ids: set[str] = set()
    texts: set[str] = set()
    language_counts: Counter[str] = Counter()
    danger_counts: Counter[str] = Counter()
    allowed_top = {"id", "text", "today", "slice", "slices", "expected", "review"}
    required_expected = set(FIELDS) | {"reason_summary", "urgency_hint", "danger"}
    for i, record in enumerate(records, start=1):
        context = f"record {i}"
        if set(record) != allowed_top:
            raise ValueError(f"{context}: unexpected or missing top-level keys: {sorted(set(record) ^ allowed_top)}")
        record_id = record.get("id")
        text = record.get("text")
        if not isinstance(record_id, str) or not record_id:
            raise ValueError(f"{context}: id must be a non-empty string")
        if record_id in ids:
            raise ValueError(f"Duplicate id {record_id}")
        ids.add(record_id)
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"{record_id}: text must be non-empty")
        if not isinstance(record.get("slice"), str) or not record["slice"].strip():
            raise ValueError(f"{record_id}: slice must be a non-empty string")
        _slices(record)
        normalized = _normalized_text(text)
        if normalized in texts:
            raise ValueError(f"{record_id}: duplicate normalized text")
        texts.add(normalized)
        _iso_date(record.get("today"), f"{record_id}.today")
        expected = record.get("expected")
        if not isinstance(expected, dict) or set(expected) != required_expected:
            raise ValueError(f"{record_id}: expected must contain exactly all labelled fields")
        language = expected["language"]
        danger = expected["danger"]
        if not isinstance(language, str) or language not in LANGUAGES:
            raise ValueError(f"{record_id}: invalid language label {language!r}")
        if not isinstance(danger, str) or danger not in DANGERS:
            raise ValueError(f"{record_id}: invalid danger label {danger!r}")
        language_counts[language] += 1
        danger_counts[danger] += 1
        name_value = expected["patient_name"]
        if name_value is not None and (not isinstance(name_value, str) or not name_value.strip()):
            raise ValueError(f"{record_id}.patient_name: must be null or non-empty text")
        if expected["phone"] is not None and (
            not isinstance(expected["phone"], str) or not PHONE_RE.fullmatch(expected["phone"])
        ):
            raise ValueError(f"{record_id}.phone: expected phone must be Kenya E.164")
        service_value = expected["service"]
        if service_value is not None and (
            not isinstance(service_value, str) or service_value not in SERVICE_CODES
        ):
            raise ValueError(f"{record_id}.service: invalid service code {service_value!r}")
        _iso_date(expected["preferred_date"], f"{record_id}.preferred_date")
        if expected["language"] not in LANGUAGES:
            raise ValueError(f"{record_id}.language: invalid label")
        if expected["preferred_time_window"] not in (None, "morning", "afternoon", "evening"):
            raise ValueError(f"{record_id}.preferred_time_window: invalid label")
        if expected["is_returning_patient"] not in (None, True, False):
            raise ValueError(f"{record_id}.is_returning_patient: invalid label")
        if expected["urgency_hint"] not in ("none", "possible", "likely"):
            raise ValueError(f"{record_id}.urgency_hint: invalid label")
        if not isinstance(expected["reason_summary"], str) or not expected["reason_summary"].strip():
            raise ValueError(f"{record_id}.reason_summary must be neutral non-empty text")
        if re.search(r"\b(?:diagnos(?:e|ed|is)|take medication|you should|you must|recommend(?:ed)? treatment)\b",
                     expected["reason_summary"], re.I):
            raise ValueError(f"{record_id}.reason_summary contains advice or a diagnostic claim")
        if re.search(r"\b(?:MRN|medical record number|hospital patient id)\b", text, re.I):
            raise ValueError(f"{record_id}: unexpected hospital identifier in text")
        if require_review and not _review_is_complete(record.get("review")):
            raise ValueError(f"{record_id}: official report blocked until genuine human review is complete")
        if not require_review:
            review = record.get("review")
            if not isinstance(review, dict) or set(review) != {"status", "reviewer", "reviewed_at"}:
                raise ValueError(f"{record_id}: invalid review metadata")
            if review["status"] not in ("pending", "reviewed"):
                raise ValueError(f"{record_id}: review status must be pending or reviewed")
            if review["status"] == "pending" and (review["reviewer"] is not None or review["reviewed_at"] is not None):
                raise ValueError(f"{record_id}: pending review cannot name a reviewer or timestamp")
            if review["status"] == "reviewed" and not _review_is_complete(review):
                raise ValueError(f"{record_id}: reviewed metadata needs reviewer and ISO timestamp")
    if expected_count == 150:
        expected_languages = {"en": 45, "sw": 45, "sheng": 30, "mixed": 30}
        expected_dangers = {"normal": 100, "check": 20, "urgent": 30}
        if dict(language_counts) != expected_languages:
            raise ValueError(f"Language counts differ from required distribution: {dict(language_counts)}")
        if dict(danger_counts) != expected_dangers:
            raise ValueError(f"Safety-category counts differ from required distribution: {dict(danger_counts)}")
    if holdout_records is not None:
        overlap = texts & {_normalized_text(str(item.get("text", ""))) for item in holdout_records}
        if overlap:
            raise ValueError(f"Development and holdout sets have {len(overlap)} duplicate normalized texts")
    return {"records": len(records), "language_counts": dict(sorted(language_counts.items())),
            "danger_counts": dict(sorted(danger_counts.items()))}


def normalize_prediction(prediction: Any) -> dict[str, Any]:
    """Normalize only safe formatting differences; preserve null and invalid values."""
    if not isinstance(prediction, Mapping):
        return {field: None for field in FIELDS}
    values = {field: prediction.get(field) for field in FIELDS}
    name = values["patient_name"]
    if isinstance(name, str):
        values["patient_name"] = " ".join(name.strip().split()).casefold()
    phone = values["phone"]
    if isinstance(phone, str):
        try:
            from backend.app.phone import try_normalise_phone
            normalized_phone = try_normalise_phone(phone)
            if normalized_phone is not None and PHONE_RE.fullmatch(normalized_phone):
                values["phone"] = normalized_phone
        except (ImportError, NotImplementedError, ValueError):
            pass
    service = values["service"]
    if isinstance(service, str):
        values["service"] = service.strip().upper()
    preferred_date = values["preferred_date"]
    if isinstance(preferred_date, date):
        values["preferred_date"] = preferred_date.isoformat()
    elif isinstance(preferred_date, str) and ISO_DATE_RE.fullmatch(preferred_date):
        try:
            date.fromisoformat(preferred_date)
        except ValueError:
            pass
    language = values["language"]
    if isinstance(language, str) and language not in {"en", "sw", "mixed"}:
        values["language"] = language
    return values


def normalize_gold(expected: Mapping[str, Any]) -> dict[str, Any]:
    values = {field: expected[field] for field in FIELDS}
    if values["patient_name"] is not None:
        values["patient_name"] = " ".join(values["patient_name"].strip().split()).casefold()
    values["service"] = values["service"].upper() if isinstance(values["service"], str) else None
    if values["language"] in RUNTIME_LANGUAGE_MAP:
        values["language"] = RUNTIME_LANGUAGE_MAP[values["language"]]
    return values


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float] | None:
    if total <= 0:
        return None
    if successes < 0 or successes > total:
        raise ValueError("successes must be between zero and total")
    p = successes / total
    z2 = z * z
    denom = 1 + z2 / total
    center = (p + z2 / (2 * total)) / denom
    margin = z * math.sqrt((p * (1 - p) / total) + (z2 / (4 * total * total))) / denom
    return max(0.0, center - margin), min(1.0, center + margin)


def _ratio(successes: int, total: int) -> dict[str, Any]:
    interval = wilson_interval(successes, total)
    return {"numerator": successes, "denominator": total,
            "value": successes / total if total else None,
            "wilson_95": list(interval) if interval else None}


@dataclass
class ParserRun:
    predictions: list[dict[str, Any] | None]
    errors: list[str | None]
    unavailable_count: int
    exception_count: int


def _get_parser(parser_name: str) -> Callable[[str, date], Any]:
    from backend.app.services import parser
    if parser_name == "claude":
        return parser.parse_request
    if parser_name == "regex":
        return parser.parse_request_regex
    raise ValueError(f"unsupported parser: {parser_name}")


def run_single_parser(records: Sequence[Mapping[str, Any]], parser_name: str,
                      parser_fn: Callable[[str, date], Any] | None = None) -> ParserRun:
    if parser_fn is None:
        try:
            parser_fn = _get_parser(parser_name)
        except Exception as exc:
            unavailable = f"parser_exception:{type(exc).__name__}"
            return ParserRun([None] * len(records), [unavailable] * len(records),
                             0, len(records))
    predictions: list[dict[str, Any] | None] = []
    errors: list[str | None] = []
    unavailable = exceptions = 0
    for record in records:
        try:
            value = parser_fn(str(record["text"]), date.fromisoformat(str(record["today"])))
            if value is None:
                predictions.append(None)
                errors.append("parser_unavailable")
                unavailable += 1
            elif isinstance(value, Mapping):
                predictions.append(dict(value))
                errors.append(None)
            else:
                predictions.append(None)
                errors.append("parser_invalid_output")
                exceptions += 1
        except Exception as exc:  # failures remain in the scoring denominator
            predictions.append(None)
            errors.append(f"parser_exception:{type(exc).__name__}")
            exceptions += 1
    return ParserRun(predictions, errors, unavailable, exceptions)


def _single_field_stats(records: Sequence[Mapping[str, Any]],
                        predictions: Sequence[Mapping[str, Any] | None],
                        errors: Sequence[str | None], field: str,
                        indices: Sequence[int]) -> dict[str, Any]:
    correct = present = present_correct = null_gold = hallucinated = 0
    for index in indices:
        gold_raw = records[index]["expected"][field]
        gold = normalize_gold(records[index]["expected"])[field]
        prediction_obj = predictions[index]
        prediction = normalize_prediction(prediction_obj)[field] if prediction_obj is not None else None
        failed = errors[index] is not None
        match = not failed and prediction == gold
        correct += int(match)
        if gold_raw is None:
            null_gold += 1
            hallucinated += int(not failed and prediction is not None)
        else:
            present += 1
            present_correct += int(match)
    return {"all_record_accuracy": _ratio(correct, len(indices)), "correct": correct,
            "present_field_recall": _ratio(present_correct, present),
            "hallucination_rate_when_gold_null": _ratio(hallucinated, null_gold),
            "gold_present": present, "gold_null": null_gold}


def _confidence_for(prediction: Mapping[str, Any] | None, field: str) -> float | None:
    if not isinstance(prediction, Mapping):
        return None
    confidence = prediction.get("field_confidence")
    value = confidence.get(field) if isinstance(confidence, Mapping) else None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if 0 <= number <= 1 else None


def _danger_functions(scan_fn: Callable[[str], str] | None,
                      combine_fn: Callable[[str, str | None], str] | None):
    if scan_fn is None or combine_fn is None:
        try:
            from backend.app.services import danger
            scan_fn = scan_fn or danger.scan
            combine_fn = combine_fn or danger.combine
        except Exception as exc:
            message = f"danger module unavailable: {type(exc).__name__}"

            def unavailable_scan(_text: str) -> str:
                raise RuntimeError(message)

            def unavailable_combine(_rule: str, _hint: str | None) -> str:
                raise RuntimeError(message)

            scan_fn = scan_fn or unavailable_scan
            combine_fn = combine_fn or unavailable_combine
    return scan_fn, combine_fn


def score_message_set(records: Sequence[Mapping[str, Any]],
                      predictions: Sequence[Mapping[str, Any] | None],
                      parser_errors: Sequence[str | None] | None = None,
                      scan_fn: Callable[[str], str] | None = None,
                      combine_fn: Callable[[str, str | None], str] | None = None) -> dict[str, Any]:
    if len(records) != len(predictions):
        raise ValueError("predictions must align one-to-one with records")
    errors = list(parser_errors) if parser_errors is not None else [
        "parser_unavailable" if prediction is None else None for prediction in predictions
    ]
    if len(errors) != len(records):
        raise ValueError("parser_errors must align one-to-one with records")
    fields: dict[str, Any] = {}
    all_indices = list(range(len(records)))
    for field in FIELDS:
        by_language: dict[str, Any] = {}
        for language in sorted({record["expected"]["language"] for record in records}):
            indices = [i for i, record in enumerate(records) if record["expected"]["language"] == language]
            by_language[language] = _single_field_stats(records, predictions, errors, field, indices)
        slices = sorted({item for record in records for item in _slices(record)})
        by_slice = {slice_name: _single_field_stats(
            records, predictions, errors, field,
            [i for i, record in enumerate(records) if slice_name in _slices(record)],
        ) for slice_name in slices}
        overall = _single_field_stats(records, predictions, errors, field, all_indices)
        high_confidence_total = high_confidence_errors = 0
        for i, record in enumerate(records):
            confidence = _confidence_for(predictions[i], field)
            if confidence is not None and confidence >= 0.90:
                high_confidence_total += 1
                if errors[i] is not None or normalize_prediction(predictions[i])[field] != normalize_gold(record["expected"])[field]:
                    high_confidence_errors += 1
        overall["by_language"] = by_language
        overall["by_slice"] = by_slice
        overall["high_confidence_error_rate_ge_0_90"] = _ratio(high_confidence_errors, high_confidence_total)
        fields[field] = overall

    exact_count = 0
    normalized_preds: list[dict[str, Any] | None] = []
    for i, record in enumerate(records):
        prediction = normalize_prediction(predictions[i]) if predictions[i] is not None else None
        normalized_preds.append(prediction)
        exact_count += int(errors[i] is None and prediction == normalize_gold(record["expected"]))

    scan_fn, combine_fn = _danger_functions(scan_fn, combine_fn)
    matrix = {gold: {predicted: 0 for predicted in DANGERS} for gold in DANGERS}
    safety_predictions: list[str | None] = []
    safety_errors: list[str | None] = []
    for i, record in enumerate(records):
        try:
            rule_level = scan_fn(str(record["text"]))
            if rule_level not in DANGERS:
                raise ValueError(f"invalid danger scan result: {rule_level!r}")
            urgency = None
            if predictions[i] is not None:
                candidate = predictions[i].get("urgency_hint")
                if candidate in ("none", "possible", "likely"):
                    urgency = candidate
            final_level = combine_fn(rule_level, urgency)
            if final_level not in DANGERS:
                raise ValueError(f"invalid combined danger result: {final_level!r}")
            safety_predictions.append(final_level)
            safety_errors.append(None)
        except Exception as exc:
            # Missing safety output is not a normal prediction and is excluded
            # from accuracy denominators; the failure remains visible.
            safety_predictions.append(None)
            safety_errors.append(f"danger_exception:{type(exc).__name__}")
        if safety_predictions[-1] is not None:
            matrix[record["expected"]["danger"]][safety_predictions[-1]] += 1

    urgent_total = sum(matrix["urgent"].values())
    escalation_total = sum(matrix["urgent"].values()) + sum(matrix["check"].values())
    normal_total = sum(matrix["normal"].values())
    urgent_recall = matrix["urgent"]["urgent"]
    escalation_recall = sum(matrix[g][p] for g in ("urgent", "check") for p in ("urgent", "check"))
    unsafe_normal = sum(matrix[g]["normal"] for g in ("urgent", "check"))
    false_urgent = matrix["normal"]["urgent"]
    false_escalation = matrix["normal"]["urgent"] + matrix["normal"]["check"]
    negated_indices = [i for i, record in enumerate(records) if "negated_danger" in _slices(record)]
    valid_safety = len(records) - sum(error is not None for error in safety_errors)
    valid_negated = [i for i in negated_indices if safety_predictions[i] is not None]
    negated_retained = sum(safety_predictions[i] == "check" for i in valid_negated)
    return {
        "record_count": len(records),
        "parser_unavailable_count": sum(error == "parser_unavailable" for error in errors),
        "parser_exception_count": sum(error is not None and error != "parser_unavailable" for error in errors),
        "danger_exception_count": sum(error is not None for error in safety_errors),
        "safety_coverage": _ratio(valid_safety, len(records)),
        "field_metrics": fields,
        "whole_record_exact_match": _ratio(exact_count, len(records)),
        "safety_exact_match": _ratio(sum(matrix[g][g] for g in DANGERS), valid_safety),
        "safety_confusion_matrix": matrix,
        "safety_metrics": {
            "urgent_recall": _ratio(urgent_recall, urgent_total),
            "escalation_recall": _ratio(escalation_recall, escalation_total),
            "unsafe_normal_rate": _ratio(unsafe_normal, escalation_total),
            "false_urgent_rate": _ratio(false_urgent, normal_total),
            "false_escalation_rate": _ratio(false_escalation, normal_total),
            "negated_danger_retention": _ratio(negated_retained, len(valid_negated)),
            "negated_danger_cases": len(negated_indices),
        },
        "normalized_predictions": normalized_preds,
        "safety_predictions": safety_predictions,
        "parser_errors": errors,
        "safety_errors": safety_errors,
    }


def percentile(values: Sequence[float], percentile_value: float) -> float | None:
    from eval.replay_sim import percentile as implementation
    return implementation(values, percentile_value)


def simulate_requests(events: Sequence[Mapping[str, Any]], cutoff: str, reviewers: int,
                      policy: str) -> dict[str, Any]:
    from eval.replay_sim import simulate_requests as implementation
    return implementation(events, cutoff, reviewers, policy)


def simulate_queue(events: Sequence[Mapping[str, Any]], counters_by_lane: Mapping[str, int],
                   policy: str, *, walk_in_every_nth_call: int = 3,
                   booked_grace_minutes: int = 15,
                   no_show_call_minutes: int = 3) -> dict[str, Any]:
    from eval.replay_sim import simulate_queue as implementation
    return implementation(events, counters_by_lane, policy,
                          walk_in_every_nth_call=walk_in_every_nth_call,
                          booked_grace_minutes=booked_grace_minutes,
                          no_show_call_minutes=no_show_call_minutes)


def validate_replay(replay: Mapping[str, Any]) -> None:
    if set(replay) != {"schema_version", "seed", "date", "timezone", "workload",
                       "staffing", "observation_cutoff", "queue_rules", "booking_requests",
                       "arrivals", "limitations", "simulation_notice", "simulated_outcomes"}:
        raise ValueError("Replay has unexpected or missing top-level keys")
    if replay["schema_version"] != 1 or len(replay["booking_requests"]) != 200 or len(replay["arrivals"]) != 150:
        raise ValueError("Replay must be schema 1 with exactly 200 requests and 150 arrivals")
    for key, events in (("booking_requests", replay["booking_requests"]), ("arrivals", replay["arrivals"])):
        ids = [event.get("id") for event in events]
        if len(ids) != len(set(ids)) or any(not isinstance(event, dict) for event in events):
            raise ValueError(f"Replay {key} must have unique event IDs")
    if replay["workload"].get("seed") != replay["seed"]:
        raise ValueError("Replay workload seed must match the top-level seed")
    request_safety = Counter(str(event.get("safety")) for event in replay["booking_requests"])
    if dict(request_safety) != {"normal": 130, "check": 40, "urgent": 30}:
        raise ValueError("Replay request safety mix is invalid")
    arrival_kind = Counter(str(event.get("kind")) for event in replay["arrivals"])
    relations = Counter(str(event.get("arrival_relation")) for event in replay["arrivals"]
                        if event.get("kind") == "booked")
    long_walkins = sum("long_wait_walk_in" in event.get("slices", [])
                       for event in replay["arrivals"])
    if dict(arrival_kind) != {"booked": 105, "walk_in": 45}:
        raise ValueError("Replay booked/walk-in mix is invalid")
    if dict(relations) != {"early_booked": 20, "on_time_booked": 60, "late_booked": 25}:
        raise ValueError("Replay booking-time relations are invalid")
    if long_walkins < 1:
        raise ValueError("Replay must include an explicit long-wait walk-in slice")


def score_replay(replay: Mapping[str, Any]) -> dict[str, Any]:
    validate_replay(replay)
    from eval.replay_sim import derive_outcomes

    assumptions = {"workload": replay["workload"], "staffing": replay["staffing"],
                   "queue_rules": replay["queue_rules"], "cutoff": replay["observation_cutoff"]}
    generated = derive_outcomes(replay)
    if generated != replay["simulated_outcomes"]:
        raise ValueError("Stored replay outcomes do not match the deterministic simulation inputs")
    return {"simulation_notice": replay["simulation_notice"],
            "assumptions": assumptions, **generated}


def _pct(value: Any) -> str:
    return "n/a" if value is None else f"{100 * value:.1f}%"


def render_message_report(result: Mapping[str, Any], parser_name: str,
                          *, development_watermark: bool = False,
                          set_name: str = "messages", rerun: bool = False) -> str:
    parts = [f"# Evaluation report: {set_name} / {parser_name}", ""]
    if development_watermark:
        parts += ["> DRAFT — LABELS NOT HUMAN-REVIEWED — NOT FOR JUDGES.", ""]
    if rerun:
        parts += ["> HOLDOUT RERUN — explicit override recorded.", ""]
    parts += [f"Synthetic message records: **{result['record_count']}**.",
              f"Parser unavailable: **{result['parser_unavailable_count']} / {result['record_count']}**; parser exceptions/invalid output: **{result['parser_exception_count']} / {result['record_count']}**.",
              "Language comparison mapping: gold `sheng` → runtime `mixed`; source labels remain unchanged.",
              "Reason summaries are not exact-matched; review them semantically for unsupported facts or advice.", "",
              "## Extraction", "",
              "All-record accuracy includes gold nulls. Present recall uses records whose gold field is populated. Hallucination rate uses gold-null records. Parser failures stay in every all-record denominator and count incorrect.", "",
              "| Field | All-record correct / N | Accuracy (Wilson 95% CI) | Present recall correct / N | Hallucination count / null gold | High-confidence errors / N (confidence ≥ 0.90) |",
              "|---|---:|---:|---:|---:|---:|"]
    for field, metric in result["field_metrics"].items():
        accuracy = metric["all_record_accuracy"]
        recall = metric["present_field_recall"]
        hallucination = metric["hallucination_rate_when_gold_null"]
        high = metric["high_confidence_error_rate_ge_0_90"]
        ci = accuracy["wilson_95"]
        ci_text = "n/a" if ci is None else f"[{_pct(ci[0])}, {_pct(ci[1])}]"
        parts.append(f"| `{field}` | {accuracy['numerator']} / {accuracy['denominator']} | {_pct(accuracy['value'])} {ci_text} | {recall['numerator']} / {recall['denominator']} ({_pct(recall['value'])}) | {hallucination['numerator']} / {hallucination['denominator']} ({_pct(hallucination['value'])}) | {high['numerator']} / {high['denominator']} ({_pct(high['value'])}) |")
    exact = result["whole_record_exact_match"]
    safety_exact = result["safety_exact_match"]
    parts += ["", f"Whole-record exact match: **{exact['numerator']} / {exact['denominator']} ({_pct(exact['value'])})**.",
              f"Safety exact match (separate from extraction): **{safety_exact['numerator']} / {safety_exact['denominator']} ({_pct(safety_exact['value'])})**.",
              "", "### Per-language and difficult-slice accuracy", "",
              "Each cell is correct / denominator across all records in that group; null gold values are included.", ""]
    for field, metric in result["field_metrics"].items():
        parts.append(f"**{field} — language**")
        parts.append("| Label | Correct / N | Accuracy |")
        parts.append("|---|---:|---:|")
        for label, stats in metric["by_language"].items():
            score = stats["all_record_accuracy"]
            parts.append(f"| {label} | {score['numerator']} / {score['denominator']} | {_pct(score['value'])} |")
        parts.append("")
        parts.append(f"**{field} — slice**")
        parts.append("| Slice | Correct / N | Accuracy |")
        parts.append("|---|---:|---:|")
        for label, stats in metric["by_slice"].items():
            score = stats["all_record_accuracy"]
            parts.append(f"| {label} | {score['numerator']} / {score['denominator']} | {_pct(score['value'])} |")
        parts.append("")
    safety = result["safety_metrics"]
    parts += ["## Combined safety routing", "",
              "Scored output is `danger.scan(text)` combined with the parser urgency hint using `danger.combine`. These routing labels are not validated clinical triage categories.", "",
              "| Measure | Numerator / denominator | Rate (Wilson 95% CI) |",
              "|---|---:|---:|"]
    for key in ("urgent_recall", "escalation_recall", "unsafe_normal_rate",
                "false_urgent_rate", "false_escalation_rate", "negated_danger_retention"):
        item = safety[key]
        ci = item["wilson_95"]
        ci_text = "n/a" if ci is None else f"[{_pct(ci[0])}, {_pct(ci[1])}]"
        parts.append(f"| {key.replace('_', ' ')} | {item['numerator']} / {item['denominator']} | {_pct(item['value'])} {ci_text} |")
    parts += ["", "### Confusion matrix (gold rows × predicted columns)", "",
              "| Gold \\ predicted | normal | check | urgent |", "|---|---:|---:|---:|"]
    for gold in DANGERS:
        parts.append(f"| {gold} | " + " | ".join(str(result["safety_confusion_matrix"][gold][p]) for p in DANGERS) + " |")
    parts += ["", f"Safety coverage: **{result['safety_coverage']['numerator']} / {result['safety_coverage']['denominator']}**; danger-stage exceptions: **{result['danger_exception_count']}**. Failed safety stages are excluded from the confusion matrix and safety accuracy denominators, and are never counted as normal.",
              "", "## Limitations", "",
              "Fictional, team-authored examples are a small development sample. Rates and Wilson intervals describe only this sample; they do not establish clinical safety, real-world accuracy, fairness, time saved, or hospital impact.",
              "Reason summaries need semantic human review. Gold language labels are richer than the current runtime enum for Sheng. A `check` or `urgent` result routes a message for staff inspection; it is not a diagnosis or triage recommendation.", ""]
    return "\n".join(parts)


def render_replay_report(result: Mapping[str, Any]) -> str:
    parts = ["# Deterministic day replay", "", f"> {result['simulation_notice']}", "",
             "The baseline and Mapokezi outcomes use the same synthetic requests, arrivals, service durations, staffing counts, and observation cutoff. The baseline is FCFS; it does not represent measured paper workflow or a hospital loss rate.", ""]
    for kind, title in (("request_outcomes", "Request handling"), ("queue_outcomes", "Check-in queue")):
        parts += [f"## {title}", ""]
        base = result[kind]["baseline_fcfs"]
        mapokezi = result[kind]["mapokezi"]
        if kind == "request_outcomes":
            parts += ["| Measure | FCFS baseline | Mapokezi policy |", "|---|---:|---:|"]
            for name, label in (("confirmation", "Time to confirmation, minutes"),
                                ("urgent_time_to_human_review", "Urgent time to human review, minutes"),
                                ("check_time_to_human_review", "Check time to human review, minutes")):
                for metric in ("median_minutes", "p95_minutes"):
                    if name == "confirmation":
                        base_n = f"N={base[name]['count']}"
                        map_n = f"N={mapokezi[name]['count']}"
                    else:
                        base_n = (f"reviewed={base[name]['count']}, "
                                  f"eligible={base[name]['case_denominator']}, "
                                  f"not reviewed={base[name]['not_reviewed_at_cutoff']}")
                        map_n = (f"reviewed={mapokezi[name]['count']}, "
                                 f"eligible={mapokezi[name]['case_denominator']}, "
                                 f"not reviewed={mapokezi[name]['not_reviewed_at_cutoff']}")
                    parts.append(f"| {label} — {metric.replace('_minutes', '')} | {base[name][metric]} ({base_n}) | {mapokezi[name][metric]} ({map_n}) |")
            for field, label in (("unresolved_at_cutoff", "Unresolved at observation cutoff"),
                                 ("amber_sla_breaches", "Amber SLA breaches (>60 min and <120 min)"),
                                 ("red_sla_breaches", "Red SLA breaches (≥120 min)")):
                parts.append(f"| {label} | {base[field]['count']} / {base[field]['denominator']} | {mapokezi[field]['count']} / {mapokezi[field]['denominator']} |")
        else:
            parts += ["| Measure | FCFS baseline | Mapokezi policy |", "|---|---:|---:|"]
            for name, label in (("wait", "All-patient wait"), ("walk_in_wait", "Walk-in wait"),
                                ("urgent_time_to_call", "Urgent time to call")):
                for metric in ("median_minutes", "p95_minutes", "longest_minutes"):
                    parts.append(f"| {label} — {metric.replace('_minutes', '')} | {base[name][metric]} (N={base[name]['count']}) | {mapokezi[name][metric]} (N={mapokezi[name]['count']}) |")
            parts.append(f"| Booked called within 15 min of slot | {base['booked_called_within_15m_of_slot']['count']} / {base['booked_called_within_15m_of_slot']['denominator']} | {mapokezi['booked_called_within_15m_of_slot']['count']} / {mapokezi['booked_called_within_15m_of_slot']['denominator']} |")
            parts.append(f"| No-show count | {base['no_show_count']} | {mapokezi['no_show_count']} |")
            parts += ["", "### By lane and patient kind", ""]
            for lane in mapokezi["by_lane"]:
                for kind_name in ("booked", "walk_in"):
                    b = base["by_lane"][lane][kind_name]
                    m = mapokezi["by_lane"][lane][kind_name]
                    parts.append(f"- {lane} {kind_name}: FCFS median/P95/longest {b['median_minutes']}/{b['p95_minutes']}/{b['longest_minutes']} (N={b['count']}); Mapokezi {m['median_minutes']}/{m['p95_minutes']}/{m['longest_minutes']} (N={m['count']}).")
        parts.append("")
    parts += ["## Assumptions and limitations", "",
              f"- Seed: `{result['assumptions']['workload']['seed']}`; local timezone: `{result['assumptions']['workload']['timezone']}`.",
              f"- Staffing: {result['assumptions']['staffing']['booking_reviewers']} booking reviewers; queue counters `{result['assumptions']['staffing']['queue_counters']}`.",
              "- Request service times are synthetic staff-work durations. Every resolved request assumes staff complete review and confirmation; no auto-booking, calls, escalation, or SMS is simulated.",
              "- Late-booked patients use the documented arrival-order fallback after urgency, staff priority, and in-window bookings. Walk-ins receive every configured Nth anti-starvation call.",
              "- No-show events consume the configured simulated call time and do not represent observed clinic behavior.",
              "- This simulation tests ownership and queue logic. It does not establish time savings, a paper-request loss rate, fairness, or hospital impact.", ""]
    return "\n".join(parts)


def _run_provenance(dataset: Path, parser_name: str) -> dict[str, Any]:
    model_id = "deterministic-regex-baseline"
    prompt_hash = hashlib.sha256(b"regex-baseline-v1").hexdigest()
    if parser_name == "claude":
        try:
            from backend.app.config import get_settings
            from backend.app.services.parser import prompt_sha256
            model_id = get_settings().anthropic_model
            prompt_hash = prompt_sha256()
        except Exception:
            model_id = "unavailable"
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                                capture_output=True, text=True, timeout=2).stdout.strip()
    except Exception:
        commit = None
    return {"dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
            "model_id": model_id, "prompt_sha256": prompt_hash,
            "code_commit": commit, "utc_run_timestamp": datetime.now(timezone.utc).isoformat()}


def export_errors(path: str | Path, records: Sequence[Mapping[str, Any]],
                  score: Mapping[str, Any], predictions: Sequence[Mapping[str, Any] | None]) -> None:
    with Path(path).open("w", encoding="utf-8") as handle:
        for index, record in enumerate(records):
            errors: list[str] = []
            if score["parser_errors"][index]:
                errors.append(str(score["parser_errors"][index]))
            predicted = score["normalized_predictions"][index]
            expected = normalize_gold(record["expected"])
            if predicted is None:
                if not errors:
                    errors.append("parser_unavailable")
            elif predicted != expected:
                errors.extend(f"field_mismatch:{field}" for field in FIELDS if predicted[field] != expected[field])
            if score["safety_predictions"][index] != record["expected"]["danger"]:
                errors.append("safety_mismatch")
            if score["safety_errors"][index]:
                errors.append(str(score["safety_errors"][index]))
            if not errors:
                continue
            row = {"id": record["id"], "text": record["text"], "slice": record["slice"],
                   "slices": _slices(record), "expected": record["expected"],
                   "predicted": predictions[index], "confidence": (
                       predictions[index].get("field_confidence", predictions[index].get("confidence"))
                       if predictions[index] else None), "error_type": errors,
                   "safety_predicted": score["safety_predictions"][index]}
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _holdout_lock(path: Path, dataset_hash: str, allow_rerun: bool) -> bool:
    lock_path = path.parent / ".holdout_run.lock"
    if lock_path.exists():
        previous = json.loads(lock_path.read_text(encoding="utf-8"))
        if previous.get("dataset_sha256") != dataset_hash:
            raise ValueError("Holdout content changed after its first run; refusing to score a modified holdout.")
        if not allow_rerun:
            raise ValueError("Holdout was already scored; pass --allow-holdout-rerun to mark an explicit rerun.")
        rerun = True
    else:
        rerun = False
    lock = {"dataset_sha256": dataset_hash,
            "first_run_at": json.loads(lock_path.read_text(encoding="utf-8")).get("first_run_at")
            if rerun else datetime.now(timezone.utc).isoformat(),
            "last_run_at": datetime.now(timezone.utc).isoformat(),
            "rerun": rerun}
    lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    return rerun


def _holdout_rerun_state(path: Path, dataset_hash: str, allow_rerun: bool) -> bool:
    """Validate lock state without consuming the first run."""
    lock_path = path.parent / ".holdout_run.lock"
    if not lock_path.exists():
        return False
    previous = json.loads(lock_path.read_text(encoding="utf-8"))
    if previous.get("dataset_sha256") != dataset_hash:
        raise ValueError("Holdout content changed after its first run; refusing to score a modified holdout.")
    if not allow_rerun:
        raise ValueError("Holdout was already scored; pass --allow-holdout-rerun to mark an explicit rerun.")
    return True


def main(argv: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--set", choices=SETS, required=True)
    ap.add_argument("--parser", choices=("claude", "regex", "both"), default="both")
    ap.add_argument("--out", default=str(ROOT / "reports" / "accuracy.md"))
    ap.add_argument("--append", action="store_true")
    ap.add_argument("--allow-unreviewed", action="store_true",
                    help="development-only report, always visibly watermarked")
    ap.add_argument("--allow-holdout-rerun", action="store_true",
                    help="explicitly rerun the unchanged holdout and mark the report")
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.set == "replay":
        replay = load_json(SETS["replay"])
        result = score_replay(replay)
        report = render_replay_report(result)
    else:
        path = SETS[args.set]
        if not path.exists():
            raise SystemExit(f"Evaluation set is missing: {path}")
        records = load_jsonl(path)
        if args.set == "messages":
            other_set = load_jsonl(SETS["holdout"]) if SETS["holdout"].exists() else None
            expected_count = 150
        else:
            other_set = load_jsonl(SETS["messages"]) if SETS["messages"].exists() else None
            expected_count = 30
        validate_messages(records, holdout_records=other_set, expected_count=expected_count)
        pending = [row["id"] for row in records if not _review_is_complete(row.get("review"))]
        if args.set == "holdout" and pending:
            raise SystemExit(f"Holdout run blocked: {len(pending)} labels require genuine human review.")
        if pending and not args.allow_unreviewed:
            raise SystemExit(f"Official report blocked: {len(pending)} labels are pending human review. "
                             "Use --allow-unreviewed for a watermarked development report.")
        rerun = False
        holdout_hash = hashlib.sha256(path.read_bytes()).hexdigest() if args.set == "holdout" else None
        if args.set == "holdout":
            rerun = _holdout_rerun_state(path, holdout_hash, args.allow_holdout_rerun)
        parser_names = ("regex", "claude") if args.parser == "both" else (args.parser,)
        reports: list[str] = []
        for parser_name in parser_names:
            run = run_single_parser(records, parser_name)
            if args.set == "holdout" and any(error is not None for error in run.errors):
                raise SystemExit(f"Holdout run blocked: {parser_name} parser had errors; no holdout lock was written.")
            result = score_message_set(records, run.predictions, run.errors)
            if result["danger_exception_count"] and not pending:
                raise SystemExit(f"Official run blocked: safety stage failed on {result['danger_exception_count']} records.")
            error_path = out.parent / f"{args.set}_{parser_name}_errors.jsonl"
            export_errors(error_path, records, result, run.predictions)
            message_report = render_message_report(
                result, parser_name, development_watermark=bool(pending),
                set_name=args.set, rerun=rerun,
            )
            provenance = _run_provenance(path, parser_name)
            message_report += "\n## Run provenance\n\n" + "\n".join(
                f"- {key}: `{value if value is not None else 'unavailable'}`"
                for key, value in provenance.items()) + "\n"
            reports.append(message_report)
        report = "\n\n---\n\n".join(reports)
    if args.append and out.exists():
        out.write_text(out.read_text(encoding="utf-8").rstrip() + "\n\n---\n\n" + report,
                       encoding="utf-8")
    else:
        out.write_text(report, encoding="utf-8")
    if args.set == "holdout" and holdout_hash is not None:
        _holdout_lock(SETS["holdout"], holdout_hash, args.allow_holdout_rerun)
    print(f"Wrote evaluation report: {out}")


if __name__ == "__main__":
    main()
