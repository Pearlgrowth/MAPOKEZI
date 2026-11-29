"""Patient matching for camp referrals (README 10). STRETCH.

Suggests an existing patient for a referral by exact phone, else fuzzy name similarity.
Only a suggestion — staff confirm every match (never auto-linked).
"""
from __future__ import annotations

from rapidfuzz import fuzz

NAME_THRESHOLD = 85  # token_sort_ratio 0-100


def best_match(
    name: str,
    phone: str | None,
    candidates: list[tuple[int, str, str | None]],
) -> int | None:
    """candidates: (patient_id, full_name, phone). Returns a suggested patient id or None."""
    if phone:
        for pid, _pname, pphone in candidates:
            if pphone and pphone == phone:
                return pid
    best_id: int | None = None
    best_score = 0.0
    for pid, pname, _pphone in candidates:
        score = fuzz.token_sort_ratio((name or "").lower(), (pname or "").lower())
        if score > best_score:
            best_score, best_id = score, pid
    return best_id if best_score >= NAME_THRESHOLD else None
