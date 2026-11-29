"""Africa's Talking SMS sender. Owner: Phidel (wiring). Sandbox username is 'sandbox'.

No SMS is ever sent without a staff action (callers enforce that). Never send medical
content. When SMS_ENABLED=false or offline, log and return False; the desk keeps working.
"""
from __future__ import annotations

import logging

from ..config import get_settings

log = logging.getLogger("mapokezi.sms")

# AT per-recipient statusCodes that mean "accepted": 100 processed, 101 sent, 102 queued.
_ACCEPTED = {100, 101, 102}

# Confirmation templates (README: patient's own language). No medical content.
_CONFIRM = {
    "sw": "Umepangiwa {when} katika {clinic}. Karibu Guru Nanak Ramgarhia Sikh Hospital.",
    "en": "You are booked for {when} at {clinic}. Welcome to Guru Nanak Ramgarhia Sikh Hospital.",
}


def confirmation_text(language: str, clinic_name: str, when_text: str) -> str:
    template = _CONFIRM.get(language, _CONFIRM["en"])
    return template.format(when=when_text, clinic=clinic_name)


def send_sms(to_e164: str, message: str) -> bool:
    """Send one SMS. Return True if accepted, False if disabled/offline/error.

    The import of africastalking is lazy so the module (and tests with SMS off)
    never require the package or the network.
    """
    settings = get_settings()
    if not settings.sms_enabled:
        log.info("SMS disabled; not sending to %s", to_e164)
        return False
    try:
        import africastalking

        africastalking.initialize(settings.at_username, settings.at_api_key)
        service = africastalking.SMS
        if service is None:  # not initialised (should not happen after initialize)
            return False
        resp = service.send(
            message,
            [to_e164],
            sender_id=settings.at_sender_id or None,
            enqueue=True,
        )
        recipients = resp.get("SMSMessageData", {}).get("Recipients", [])
        accepted = bool(recipients) and recipients[0].get("statusCode") in _ACCEPTED
        if not accepted:
            log.warning("SMS not accepted for %s: %s", to_e164, resp)
        return accepted
    except Exception as exc:  # offline, bad key, validation — the desk keeps working
        log.warning("SMS send failed for %s: %s", to_e164, exc)
        return False
