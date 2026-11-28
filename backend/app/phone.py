"""Shared phone normaliser. Owner: Solomon (used by Evans and Phidel)."""


def to_e164(raw: str | None) -> str | None:
    """'0712 345 678' -> '+254712345678'. Return None if not a Kenyan mobile/landline.

    TODO(solomon): implement (07xx, 01xx, 2547xx, +2547xx, spaces, dashes) + unit tests.
    """
    raise NotImplementedError
