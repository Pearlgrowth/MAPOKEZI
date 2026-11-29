"""Danger-word safety net. Owner: Evans. Spec: README 14.5.

A safety net for staff, NOT a medical classifier. Works offline (no network, no Claude).

Pipeline: lower-case -> strip punctuation -> collapse repeated letters ("damuuu" -> "damu")
-> whole-word / whole-phrase match against config/danger_words.yaml.

A matched phrase is URGENT unless one of these lowers it to CHECK:
  * a negation word up to N words before it      ("no bleeding", "sina maumivu ya kifua")
  * it is only mentioned                         ("the word seizure", "seizure?")
  * a past-time marker near it                   ("bleeding last week", "alizimia jana")
  * it is a past-tense phrase from check_only    ("alizimia")
Nothing is ever lowered to normal: a missed emergency is worse than an extra check.

Claude's urgency_hint is a second, independent signal; combine() raises if EITHER fires.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal, cast

from backend.app.config import load_rules

Level = Literal["normal", "check", "urgent"]
_RANK: dict[str, int] = {"normal": 0, "check": 1, "urgent": 2}

_APOSTROPHES = re.compile(r"[’‘'`´]")  # noqa: RUF001 - intentional apostrophe variants
_NON_WORD = re.compile(r"[^\w?]+", re.UNICODE)
_REPEATS = re.compile(r"([a-z])\1+")


def normalise(text: str) -> str:
    """Lower-case, drop apostrophes ("can't" -> "cant"), punctuation to spaces,
    collapse repeated letters ("damuuu" -> "damu", "bleeding" -> "bleding").

    "?" is kept as its own token so "seizure?" can be read as a mention.
    The same function is applied to the configured phrases, so collapsing
    letters never stops a phrase from matching.
    """
    s = _APOSTROPHES.sub("", text.casefold())
    s = s.replace("?", " ? ")
    s = _NON_WORD.sub(" ", s)
    s = _REPEATS.sub(r"\1", s)
    return " ".join(s.split())


@dataclass(frozen=True)
class Rules:
    urgent: tuple[tuple[str, ...], ...]
    check_only: tuple[tuple[str, ...], ...]
    negations: frozenset[str]
    negation_window: int
    mention_markers: frozenset[str]
    mention_window: int
    past_markers: tuple[tuple[str, ...], ...]
    past_window: int


def _phrases(values: Any) -> tuple[tuple[str, ...], ...]:
    if not isinstance(values, Sequence) or isinstance(values, str):
        return ()
    out = {tuple(normalise(str(v)).split()) for v in values if str(v).strip()}
    # Longest first so "heavy bleeding" wins over "bleeding" for the same words.
    return tuple(sorted((p for p in out if p), key=lambda p: (-len(p), p)))


def _words(values: Any) -> frozenset[str]:
    return frozenset(w for p in _phrases(values) for w in p)


def build_rules(cfg: Mapping[str, Any]) -> Rules:
    urgent: list[Any] = []
    for key in ("en", "sw", "sheng"):
        urgent.extend(cfg.get(key) or [])
    return Rules(
        urgent=_phrases(urgent),
        check_only=_phrases(cfg.get("check_only") or []),
        negations=_words(cfg.get("negations") or []),
        negation_window=int(cfg.get("negation_window_words", 3)),
        mention_markers=_words(cfg.get("mention_markers") or []),
        mention_window=int(cfg.get("mention_window_words", 4)),
        past_markers=_phrases(cfg.get("past_markers") or []),
        past_window=int(cfg.get("past_window_words", 5)),
    )


@lru_cache(maxsize=1)
def _default_rules() -> Rules:
    return build_rules(load_rules("danger_words"))


def _find(tokens: Sequence[str], phrase: tuple[str, ...]) -> list[int]:
    n = len(phrase)
    return [i for i in range(len(tokens) - n + 1) if tuple(tokens[i : i + n]) == phrase]


def _contains(window: Sequence[str], phrases: Sequence[tuple[str, ...]]) -> bool:
    return any(_find(window, p) for p in phrases)


@dataclass(frozen=True)
class Match:
    phrase: str
    level: Level
    reason: Literal["match", "negated", "mention", "past", "check_only"]


def explain(text: str, rules: Rules | None = None) -> list[Match]:
    """Every danger phrase found, with the level it raised and why.

    For the request-detail screen, e.g. "flagged: chest pain (negated)".
    """
    r = rules or _default_rules()
    tokens = normalise(text).split()
    found: list[Match] = []
    taken: set[int] = set()  # token positions already covered by a longer phrase

    for phrases, check_only in ((r.check_only, True), (r.urgent, False)):
        for phrase in phrases:
            for start in _find(tokens, phrase):
                span = set(range(start, start + len(phrase)))
                if span & taken:
                    continue
                taken |= span
                end = start + len(phrase)
                before_neg = tokens[max(0, start - r.negation_window) : start]
                before_mention = tokens[max(0, start - r.mention_window) : start]
                around = tokens[max(0, start - r.past_window) : end + r.past_window]
                reason: Literal["match", "negated", "mention", "past", "check_only"]
                if check_only:
                    reason = "check_only"
                elif any(t in r.negations for t in before_neg):
                    reason = "negated"
                elif any(t in r.mention_markers for t in before_mention) or (
                    end < len(tokens) and tokens[end] == "?"
                ):
                    reason = "mention"
                elif _contains(around, r.past_markers):
                    reason = "past"
                else:
                    reason = "match"
                level: Level = "urgent" if reason == "match" else "check"
                found.append(Match(" ".join(phrase), level, reason))
    return found


def scan(text: str, rules: Rules | None = None) -> Level:
    """Rule-based level for a message: "urgent", "check" or "normal"."""
    levels = {m.level for m in explain(text, rules)}
    if "urgent" in levels:
        return "urgent"
    if "check" in levels:
        return "check"
    return "normal"


def hint_level(urgency_hint: str | None) -> Level:
    """Claude's urgency_hint as a level: likely -> urgent, possible -> check."""
    return cast(Level, {"likely": "urgent", "possible": "check"}.get(urgency_hint or "", "normal"))


def combine(rule_level: Level, urgency_hint: str | None) -> Level:
    """Raise if EITHER signal fires; never lower what the rules found."""
    hint = hint_level(urgency_hint)
    return rule_level if _RANK[rule_level] >= _RANK[hint] else hint
