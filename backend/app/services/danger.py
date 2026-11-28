"""Danger-word safety net. Owner: Evans. Spec: README 14.5.

A safety net for staff, NOT a medical classifier. Works offline.
Pipeline: lower-case -> strip punctuation -> collapse repeated letters ("damuuu"->"damu")
-> whole-word/phrase match from config/danger_words.yaml.
Negation word within N words before the phrase -> "check" (amber), never dropped.
Combine with Claude's urgency_hint: raise if EITHER fires.
"""
from typing import Literal

Level = Literal["normal", "check", "urgent"]


def normalise(text: str) -> str:
    # TODO(evans)
    raise NotImplementedError


def scan(text: str) -> Level:
    # TODO(evans): use load_rules("danger_words")
    raise NotImplementedError


def combine(rule_level: Level, urgency_hint: str | None) -> Level:
    # TODO(evans): "likely"/"possible" from Claude raises at least to check/urgent.
    raise NotImplementedError
