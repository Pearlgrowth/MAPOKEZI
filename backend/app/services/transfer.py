"""Hospital-to-hospital transfer crypto (Module E, STRETCH). README 11.

Builds a minimal HL7 FHIR R4 bundle (front-desk data only — never result values),
signs it (Ed25519) and encrypts it to the recipient (X25519 sealed box, PyNaCl).
Pure functions: keys are passed in as base64 strings. Private keys live in the
keystore outside the DB; the DB holds public keys only.
"""
from __future__ import annotations

import base64
import json
from typing import Any

from nacl.exceptions import BadSignatureError, CryptoError
from nacl.public import PrivateKey, PublicKey, SealedBox
from nacl.signing import SigningKey, VerifyKey


class TransferVerifyError(Exception):
    """Raised when an inbound package fails to decrypt or verify."""


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def _unb64(s: str) -> bytes:
    return base64.b64decode(s)


def generate_keys() -> dict[str, str]:
    """A fresh Ed25519 signing pair + X25519 box pair, base64-encoded."""
    sign = SigningKey.generate()
    box = PrivateKey.generate()
    return {
        "sign_sk": _b64(bytes(sign)),
        "sign_pk": _b64(bytes(sign.verify_key)),
        "box_sk": _b64(bytes(box)),
        "box_pk": _b64(bytes(box.public_key)),
    }


def build_bundle(
    patient: dict[str, Any],
    appointments: list[str],
    reason: str | None,
    pending_tests: list[dict[str, str]],
) -> dict[str, Any]:
    """Minimum-necessary FHIR R4 collection bundle. No result values, ever."""
    entries: list[dict[str, Any]] = [
        {
            "resource": {
                "resourceType": "Patient",
                "name": [{"text": patient.get("full_name")}],
                "telecom": [{"system": "phone", "value": patient.get("phone")}] if patient.get("phone") else [],
            }
        }
    ]
    for start in appointments:
        entries.append({"resource": {"resourceType": "Appointment", "status": "booked", "start": start}})
    if reason:
        entries.append({"resource": {"resourceType": "ServiceRequest", "status": "active",
                                     "reasonCode": [{"text": reason}]}})
    for test in pending_tests:  # status/stage only, never a value
        entries.append({"resource": {"resourceType": "Task", "status": "in-progress",
                                     "code": {"text": test.get("code")}, "businessStatus": {"text": test.get("stage")}}})
    return {"resourceType": "Bundle", "type": "collection", "entry": entries}


def _canonical(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()


def seal(payload: dict[str, Any], sender_sign_sk: str, recipient_box_pk: str) -> str:
    """Sign the whole payload (id, sender, expires_at, bundle) and seal it. Base64 package.

    The package itself carries no cleartext, so the recipient decrypts first, reads the
    sender, then verifies the signature against that sender's public key.
    """
    signature = SigningKey(_unb64(sender_sign_sk)).sign(_canonical(payload)).signature
    envelope = json.dumps({"payload": payload, "signature": _b64(signature)}, separators=(",", ":")).encode()
    return _b64(SealedBox(PublicKey(_unb64(recipient_box_pk))).encrypt(envelope))


def open_package(package_b64: str, recipient_box_sk: str) -> dict[str, Any]:
    """Decrypt only (no verify yet). Returns {'payload', 'signature'}."""
    try:
        plaintext = SealedBox(PrivateKey(_unb64(recipient_box_sk))).decrypt(_unb64(package_b64))
        return json.loads(plaintext)
    except (CryptoError, ValueError, TypeError) as exc:
        raise TransferVerifyError(f"cannot decrypt: {exc}") from exc


def verify(envelope: dict[str, Any], sender_sign_pk: str) -> dict[str, Any]:
    """Verify the signature over the payload; returns the payload or raises."""
    try:
        VerifyKey(_unb64(sender_sign_pk)).verify(_canonical(envelope["payload"]), _unb64(envelope["signature"]))
    except (BadSignatureError, CryptoError, ValueError, KeyError, TypeError) as exc:
        raise TransferVerifyError(f"bad signature: {exc}") from exc
    return envelope["payload"]
