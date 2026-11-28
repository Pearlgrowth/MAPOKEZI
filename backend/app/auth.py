"""Staff PIN login and role checks. Owner: Phidel.

Thin skeleton: no real auth yet - every request is treated as admin.
TODO(phidel): hash PINs (passlib bcrypt), issue signed tokens that expire after 8 h,
  and enforce the role on EVERY route (README section 15 checklist).
"""
from fastapi import Header

DEMO_USER = {"id": None, "name": "Demo Admin", "role": "admin"}


def current_staff(authorization: str | None = Header(default=None)) -> dict:
    # TODO(phidel): decode/verify token from the Authorization header.
    return DEMO_USER


def require_role(*roles: str):
    """Use as Depends(require_role("reception")). TODO(phidel): actually enforce."""
    def _dep(authorization: str | None = Header(default=None)) -> dict:
        return current_staff(authorization)
    return _dep
