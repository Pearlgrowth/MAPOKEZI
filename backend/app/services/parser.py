"""Booking-request parsers. Owner: Evans. Spec: README 14.2-14.4.

parse_request(text, today)        Claude parser. Dict matching schemas.ParsedFields, or None
                                  when Claude is disabled, unreachable, refuses, or returns
                                  something invalid. None means: status needs_manual, staff
                                  fill the form. The desk never waits on the internet.
parse_request_regex(text, today)  Offline regex baseline, for eval/run_eval.py comparison.

Privacy rules (README 14.1 / 15):
  * Claude receives ONLY the message text and today's date. Never database records.
  * Message text is never logged.
Claude drafts; staff confirm. Nothing here books, replies or calls anyone.
"""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

import anthropic
from anthropic.types import ToolParam
from pydantic import ValidationError

from backend.app.config import get_settings
from backend.app.schemas import ParsedFields

log = logging.getLogger(__name__)

CLINICS = ["GOPD", "DIAB", "HTN", "ANC", "PAED", "DENTAL", "EYE"]
TOOL_NAME = "record_booking_request"
SYSTEM = (Path(__file__).resolve().parent.parent / "prompts" / "parse_request.md").read_text(encoding="utf-8")
TIMEOUT_SECONDS = 15.0  # a receptionist is waiting; fall back to manual entry quickly
MAX_RETRIES = 1

