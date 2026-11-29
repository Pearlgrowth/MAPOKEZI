"""Africa's Talking SMS sender. Owner: Phidel (wiring), sandbox username is always 'sandbox'.

No SMS is ever sent without a staff action. Never send medical content.
When SMS_ENABLED=false or offline: log and return False; the desk keeps working.
"""


def send_sms(to_e164: str, message: str) -> bool:
    from ..config import get_settings

    settings = get_settings()
    if not settings.sms_enabled or not settings.at_api_key:
        return False
    try:
        import africastalking

        africastalking.initialize(settings.at_username, settings.at_api_key)
        response = africastalking.SMS.send(message, [to_e164], settings.at_sender_id or None)
        return bool(response)
    except Exception:
        return False


def confirmation_text(language: str, clinic_name: str, when_text: str) -> str:
    if language == "sw":
        return f"Miadi yako ya {clinic_name} imethibitishwa: {when_text}. Tafadhali fika mapokezi."
    return f"Your {clinic_name} appointment is confirmed: {when_text}. Please check in at reception."
