"""Africa's Talking SMS sender. Owner: Phidel (wiring), sandbox username is always 'sandbox'.

No SMS is ever sent without a staff action. Never send medical content.
When SMS_ENABLED=false or offline: log and return False; the desk keeps working.
"""


def send_sms(to_e164: str, message: str) -> bool:
    # TODO(phidel): africastalking.initialize(...); SMS.send(...); audit it.
    return False


def confirmation_text(language: str, clinic_name: str, when_text: str) -> str:
    # TODO(phidel): English and Kiswahili templates.
    raise NotImplementedError
