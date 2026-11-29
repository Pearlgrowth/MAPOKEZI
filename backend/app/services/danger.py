"""Offline staff-routing safety net; never a diagnosis or source of advice."""
from __future__ import annotations

import re
from typing import Literal

Level = Literal["normal", "check", "urgent"]


def normalise(text: str) -> str:
    # Replace punctuation with spaces before matching phrases. Only pathological
    # 3+ letter runs are reduced, preserving ordinary double letters.
    value = re.sub(r"[^\w\s]", " ", str(text).lower(), flags=re.UNICODE)
    value = re.sub(r"(.)\1{2,}", r"\1", value)
    return re.sub(r"\s+", " ", value).strip()


def scan(text: str) -> Level:
    from ..config import load_rules

    rules = load_rules("danger_words")
    clean = normalise(text)
    matches: list[tuple[int, int]] = []
    for words in (rules.get("en", []), rules.get("sw", [])):
        for phrase in words:
            phrase_clean = normalise(phrase)
            if not phrase_clean:
                continue
            pattern = re.compile(rf"(?<!\w){re.escape(phrase_clean)}(?!\w)")
            matches.extend((m.start(), m.end()) for m in pattern.finditer(clean))
    if not matches:
        return "normal"
    quoted_context = bool(re.search(r"['\"“”‘’]", text))

    negations = {normalise(word) for word in rules.get("negations", [])}
    window = max(0, int(rules.get("negation_window_words", 3)))
    uncertain = False
    for start, end in matches:
        prefix = clean[:start]
        prior = prefix.split()[-window:] if window else []
        if any(word in negations for word in prior):
            return "check"
        # Quoted/proofreading mentions lack clear assertion context. Keep them
        # visible for staff review instead of silently treating them as normal.
        excerpt = clean[max(0, start - 40):min(len(clean), end + 30)]
        if quoted_context or any(marker in excerpt for marker in ("proofread", "translate", "quoted", "they said")):
            uncertain = True
    return "check" if uncertain else "urgent"


def combine(rule_level: Level, urgency_hint: str | None) -> Level:
    order = {"normal": 0, "check": 1, "urgent": 2}
    hint_level = {"none": "normal", None: "normal", "possible": "check", "likely": "urgent"}.get(urgency_hint, "check")
    return max((rule_level, hint_level), key=order.__getitem__)  # type: ignore[arg-type,return-value]