TOOL: ToolParam = {
    "name": TOOL_NAME,
    "description": "Record the structured fields of a hospital booking request.",
    "input_schema": {
        "type": "object",
        "properties": {
            "patient_name": {"type": ["string", "null"]},
            "phone": {"type": ["string", "null"], "description": "E.164, e.g. +254712345678"},
            "language": {"type": "string", "enum": ["en", "sw", "mixed"]},
            "service": {"type": ["string", "null"], "enum": [*CLINICS, None]},
            "preferred_date": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
            "preferred_time_window": {"type": ["string", "null"], "enum": ["morning", "afternoon", "evening", None]},
            "is_returning_patient": {"type": ["boolean", "null"]},
            "reason_summary": {"type": "string", "description": "Max 12 words. No diagnosis."},
            "urgency_hint": {"type": "string", "enum": ["none", "possible", "likely"]},
            "field_confidence": {"type": "object", "additionalProperties": {"type": "number"}},
            "missing_fields": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["language", "reason_summary", "urgency_hint", "field_confidence", "missing_fields"],
    },
}


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

_PHONE_IN_TEXT = re.compile(r"(?<![\d+])(?:\+?\s?254[\s-]*|0)([17]\d{2})[\s-]*(\d{3})[\s-]*(\d{3})(?!\d)")
_E164 = re.compile(r"^\+254[17]\d{8}$")


def find_phone(text: str) -> str | None:
    """First Kenyan mobile number in free text, as E.164."""
    m = _PHONE_IN_TEXT.search(text)
    return f"+254{m.group(1)}{m.group(2)}{m.group(3)}" if m else None


def _clean(fields: dict[str, Any]) -> dict[str, Any] | None:
    """Validate and tidy model output. None if it can't be trusted (-> manual entry)."""
    try:
        parsed = ParsedFields.model_validate(fields)
    except ValidationError:
        return None
    out = parsed.model_dump()
    missing = set(out["missing_fields"])
    # Phone: must be Kenyan E.164, else re-read from the model's string or drop it.
    if out["phone"] is not None and not _E164.match(out["phone"]):
        out["phone"] = find_phone(out["phone"])
    # Service: one of our clinic codes only.
    if out["service"] is not None:
        code = str(out["service"]).strip().upper()
        out["service"] = code if code in CLINICS else None
    # Date: real ISO date or nothing.
    if out["preferred_date"] is not None:
        try:
            out["preferred_date"] = date.fromisoformat(out["preferred_date"]).isoformat()
        except ValueError:
            out["preferred_date"] = None
    for key in ("patient_name", "phone", "service", "preferred_date"):
        if out[key] is None:
            missing.add(key)
            out["field_confidence"].pop(key, None)
    out["field_confidence"] = {k: min(1.0, max(0.0, float(v))) for k, v in out["field_confidence"].items()}
    out["missing_fields"] = sorted(missing)
    out["reason_summary"] = " ".join(out["reason_summary"].split()[:12])
    return out


# ---------------------------------------------------------------------------
# Claude parser
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _client() -> anthropic.Anthropic:
    key = get_settings().anthropic_api_key or None  # None: SDK falls back to env / `ant auth` profile
    return anthropic.Anthropic(api_key=key, timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES)


def parse_request(text: str, today: date) -> dict[str, Any] | None:
    """Parsed fields, or None (caller sets status needs_manual and staff type it in)."""
    settings = get_settings()
    if not settings.claude_enabled or not text.strip():
        return None
    try:
        msg = _client().messages.create(
            model=settings.anthropic_model,
            max_tokens=1024,
            system=SYSTEM,
            tools=[TOOL],
            tool_choice={"type": "tool", "name": TOOL_NAME},
            messages=[{
                "role": "user",
                "content": f"Today is {today.isoformat()} ({today:%A}).\n\nMessage:\n{text}",
            }],
        )
    except anthropic.APIConnectionError:  # offline, DNS, timeout
        log.warning("parser: Claude unreachable; manual entry")
        return None
    except anthropic.RateLimitError:
        log.warning("parser: Claude rate-limited; manual entry")
        return None
    except anthropic.APIStatusError as exc:
        log.warning("parser: Claude API error %s (request %s); manual entry", exc.status_code, exc.request_id)
        return None
    except anthropic.AnthropicError as exc:  # missing credentials and other SDK errors
        log.warning("parser: Claude unavailable (%s); manual entry", type(exc).__name__)
        return None

    if msg.stop_reason == "refusal":
        log.warning("parser: Claude declined (request %s); manual entry", msg._request_id)
        return None
    block = next((b for b in msg.content if b.type == "tool_use" and b.name == TOOL_NAME), None)
    if block is None or not isinstance(block.input, dict):
        return None
    return _clean(dict(block.input))


# ---------------------------------------------------------------------------
# Regex baseline (offline). Deliberately simple: it is the comparison point.
# ---------------------------------------------------------------------------

_SERVICE_WORDS: list[tuple[str, tuple[str, ...]]] = [
    ("DIAB", ("diabetes", "diabetic", "sukari", "kisukari")),
    ("HTN", ("blood pressure", "pressure", "presha", "hypertension", "shinikizo", "bp")),
    ("ANC", ("antenatal", "anc", "wajawazito", "kina mama", "mimba", "pregnant", "pregnancy", "prenatal")),
    ("PAED", ("paediatric", "pediatric", "children", "child", "watoto", "mtoto", "baby")),
    ("DENTAL", ("dental", "dentist", "meno", "teeth", "tooth")),
    ("EYE", ("eye", "eyes", "macho", "optical", "vision")),
    ("GOPD", ("general outpatient", "gopd", "general", "kawaida", "outpatient")),
]
_WEEKDAYS = {
    "monday": 0, "jumatatu": 0, "tuesday": 1, "jumanne": 1, "wednesday": 2, "jumatano": 2,
    "thursday": 3, "alhamisi": 3, "friday": 4, "ijumaa": 4, "saturday": 5, "jumamosi": 5,
    "sunday": 6, "jumapili": 6,
}  # fmt: skip
_MONTHS = {
    "jan": 1, "januari": 1, "january": 1, "feb": 2, "februari": 2, "february": 2, "mar": 3, "machi": 3,
    "march": 3, "apr": 4, "aprili": 4, "april": 4, "may": 5, "mei": 5, "jun": 6, "juni": 6, "june": 6,
    "jul": 7, "julai": 7, "july": 7, "aug": 8, "agosti": 8, "august": 8, "sep": 9, "sept": 9,
    "septemba": 9, "september": 9, "oct": 10, "oktoba": 10, "october": 10, "nov": 11, "novemba": 11,
    "november": 11, "dec": 12, "desemba": 12, "disemba": 12, "december": 12,
}  # fmt: skip
_MONTH_RE = "|".join(sorted(_MONTHS, key=len, reverse=True))
_DAY_MONTH = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH_RE})\b\.?(?:\s+(\d{{4}}))?", re.I)
_MONTH_DAY = re.compile(rf"\b({_MONTH_RE})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}}))?", re.I)
_NUMERIC_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
_SW_WORDS = {
    "habari", "naomba", "nataka", "miadi", "ya", "wa", "na", "ni", "jina", "langu", "namba", "yangu",
    "kesho", "leo", "asubuhi", "mchana", "jioni", "kliniki", "daktari", "tafadhali", "sasa", "hii",
    "mimi", "nina", "sina", "hakuna", "kuja", "nimewahi", "mara", "kwanza", "tarehe", "wakati",
    "wowote", "nafasi", "ikipatikana", "ijayo", "yuko", "sawa", "kwa", "kama", "sijui", "nipee",
    "niko", "hapa", "baadaye", "naitwa", "staff", "aangalie", "ujumbe", "huu", "mtoto", "mama",
}  # fmt: skip
_EN_WORDS = {
    "hi", "hello", "could", "can", "i", "book", "the", "for", "in", "my", "name", "is", "number",
    "please", "appointment", "clinic", "morning", "afternoon", "evening", "tomorrow", "today",
    "next", "new", "patient", "been", "here", "before", "need", "want", "am", "a", "an", "and",
    "this", "coming", "would", "like", "help", "me", "get", "at", "on", "not", "sure", "whether",
    "slot", "visit", "check", "now", "have", "with", "of", "to",
}  # fmt: skip
_NAME_STOP = {
    "a", "an", "the", "new", "not", "here", "having", "bleeding", "sure", "also", "fine", "ok",
    "nitatuma", "nitatoa", "baadaye", "mgonjwa", "mama", "baba", "please", "calling",
}  # fmt: skip
_NAME_PATTERNS = [
    r"\b(?:my|her|his)\s+name\s+(?:is|ni)\s+",
    r"\bjina\s+(?:langu\s+|lake\s+)?ni\s+",
    r"\bname\s*:\s*",
    r"\bnaitwa\s+",
    r"\bmimi\s+ni\s+",
    r"\b(?:i'?m|i\s+am|this\s+is)\s+",
    r"(?:^|[,;.]\s*)ni\s+",
]
_NAME_RE = [re.compile(p + r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", re.I) for p in _NAME_PATTERNS]


def _has(text: str, phrase: str) -> bool:
    return re.search(rf"\b{re.escape(phrase)}\b", text) is not None


def _service(low: str) -> str | None:
    for code, words in _SERVICE_WORDS:
        if any(_has(low, w) for w in words):
            return code
    return None


def _future(today: date, month: int, day: int, year: int | None) -> date | None:
    try:
        d = date(year or today.year, month, day)
    except ValueError:
        return None
    if year is None and d < today:
        try:
            d = date(today.year + 1, month, day)
        except ValueError:
            return None
    return d


def _preferred_date(low: str, today: date) -> str | None:
    tarehe = re.search(r"\btarehe\s+(\d{1,2})\b", low)
    for m in (_DAY_MONTH.search(low), _MONTH_DAY.search(low)):
        if m:
            a, b, y = m.groups()
            day, mon = (int(a), _MONTHS[b.lower()]) if a.isdigit() else (int(b), _MONTHS[a.lower()])
            d = _future(today, mon, day, int(y) if y else None)
            if d:
                return d.isoformat()
    if tarehe:
        d = _future(today, today.month, int(tarehe.group(1)), None)
        if d:
            return d.isoformat()
    m = _NUMERIC_DATE.search(low)
    if m:
        y = int(m.group(3)) if m.group(3) else None
        d = _future(today, int(m.group(2)), int(m.group(1)), (y + 2000 if y and y < 100 else y))
        if d:
            return d.isoformat()
    for word, wd in _WEEKDAYS.items():
        if _has(low, word):
            ahead = (wd - today.weekday()) % 7 or 7  # next such day after today
            return (today + timedelta(days=ahead)).isoformat()
    if _has(low, "keshokutwa") or "day after tomorrow" in low:
        return (today + timedelta(days=2)).isoformat()
    if _has(low, "kesho") or _has(low, "tomorrow"):
        return (today + timedelta(days=1)).isoformat()
    if _has(low, "leo") or _has(low, "today"):
        return today.isoformat()
    return None


def _time_window(low: str) -> str | None:
    if any(_has(low, w) for w in ("morning", "asubuhi")):
        return "morning"
    if any(_has(low, w) for w in ("afternoon", "mchana")):
        return "afternoon"
    if any(_has(low, w) for w in ("evening", "jioni", "usiku")):
        return "evening"
    m = re.search(r"\b(\d{1,2})(?::\d{2})?\s*(am|pm)\b", low)
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(2) == "pm" else 0)
        return "morning" if h < 12 else "afternoon" if h < 17 else "evening"
    return None


def _returning(low: str) -> bool | None:
    if any(p in low for p in ("not sure", "sijui", "whether", "unsure")):
        return None
    if any(p in low for p in ("been to this clinic", "been here before", "returning", "follow up",
                              "follow-up", "nimewahi", "nishawahi", "nimekuja hapa")):
        return True
    if any(p in low for p in ("new patient", "first time", "mara ya kwanza", "mara yangu ya kwanza",
                              "new hapa", "mgeni")):
        return False
    return None


def _name(text: str) -> str | None:
    for rx in _NAME_RE:
        for m in rx.finditer(text):
            words = m.group(1).split()
            # Names are capitalised in the original text; stop at the first non-name word.
            kept = []
            for w in words:
                if not w[0].isupper() or w.lower() in _NAME_STOP:
                    break
                kept.append(w)
            if kept:
                return " ".join(kept)
    return None


def _language(low: str) -> str:
    tokens = re.findall(r"[a-z']+", low)
    sw = sum(t in _SW_WORDS for t in tokens)
    en = sum(t in _EN_WORDS for t in tokens)
    if sw + en == 0:
        return "en"
    share_en = en / (sw + en)
    return "en" if share_en >= 0.85 else "sw" if share_en <= 0.15 else "mixed"


def parse_request_regex(text: str, today: date) -> dict[str, Any]:
    """Offline baseline: keyword and pattern rules only. Never raises on odd input."""
    low = text.casefold()
    out: dict[str, Any] = {
        "patient_name": _name(text),
        "phone": find_phone(text),
        "language": _language(low),
        "service": _service(low),
        "preferred_date": _preferred_date(low, today),
        "preferred_time_window": _time_window(low),
        "is_returning_patient": _returning(low),
        "urgency_hint": "none",  # the rule-based signal is danger.scan, scored separately
    }
    out["reason_summary"] = f"Booking request ({out['service']})" if out["service"] else "Message for staff review"
    found = [k for k in ("patient_name", "phone", "service", "preferred_date", "preferred_time_window")
             if out[k] is not None]
    out["field_confidence"] = {k: 0.6 for k in found}  # a baseline never claims high confidence
    out["missing_fields"] = sorted(k for k in ("patient_name", "phone", "service", "preferred_date")
                                   if out[k] is None)
    return out
