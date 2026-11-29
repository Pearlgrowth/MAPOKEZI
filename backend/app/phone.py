"""Shared Kenyan phone normaliser (owner: Solomon).

Every phone number is stored in E.164: ``+2547XXXXXXXX`` or ``+2541XXXXXXXX``.
Call :func:`normalise_phone` before writing a phone to the database; the
schema rejects anything else.
"""

from __future__ import annotations

import re

__all__ = ["InvalidPhone", "mask_phone", "normalise_phone", "try_normalise_phone"]

_E164_KE_MOBILE = re.compile(r"^\+254[17]\d{8}$")
_STRIP = re.compile(r"[\s\-().]")


class InvalidPhone(ValueError):
    """Raised when a value can't be read as a Kenyan mobile number."""


def normalise_phone(raw: str) -> str:
    """Return ``raw`` as E.164 (``+2547XXXXXXXX``) or raise :class:`InvalidPhone`.

    Accepts the forms people actually type or send:
    ``0712 345 678``, ``712345678``, ``254712345678``, ``+254 712-345-678``,
    ``+254 (0)712 345 678`` and ``00254712345678``.
    """
    if not isinstance(raw, str):
        raise InvalidPhone("phone must be a string")
    s = _STRIP.sub("", raw.strip())
    if s.startswith("00"):
        s = "+" + s[2:]
    if s.startswith("+2540"):  # "+254 (0)712..." written with the trunk zero
        s = "+254" + s[5:]
    if s.startswith("+"):
        digits = s[1:]
    elif s.startswith("254"):
        digits = s
    elif s.startswith("0"):
        digits = "254" + s[1:]
    else:
        digits = "254" + s
    if not digits.isdigit():
        raise InvalidPhone("phone contains characters other than digits")
    e164 = "+" + digits
    if not _E164_KE_MOBILE.match(e164):
        raise InvalidPhone("not a Kenyan mobile number")
    return e164


def try_normalise_phone(raw: str | None) -> str | None:
    """Like :func:`normalise_phone` but returns ``None`` instead of raising."""
    if raw is None:
        return None
    try:
        return normalise_phone(raw)
    except InvalidPhone:
        return None


def mask_phone(e164: str) -> str:
    """Mask a phone for logs: ``+254712345678`` -> ``+254712***678``."""
    if len(e164) < 7:
        return "***"
    return e164[:7] + "***" + e164[-3:]
