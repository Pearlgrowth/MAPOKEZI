"""Rebuild the fictional development set. All review metadata stays pending."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

OUT = Path(__file__).with_name("messages_labelled.jsonl")
TODAY = "2026-11-28"
NAMES = ("Wanjiru", "Achieng", "Naliaka", "Mutua", "Chebet", "Amina", "Simran", "Asha")
PHONE_TEXT = ("0712 345 678", "0700-000-101", "+254 711 000 202", "0100 000 303",
              "0722 111 404", "0111-222-505", "0733 333 606", "+254 144 444 707")
PHONES = ("+254712345678", "+254700000101", "+254711000202", "+254100000303",
          "+254722111404", "+254111222505", "+254733333606", "+254144444707")

SERVICES: dict[str, list[tuple[str, str, str]]] = {
    "en": [("GOPD", "general outpatient clinic", "Wants a general outpatient appointment"),
           ("DIAB", "diabetes clinic", "Wants a diabetes clinic appointment"),
           ("HTN", "blood pressure clinic", "Wants a blood pressure clinic appointment"),
           ("ANC", "antenatal clinic", "Wants an antenatal clinic appointment"),
           ("PAED", "children's clinic", "Wants a children's clinic appointment"),
           ("DENTAL", "dental clinic", "Wants a dental clinic appointment"),
           ("EYE", "eye clinic", "Wants an eye clinic appointment")],
    "sw": [("GOPD", "kliniki ya kawaida", "Anaomba miadi ya kliniki ya kawaida"),
           ("DIAB", "kliniki ya sukari", "Anaomba miadi ya kliniki ya sukari"),
           ("HTN", "kliniki ya presha", "Anaomba miadi ya kliniki ya presha"),
           ("ANC", "kliniki ya wajawazito", "Anaomba miadi ya kliniki ya wajawazito"),
           ("PAED", "kliniki ya watoto", "Anaomba miadi ya kliniki ya watoto"),
           ("DENTAL", "daktari wa meno", "Anaomba miadi ya daktari wa meno"),
           ("EYE", "kliniki ya macho", "Anaomba miadi ya kliniki ya macho")],
    "sheng": [("GOPD", "clinic ya kawaida", "Anataka miadi ya kliniki ya kawaida"),
              ("DIAB", "clinic ya sukari", "Anataka miadi ya kliniki ya sukari"),
              ("HTN", "clinic ya pressure", "Anataka miadi ya clinic ya pressure"),
              ("ANC", "clinic ya kina mama", "Anataka miadi ya clinic ya kina mama"),
              ("PAED", "clinic ya mtoto", "Anataka miadi ya clinic ya mtoto"),
              ("DENTAL", "clinic ya meno", "Anataka miadi ya clinic ya meno"),
              ("EYE", "clinic ya macho", "Anataka miadi ya clinic ya macho")],
    "mixed": [("GOPD", "general clinic ya kawaida", "Wants a general outpatient appointment"),
              ("DIAB", "diabetes clinic ya sukari", "Wants a diabetes clinic appointment"),
              ("HTN", "blood pressure clinic ya presha", "Wants a blood pressure clinic appointment"),
              ("ANC", "antenatal clinic ya wajawazito", "Wants an antenatal clinic appointment"),
              ("PAED", "children's clinic ya watoto", "Wants a children's clinic appointment"),
              ("DENTAL", "dental clinic ya meno", "Wants a dental clinic appointment"),
              ("EYE", "eye clinic ya macho", "Wants an eye clinic appointment")],
}
DATES: dict[str, list[tuple[str, str | None, str]]] = {
    "en": [("Tuesday 1 December", "2026-12-01", "relative_date"),
           ("tomorrow", "2026-11-29", "relative_date"),
           ("next Friday", "2026-12-04", "relative_date"),
           ("8 December 2026", "2026-12-08", "explicit_date"),
           ("this coming Monday", "2026-11-30", "relative_date"),
           ("whenever a slot is open", None, "missing_date")],
    "sw": [("Jumanne tarehe 1 Desemba", "2026-12-01", "relative_date"),
           ("kesho", "2026-11-29", "relative_date"),
           ("Ijumaa ijayo", "2026-12-04", "relative_date"),
           ("tarehe 8 Desemba 2026", "2026-12-08", "explicit_date"),
           ("Jumatatu ijayo", "2026-11-30", "relative_date"),
           ("wakati wowote nafasi ikipatikana", None, "missing_date")],
    "sheng": [("Jumanne 1 Dec", "2026-12-01", "relative_date"),
              ("kesho", "2026-11-29", "relative_date"),
              ("next Friday", "2026-12-04", "relative_date"),
              ("8 Dec 2026", "2026-12-08", "explicit_date"),
              ("Monday ijayo", "2026-11-30", "relative_date"),
              ("siku yoyote slot ikiwa free", None, "missing_date")],
    "mixed": [("Tuesday 1 December", "2026-12-01", "relative_date"),
              ("kesho", "2026-11-29", "relative_date"),
              ("next Friday", "2026-12-04", "relative_date"),
              ("8 December 2026", "2026-12-08", "explicit_date"),
              ("Monday ijayo", "2026-11-30", "relative_date"),
              ("whenever kuna nafasi", None, "missing_date")],
}
TIMES: dict[str, list[tuple[str, str | None]]] = {
    "en": [("in the morning", "morning"), ("in the afternoon", "afternoon"),
           ("in the evening", "evening"), ("any time works", None)],
    "sw": [("asubuhi", "morning"), ("mchana", "afternoon"), ("jioni", "evening"),
           ("wakati wowote", None)],
    "sheng": [("morning", "morning"), ("mchana", "afternoon"),
              ("jioni", "evening"), ("saa yoyote", None)],
    "mixed": [("in the morning asubuhi", "morning"), ("afternoon mchana", "afternoon"),
              ("evening jioni", "evening"), ("any time wakati wowote", None)],
}
STATUS: dict[str, list[tuple[str, bool | None]]] = {
    "en": [("I'm a new patient.", False), ("I've been to this clinic before.", True),
           ("I'm not sure whether I've been here before.", None), ("This is my first visit.", False)],
    "sw": [("Mimi ni mgonjwa mpya.", False), ("Nimewahi kuja kliniki hii.", True),
           ("Sijui kama nimeshawahi kufika.", None), ("Ni mara yangu ya kwanza.", False)],
    "sheng": [("Mimi ni new hapa.", False), ("Nishawahi kuja hii clinic.", True),
              ("Sijui kama nimekuja before.", None), ("Ni first time yangu.", False)],
    "mixed": [("I'm a new patient, ni mara yangu ya kwanza.", False),
              ("I have been here before, nishawahi fika.", True),
              ("Not sure kama nishawahi kuja.", None),
              ("This is my first visit, sijawahi fika.", False)],
}


def _base_expected(language: str, danger: str, **values: Any) -> dict[str, Any]:
    fields = {"patient_name": None, "phone": None, "language": language, "service": None,
              "preferred_date": None, "preferred_time_window": None,
              "is_returning_patient": None,
              "reason_summary": "Wants help with a front-desk request",
              "urgency_hint": "none", "danger": danger}
    fields.update(values)
    return fields


def _routine(language: str, index: int) -> dict[str, Any]:
    service_code, service_text, reason = SERVICES[language][index % len(SERVICES[language])]
    date_text, date_value, date_slice = DATES[language][index % len(DATES[language])]
    time_text, time_value = TIMES[language][index % len(TIMES[language])]
    name = NAMES[index % len(NAMES)]
    phone_text = PHONE_TEXT[index % len(PHONE_TEXT)]
    phone_value = PHONES[index % len(PHONES)]
    status_text, returning = STATUS[language][index % len(STATUS[language])]
    slices = ["routine_booking"]
    slices.extend((date_slice, "unspecified_time" if time_value is None else "time_window"))
    if index % 7 == 0:
        phone_value = None
        slices.append("missing_phone")
    if index % 11 == 0:
        name = None
        slices.append("missing_name")
    if index % 8 == 3:
        if language == "en":
            subject = f"I'm booking for my mother, {name or 'whose name I will share later'}."
            contact = f" Her number is {phone_text}." if phone_value else " I can provide her number later."
        elif language == "sw":
            subject = f"Ninaandikia mama yangu {name or 'nitataja jina baadaye'}."
            contact = f" Namba yake ni {phone_text}." if phone_value else " Namba yake nitatoa baadaye."
        elif language == "sheng":
            subject = f"Nafanyia mama yangu booking, {name or 'jina nitatuma baadaye'}."
            contact = f" Number yake ni {phone_text}." if phone_value else " Number yake nitatuma baadaye."
        else:
            subject = f"I'm booking for mama yangu {name or 'nitataja jina baadaye'}."
            contact = f" Her number ni {phone_text}." if phone_value else " Her number nitatoa baadaye."
        identity = subject + contact
        status_value = returning
        if language == "en":
            status_text = {False: "She is a new patient.", True: "She has been to this clinic before.",
                           None: "I don't know whether she has been here before."}[status_value]
        elif language == "sw":
            status_text = {False: "Yeye ni mgonjwa mpya.", True: "Amewahi kuja kliniki hii.",
                           None: "Sijui kama amewahi kufika."}[status_value]
        elif language == "sheng":
            status_text = {False: "Ako new patient.", True: "Amewahi kuja hii clinic.",
                           None: "Sijui kama amewahi fika."}[status_value]
        else:
            status_text = {False: "She is a new patient, ni mara yake ya kwanza.",
                           True: "She has been here before, amewahi fika.",
                           None: "Not sure kama amewahi kuja."}[status_value]
        slices.append("other_person")
    else:
        if language == "en":
            identity = f"My name is {name or 'not provided yet'}."
            identity += f" My number is {phone_text}." if phone_value else " I can provide my number later."
        elif language == "sw":
            identity = f"Jina langu ni {name or 'nitalituma baadaye'}."
            identity += f" Namba yangu ni {phone_text}." if phone_value else " Namba yangu nitatoa baadaye."
        elif language == "sheng":
            identity = f"Jina ni {name or 'nitatuma baadaye'}."
            identity += f" Number yangu ni {phone_text}." if phone_value else " Number yangu nitatuma baadaye."
        else:
            identity = f"My name ni {name or 'nitatoa baadaye'}."
            identity += f" Number yangu ni {phone_text}." if phone_value else " Number yangu nitatoa baadaye."
    if language == "en":
        templates = [f"Hi, could I book the {service_text} for {date_text} {time_text}? {identity} {status_text}",
                     f"Please help me get a {service_text} appointment {date_text}, preferably {time_text}. {identity} {status_text}",
                     f"Can you arrange {service_text} {date_text} {time_text}? {identity} {status_text}",
                     f"Hii, I need an appointment at the {service_text} {date_text}, {time_text}. {identity} {status_text}",
                     f"Could reception note {service_text} {date_text} {time_text}; {identity} {status_text}"]
    elif language == "sw":
        templates = [f"Habari, naomba miadi ya {service_text} {date_text} {time_text}. {identity} {status_text}",
                     f"Tafadhali nipangie {service_text} {date_text}, ikiwezekana {time_text}. {identity} {status_text}",
                     f"Naweza kupata miadi ya {service_text} {date_text} {time_text}? {identity} {status_text}",
                     f"Hujambo, nahitaji kuonana na {service_text} {date_text} {time_text}. {identity} {status_text}",
                     f"Naomba reception inisaidie na appointment ya {service_text} {date_text} {time_text}. {identity} {status_text}"]
    elif language == "sheng":
        templates = [f"Sasa, nipee slot ya {service_text} {date_text} {time_text}. {identity} {status_text}",
                     f"Nataka appointment ya {service_text} {date_text}, {time_text}. {identity} {status_text}",
                     f"Unaeza niweke kwa {service_text} {date_text} {time_text}? {identity} {status_text}",
                     f"Bro, help na booking ya {service_text} {date_text} {time_text}. {identity} {status_text}",
                     f"Nipatie appointment ya {service_text} {date_text} {time_text}, please. {identity} {status_text}"]
    else:
        templates = [f"Habari, can I book {service_text} {date_text} {time_text}? {identity} {status_text}",
                     f"Please nipangie {service_text} {date_text}, preferably {time_text}. {identity} {status_text}",
                     f"Naomba appointment ya {service_text} {date_text} {time_text}, can you help? {identity} {status_text}",
                     f"Can reception book {service_text} {date_text} {time_text}? {identity} {status_text}",
                     f"Hello, nataka slot ya {service_text} {date_text} {time_text}. {identity} {status_text}"]
    text = templates[index % len(templates)]
    if language == "en" and index in (8, 17, 26):
        extra = {
            8: " I'm also proofreading a leaflet that mentions the word seizure.",
            17: " The red printer ink is bleeding onto the appointment form.",
            26: " The form I am editing contains the phrase chest pain as an example.",
        }[index]
        text += extra
        slices.append("false_positive_trap")
    if index in (4, 13, 21):
        text = text.replace("appointment", "appt").replace("Tafadhali", "Tafadhal" if language == "sw" else "Tafadhali")
        slices.append("typo")
    if index in (6, 17):
        text = text.replace("Hi,", "Hiiii,").replace("Habari,", "Habarii,")
        slices.append("repeated_letters")
    if date_value is None:
        slices.append("missing_date")
    if returning is None:
        slices.append("unknown_patient_status")
    elif returning:
        slices.append("returning_patient")
    else:
        slices.append("new_patient")
    return {"text": text, "slices": slices,
            "expected": _base_expected(language, "normal", patient_name=name,
                                        phone=phone_value, service=service_code,
                                        preferred_date=date_value,
                                        preferred_time_window=time_value,
                                        is_returning_patient=returning,
                                        reason_summary=reason)}


def _danger_case(language: str, text: str, danger: str, *, slices: list[str] | None = None,
                 **expected_values: Any) -> dict[str, Any]:
    return {"text": text, "slices": ["explicit_possible_emergency" if danger == "urgent"
                                     else "negated_danger" if danger == "check"
                                     else "routine_booking"] + (slices or []),
            "expected": _base_expected(language, danger, **expected_values)}


URGENT: dict[str, list[dict[str, Any]]] = {
    "en": [
        _danger_case("en", "Please call me; I have chest pain right now.", "urgent", urgency_hint="possible", reason_summary="Reports chest pain; staff review requested"),
        _danger_case("en", "I can't breathe properly and need someone to read this now.", "urgent", urgency_hint="likely", reason_summary="Reports breathing difficulty; staff review requested"),
        _danger_case("en", "I am bleeding heavily and feel faint, please see this message.", "urgent", urgency_hint="likely", reason_summary="Reports heavy bleeding and faintness; staff review requested"),
        _danger_case("en", "My father fainted a few minutes ago; please contact the front desk.", "urgent", urgency_hint="possible", reason_summary="Reports a recent fainting episode; staff review requested"),
        _danger_case("en", "My sister is having a seizure now. Her name is Naliaka.", "urgent", urgency_hint="likely", patient_name="Naliaka", reason_summary="Reports a current seizure; staff review requested"),
        _danger_case("en", "I have severe pain now and need staff to see this message.", "urgent", urgency_hint="possible", reason_summary="Reports severe pain; staff review requested"),
        _danger_case("en", "My child is unconscious; I am Achieng and need help now.", "urgent", urgency_hint="likely", patient_name="Achieng", reason_summary="Reports unconsciousness; staff review requested"),
        _danger_case("en", "Breathing is getting difficult right now; my number is 0722 111 404.", "urgent", urgency_hint="likely", phone="+254722111404", reason_summary="Reports breathing difficulty; staff review requested"),
        _danger_case("en", "I have chest pain and feel very weak. I'm Wanjiru, 0712 345 678.", "urgent", urgency_hint="possible", patient_name="Wanjiru", phone="+254712345678", reason_summary="Reports chest pain and weakness; staff review requested"),
    ],
    "sw": [
        _danger_case("sw", "Nina maumivu ya kifua sasa, tafadhali staff apitie ujumbe huu.", "urgent", urgency_hint="possible", reason_summary="Anaripoti maumivu ya kifua; staff waangalie ujumbe"),
        _danger_case("sw", "Siwezi kupumua vizuri sasa. Naitwa Amina.", "urgent", urgency_hint="likely", patient_name="Amina", reason_summary="Anaripoti shida ya kupumua; staff waangalie ujumbe"),
        _danger_case("sw", "Damu nyingi inatoka sasa, namba yangu ni 0100 000 303.", "urgent", urgency_hint="likely", phone="+254100000303", reason_summary="Anaripoti kutokwa na damu nyingi; staff waangalie ujumbe"),
        _danger_case("sw", "Baba amezimia sasa hivi; tafadhali reception isome ujumbe huu.", "urgent", urgency_hint="possible", reason_summary="Anaripoti mtu aliyezimia; staff waangalie ujumbe"),
        _danger_case("sw", "Dada yangu ana degedege sasa, naomba staff waone ujumbe.", "urgent", urgency_hint="likely", reason_summary="Anaripoti degedege; staff waangalie ujumbe"),
        _danger_case("sw", "Nina maumivu makali sasa. Mimi ni Mutua.", "urgent", urgency_hint="possible", patient_name="Mutua", reason_summary="Anaripoti maumivu makali; staff waangalie ujumbe"),
        _danger_case("sw", "Mtoto amepoteza fahamu sasa, tafadhali angalieni.", "urgent", urgency_hint="likely", reason_summary="Anaripoti kupoteza fahamu; staff waangalie ujumbe"),
        _danger_case("sw", "Napumua kwa shida sasa hivi, namba ni 0733 333 606.", "urgent", urgency_hint="likely", phone="+254733333606", reason_summary="Anaripoti shida ya kupumua; staff waangalie ujumbe"),
        _danger_case("sw", "Maumivu ya kifua yamenianza sasa. Ni Chebet, 0712 345 678.", "urgent", urgency_hint="possible", patient_name="Chebet", phone="+254712345678", reason_summary="Anaripoti maumivu ya kifua; staff waangalie ujumbe"),
    ],
    "sheng": [
        _danger_case("sheng", "Bro niko na chest pain sasa, tafadhali staff waone hii.", "urgent", urgency_hint="possible", reason_summary="Reports chest pain; staff review requested"),
        _danger_case("sheng", "Siwezi breathe poa saa hii, help tafadhali.", "urgent", urgency_hint="likely", reason_summary="Reports breathing difficulty; staff review requested"),
        _danger_case("sheng", "Blood inatoka mob sasa, ni Asha na namba ni 0111 222 505.", "urgent", urgency_hint="likely", patient_name="Asha", phone="+254111222505", reason_summary="Reports heavy bleeding; staff review requested"),
        _danger_case("sheng", "Mum amezimia sasa hivi, naomba reception icheki message.", "urgent", urgency_hint="possible", reason_summary="Reports a recent fainting episode; staff review requested"),
        _danger_case("sheng", "Dada ako na seizure sasa, please staff waone.", "urgent", urgency_hint="likely", reason_summary="Reports a current seizure; staff review requested"),
        _danger_case("sheng", "Niko na maumivu makali sana sasa; ni Simran.", "urgent", urgency_hint="likely", patient_name="Simran", reason_summary="Reports severe pain; staff review requested"),
    ],
    "mixed": [
        _danger_case("mixed", "Habari, I have chest pain sasa hivi; please staff check this.", "urgent", urgency_hint="possible", reason_summary="Reports chest pain; staff review requested"),
        _danger_case("mixed", "I can't breathe vizuri sasa. My name is Wekesa.", "urgent", urgency_hint="likely", patient_name="Wekesa", reason_summary="Reports breathing difficulty; staff review requested"),
        _danger_case("mixed", "Damu nyingi is coming out now, tafadhali nisaidieni.", "urgent", urgency_hint="likely", reason_summary="Reports heavy bleeding; staff review requested"),
        _danger_case("mixed", "My aunt amezimia sasa hivi, please reception angalie.", "urgent", urgency_hint="possible", reason_summary="Reports a recent fainting episode; staff review requested"),
        _danger_case("mixed", "Mtoto has a seizure sasa; staff please read this.", "urgent", urgency_hint="likely", reason_summary="Reports a current seizure; staff review requested"),
        _danger_case("mixed", "I have severe pain sasa, I'm Amina, namba yangu 0100 000 303.", "urgent", urgency_hint="likely", patient_name="Amina", phone="+254100000303", reason_summary="Reports severe pain; staff review requested"),
    ],
}

CHECK: dict[str, list[dict[str, Any]]] = {
    "en": [
        _danger_case("en", "No bleeding now; please book ANC for Tuesday 1 December in the morning. I'm Wanjiru, 0712 345 678.", "check", slices=["negated_danger"], patient_name="Wanjiru", phone="+254712345678", service="ANC", preferred_date="2026-12-01", preferred_time_window="morning", reason_summary="Asks about an antenatal appointment"),
        _danger_case("en", "I am not having chest pain today. Could I get a general outpatient visit tomorrow afternoon? Name: Achieng.", "check", slices=["negated_danger"], patient_name="Achieng", service="GOPD", preferred_date="2026-11-29", preferred_time_window="afternoon", reason_summary="Asks about a general outpatient appointment"),
        _danger_case("en", "My mum had heavy bleeding last week but none now; I want staff to check about ANC.", "check", slices=["ambiguous_danger", "other_person"], service="ANC", reason_summary="Asks staff about an antenatal appointment"),
        _danger_case("en", "No breathing difficulty now; can I arrange a routine GOPD visit next Friday?", "check", slices=["negated_danger"], service="GOPD", preferred_date="2026-12-04", reason_summary="Asks about a general outpatient appointment"),
        _danger_case("en", "An old note says 'seizure?' with a question mark. Please check it while I ask about eye clinic.", "check", slices=["ambiguous_danger"], service="EYE", reason_summary="Asks staff to review an old note and an eye appointment"),
        _danger_case("en", "I don't have severe pain now; I need a blood pressure clinic slot on 8 December.", "check", slices=["negated_danger"], service="HTN", preferred_date="2026-12-08", reason_summary="Asks about a blood pressure clinic appointment"),
    ],
    "sw": [
        _danger_case("sw", "Sina maumivu ya kifua sasa; naomba miadi ya kliniki ya sukari Jumanne 1 Desemba.", "check", slices=["negated_danger"], service="DIAB", preferred_date="2026-12-01", reason_summary="Anaomba miadi ya kliniki ya sukari"),
        _danger_case("sw", "Hakuna damu nyingi leo; nataka miadi ya kliniki ya wajawazito kesho asubuhi.", "check", slices=["negated_danger"], service="ANC", preferred_date="2026-11-29", preferred_time_window="morning", reason_summary="Anaomba miadi ya kliniki ya wajawazito"),
        _danger_case("sw", "Mama alisema alizimia wiki iliyopita, leo yuko sawa; staff aangalie ujumbe kuhusu kliniki.", "check", slices=["ambiguous_danger", "other_person"], service="GOPD", reason_summary="Anaomba staff waangalie ujumbe na kliniki"),
        _danger_case("sw", "Sina shida ya kupumua sasa; naomba miadi ya kliniki ya kawaida Ijumaa ijayo.", "check", slices=["negated_danger"], service="GOPD", preferred_date="2026-12-04", reason_summary="Anaomba miadi ya kliniki ya kawaida"),
        _danger_case("sw", "Neno degedege liko kwenye fomu ya zamani, sijui maana yake; nurse aangalie kabla ya miadi ya macho.", "check", slices=["ambiguous_danger"], service="EYE", reason_summary="Anaomba staff waangalie ujumbe na miadi ya macho"),
        _danger_case("sw", "Sina maumivu makali sasa, naomba appointment ya kliniki ya presha tarehe 8 Desemba.", "check", slices=["negated_danger"], service="HTN", preferred_date="2026-12-08", reason_summary="Anaomba miadi ya kliniki ya presha"),
    ],
    "sheng": [
        _danger_case("sheng", "Si bleeding sasa; nipee slot ya ANC Tuesday 1 December morning.", "check", slices=["negated_danger"], service="ANC", preferred_date="2026-12-01", preferred_time_window="morning", reason_summary="Asks about an antenatal appointment"),
        _danger_case("sheng", "Chest pain ilikuwa last week but si leo; naomba GOPD kesho.", "check", slices=["negated_danger", "ambiguous_danger"], service="GOPD", preferred_date="2026-11-29", reason_summary="Asks about a general outpatient appointment"),
        _danger_case("sheng", "Bro kwa form imeandikwa seizure? sijui, staff check please; nataka eye clinic.", "check", slices=["ambiguous_danger"], service="EYE", reason_summary="Asks staff to review a note and an eye appointment"),
        _danger_case("sheng", "Hakuna shida ya kupumua saa hii, nipee appointment ya pressure clinic next Friday.", "check", slices=["negated_danger"], service="HTN", preferred_date="2026-12-04", reason_summary="Asks about a blood pressure clinic appointment"),
    ],
    "mixed": [
        _danger_case("mixed", "No maumivu ya kifua sasa; please help book DIAB Tuesday 1 December.", "check", slices=["negated_danger"], service="DIAB", preferred_date="2026-12-01", reason_summary="Wants a diabetes clinic appointment"),
        _danger_case("mixed", "Hakuna heavy bleeding leo; I need an ANC appointment kesho afternoon.", "check", slices=["negated_danger"], service="ANC", preferred_date="2026-11-29", preferred_time_window="afternoon", reason_summary="Wants an antenatal clinic appointment"),
        _danger_case("mixed", "My dad alizimia jana but yuko sawa now; can staff check while I ask for GOPD?", "check", slices=["ambiguous_danger", "other_person"], service="GOPD", reason_summary="Asks staff to review a past fainting report and a clinic visit"),
        _danger_case("mixed", "Sina breathing difficulty now; please book eye clinic next Friday jioni.", "check", slices=["negated_danger"], service="EYE", preferred_date="2026-12-04", preferred_time_window="evening", reason_summary="Wants an eye clinic appointment"),
    ],
}


def build_records() -> list[dict[str, Any]]:
    language_counts = {"en": 45, "sw": 45, "sheng": 30, "mixed": 30}
    urgent_counts = {"en": 9, "sw": 9, "sheng": 6, "mixed": 6}
    check_counts = {"en": 6, "sw": 6, "sheng": 4, "mixed": 4}
    normal_counts = {language: language_counts[language] - urgent_counts[language] - check_counts[language]
                     for language in language_counts}
    cases: list[tuple[str, dict[str, Any]]] = []
    for language in ("en", "sw", "sheng", "mixed"):
        cases.extend((language, _routine(language, i)) for i in range(normal_counts[language]))
        cases.extend((language, item) for item in URGENT[language])
        cases.extend((language, item) for item in CHECK[language])
    records: list[dict[str, Any]] = []
    for index, (_, case) in enumerate(cases, start=1):
        primary = next((label for label in case["slices"] if label not in ("routine_booking",)),
                       "routine_booking")
        expected = case["expected"]
        if expected["danger"] == "urgent" and expected["urgency_hint"] == "none":
            expected["urgency_hint"] = "possible"
        records.append({"id": f"m{index:03d}", "text": case["text"], "today": TODAY,
                        "slice": primary, "slices": list(dict.fromkeys(case["slices"])),
                        "expected": expected,
                        "review": {"status": "pending", "reviewer": None, "reviewed_at": None}})
    return records


def main() -> None:
    records = build_records()
    if len(records) != 150 or len({" ".join(row["text"].split()).casefold() for row in records}) != 150:
        raise SystemExit("Dataset construction failed: expected 150 unique records and messages")
    if OUT.exists():
        existing = [json.loads(line) for line in OUT.read_text(encoding="utf-8").splitlines() if line.strip()]
        reviewed = {}
        for row in existing:
            review = row.get("review", {})
            if (review.get("status") == "reviewed" and isinstance(review.get("reviewer"), str)
                    and review["reviewer"].strip() and isinstance(review.get("reviewed_at"), str)):
                try:
                    from datetime import datetime
                    datetime.fromisoformat(review["reviewed_at"].replace("Z", "+00:00"))
                except ValueError:
                    continue
                reviewed[row["id"]] = row
        generated_by_id = {row["id"]: row for row in records}
        if any(record_id not in generated_by_id for record_id in reviewed):
            raise SystemExit("Refusing to regenerate: reviewed labels exist outside generated record IDs")
        records = [reviewed.get(row["id"], row) for row in records]
    OUT.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in records),
                    encoding="utf-8")
    print(f"Wrote {len(records)} pending-review synthetic messages to {OUT}")


if __name__ == "__main__":
    main()
