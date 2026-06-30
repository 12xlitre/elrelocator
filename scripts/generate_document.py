#!/usr/bin/env python3
import argparse
import base64
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from pathlib import Path

import fitz


DEFAULT_ENTITY_TYPE_ID = 1038
DEFAULT_PDF_READY_STAGE_ID = "DT1038_14:PDF_READY"
DEFAULT_PDF_ERROR_STAGE_ID = "DT1038_14:PDF_ERROR"

DOC_TYPE_BY_ENUM_ID = {
    334: "MI-T",
    336: "MI-F",
    338: "MI-TIE",
    340: "Declaración entrada",
    342: "RETA",
    344: "Declaración penales",
    346: "Designación representante",
}

DOCUMENTS = {
    "RETA": {
        "template": "templates/RETA.pdf",
        "output_prefix": "reta",
        "timeline_title": "RETA",
    },
    "MI-T": {
        "template": "templates/MI_T.pdf",
        "output_prefix": "mi_t",
        "timeline_title": "MI-T",
        "builder": "mi_t",
    },
    "MI-F": {
        "template": "templates/MI-F.pdf",
        "output_prefix": "mi_f",
        "timeline_title": "MI-F",
        "builder": "mi_f",
    },
    "MI-TIE": {
        "template": "templates/MI_TIE_Шаблон.pdf",
        "output_prefix": "mi_tie",
        "timeline_title": "MI-TIE",
        "builder": "mi_tie",
    },
    "Declaración penales": {
        "template": "templates/Declaración penales — копия.pdf",
        "output_prefix": "declaracion_penales",
        "timeline_title": "Declaración penales",
        "builder": "common",
    },
    "Declaración entrada": {
        "template": "templates/ÓN DE ENTRADA EN TERRITORIO ESPAÑOL editable.pdf",
        "output_prefix": "declaracion_entrada",
        "timeline_title": "Declaración entrada",
        "builder": "entrada",
    },
    "Designación representante": {
        "template": "templates/designacion-de-representante-2.pdf",
        "output_prefix": "designacion_representante",
        "timeline_title": "Designación representante",
        "builder": "designacion",
        "mode": "overlay",
    },
}

DOCUMENTS["RETA"]["builder"] = "common"


def call_bitrix(webhook_url, method, params=None):
    base = webhook_url.rstrip("/") + "/"
    data = urllib.parse.urlencode(params or {}, doseq=True).encode()
    request = urllib.request.Request(base + method + ".json", data=data)
    return request_bitrix_json(request, timeout=30)["result"]


def call_bitrix_json(webhook_url, method, payload):
    base = webhook_url.rstrip("/") + "/"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        base + method + ".json",
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    return request_bitrix_json(request, timeout=60)["result"]


def request_bitrix_json(request, timeout):
    last_error = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.load(response)
            if "error" in payload:
                raise RuntimeError(f"{payload['error']}: {payload.get('error_description', '')}")
            return payload
        except urllib.error.HTTPError as exc:
            if exc.code < 500 and exc.code != 429:
                body = exc.read().decode("utf-8", "replace")
                raise RuntimeError(f"Bitrix HTTP {exc.code}: {body}") from exc
            last_error = exc
            retry_after = exc.headers.get("Retry-After")
            delay = float(retry_after) if retry_after and retry_after.isdigit() else 0.5 * (2**attempt)
        except urllib.error.URLError as exc:
            last_error = exc
            delay = 0.5 * (2**attempt)
        if attempt < 3:
            time.sleep(delay)
    raise RuntimeError(f"Bitrix request failed after retries: {last_error}") from last_error


def clean(value):
    if value in (None, False, "N"):
        return ""
    return str(value).strip()


def split_date(value):
    if not value or value == "N":
        return "", "", ""
    text = str(value)
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d", "%d.%m.%Y"):
        try:
            parsed = datetime.strptime(text, fmt)
            return f"{parsed.day:02d}", f"{parsed.month:02d}", f"{parsed.year:04d}"
        except ValueError:
            pass
    return "", "", ""


def split_nie(value):
    text = re.sub(r"[^0-9A-Za-z]", "", clean(value)).upper()
    if len(text) >= 3:
        return text[:1], text[1:-1], text[-1:]
    return text, "", ""


def full_last_name(item):
    return " ".join(
        part
        for part in (
            clean(item.get("ufCrm_8_APPL_LAST1")),
            clean(item.get("ufCrm_8_APPL_LAST2")),
        )
        if part
    )


def split_person_name(value):
    parts = clean(value).split()
    if len(parts) <= 1:
        return clean(value), ""
    return parts[0], " ".join(parts[1:])


def gender_code(item):
    mapping = {
        348: "H",
        350: "M",
    }
    return mapping.get(item.get("ufCrm8Gender"), "")


def marital_code(item):
    mapping = {
        352: "S",
        354: "C",
        356: "V",
        358: "D",
        360: "SP",
        362: "UH",
    }
    return mapping.get(item.get("ufCrm8Marital"), "")


def reta_marital_value(item):
    # RETA and Declaración penales use one radio group with export values /1../5:
    # S, C, V, D, Sp.
    mapping = {
        352: "/1",  # Soltero/a
        354: "/2",  # Casado/a
        356: "/3",  # Viudo/a
        358: "/4",  # Divorciado/a
        360: "/5",  # Separado/a
    }
    return mapping.get(item.get("ufCrm8Marital"), "/1")


def build_common_applicant_fields(item):
    birth_day, birth_month, birth_year = split_date(item.get("ufCrm8Birthdate"))
    sign_day, sign_month, sign_year = split_date(item.get("ufCrm8SignDate") or date.today().isoformat())
    nie_1, nie_2, nie_3 = split_nie(item.get("ufCrm8Nie"))

    return {
        "FIR_ANYO": sign_year,
        "FIR_DIA": sign_day,
        "FIR_MES": sign_month,
        "DEX_APE1": clean(item.get("ufCrm_8_APPL_LAST1")),
        "DEX_NOMBRE": clean(item.get("ufCrm8ApplName")),
        "DEX_APE2": clean(item.get("ufCrm_8_APPL_LAST2")),
        "DEX_LN": clean(item.get("ufCrm8BirthPlace")),
        "DEX_PAIS": clean(item.get("ufCrm8BirthCountry")),
        "DEX_NACION": clean(item.get("ufCrm8Nationality")),
        "DEX_NIE1": nie_1,
        "DEX_NIE_2": nie_2,
        "DEX_NIE_3": nie_3,
        "TIT PASS": clean(item.get("ufCrm8Passport")),
        "DEX_DIA_NAC": birth_day,
        "DEX_MES_NAC": birth_month,
        "DEX_ANYO_NAC": birth_year,
        "DEX_NP": clean(item.get("ufCrm8FatherName")),
        "DEX_NM": clean(item.get("ufCrm8MotherName")),
        "DEX_DOMIC": clean(item.get("ufCrm8EsAddress")),
        "DEX_NUM": clean(item.get("ufCrm8EsHouse")),
        "DEE_PISO": clean(item.get("ufCrm8EsPiso")),
        "DEX_CP": clean(item.get("ufCrm8EsCp")),
        "DEX_PROV": clean(item.get("ufCrm8EsProvince")),
        "DEX_TFNO": clean(item.get("ufCrm8Phone")),
        "DEX_EMAIL": clean(item.get("ufCrm8Email")),
        "DEX_LOCAL": clean(item.get("ufCrm8EsCity")),
        "DEX_EC": reta_marital_value(item),
    }


def build_entrada_fields(item):
    fields = build_common_applicant_fields(item)
    birth_day, birth_month, birth_year = split_date(item.get("ufCrm8Birthdate"))
    entry_day, entry_month, entry_year = split_date(item.get("ufCrm8EntryDate"))
    sign_day, sign_month, sign_year = split_date(item.get("ufCrm8SignDate") or date.today().isoformat())

    return {
        "Texto1": clean(item.get("ufCrm8ApplName")),
        "Texto2": clean(item.get("ufCrm_8_APPL_LAST1")),
        "Texto3": clean(item.get("ufCrm_8_APPL_LAST2")),
        "Texto4": clean(item.get("ufCrm8Nationality")),
        "Texto5": clean(item.get("ufCrm8Nie")),
        "Texto6": clean(item.get("ufCrm8Passport")),
        "Texto7": birth_day,
        "Texto8": birth_month,
        "Texto9": birth_year,
        "Texto10": clean(item.get("ufCrm8BirthPlace")),
        "Texto11": clean(item.get("ufCrm8BirthCountry")),
        "Texto12": clean(item.get("ufCrm8FatherName")),
        "Texto13": clean(item.get("ufCrm8MotherName")),
        "Texto14": clean(item.get("ufCrm8EsAddress")),
        "Texto15": clean(item.get("ufCrm8EsHouse")),
        "Texto16": clean(item.get("ufCrm8EsPiso")),
        "Texto17": clean(item.get("ufCrm8EsCity")),
        "Texto18": clean(item.get("ufCrm8EsCp")),
        "Texto19": clean(item.get("ufCrm8EsProvince")),
        "Texto20": clean(item.get("ufCrm8Phone")),
        "Texto21": clean(item.get("ufCrm8Email")),
        "Texto22": clean(item.get("ufCrm8RepLegal")),
        "Texto23": clean(item.get("ufCrm8RepLegalDoc")),
        "Texto24": clean(item.get("ufCrm8RepCargo")),
        "Texto25": entry_day,
        "Texto26": entry_month,
        "Texto27": entry_year,
        "Texto28": clean(item.get("ufCrm8EntryFrom")),
        "Texto29": clean(item.get("ufCrm8StayReason")),
        "Texto30": clean(item.get("ufCrm8StayTime")),
        "Texto31": clean(item.get("ufCrm8EsCity")),
        "Texto32": sign_day,
        "Texto33": sign_month,
        "Texto34": sign_year,
        "Texto36": clean(item.get("ufCrm8EsProvince")),
        # Keep checkbox fields unset for now; visual radio/checkbox support is template-specific.
        "Casilla de verificación1": fields["DEX_EC"],
    }


def build_mi_t_fields(item):
    birth_day, birth_month, birth_year = split_date(item.get("ufCrm8Birthdate"))
    sign_day, sign_month, sign_year = split_date(item.get("ufCrm8SignDate") or date.today().isoformat())
    nie_1, nie_2, nie_3 = split_nie(item.get("ufCrm8Nie"))
    rep_first, rep_last = split_person_name(item.get("ufCrm8RepLegal") or item.get("ufCrm8RepName"))

    return {
        "DEX_PASA": clean(item.get("ufCrm8Passport")),
        "DEX_NIE1": nie_1,
        "DEX_NIE_2": nie_2,
        "DEX_NIE_3": nie_3,
        "DEX_APE1": full_last_name(item),
        "DEX_NOMBRE": clean(item.get("ufCrm8ApplName")),
        "DEX_LN": clean(item.get("ufCrm8BirthPlace")),
        "DEX_SEXO": gender_code(item),
        "DEX_EC": marital_code(item),
        "DEX_DIA_NAC": birth_day,
        "DEX_MES_NAC": birth_month,
        "DEX_ANYO_NAC": birth_year,
        "DEX_PAIS": clean(item.get("ufCrm8BirthCountry")),
        "DEX_NACION": clean(item.get("ufCrm8Nationality")),
        "DEX_NP": clean(item.get("ufCrm8FatherName")),
        "DEX_NM": clean(item.get("ufCrm8MotherName")),
        "DEX_DOMIC": clean(item.get("ufCrm8EsAddress")),
        "DEX_NUM": clean(item.get("ufCrm8EsHouse")),
        "DEX_PISO": clean(item.get("ufCrm8EsPiso")),
        "DEX_LOCAL": clean(item.get("ufCrm8EsCity")),
        "DEX_CP": clean(item.get("ufCrm8EsCp")),
        "DEX_PROV": clean(item.get("ufCrm8EsProvince")),
        "DEX_PAISRES": "ESPAÑA",
        "DEX_TFNO": clean(item.get("ufCrm8Phone")),
        "DEX_EMAIL": clean(item.get("ufCrm8Email")),
        "DEE_NOM": clean(item.get("ufCrm8CompName")),
        "DEE_DNI": clean(item.get("ufCrm8CompNif")),
        "DEE_ACT": clean(item.get("ufCrm8CompActivity")),
        "DEE_OCUP": clean(item.get("ufCrm8CompOccup")),
        "DEE_DOMIC": clean(item.get("ufCrm8CompAddress")),
        "DEE_NUM": clean(item.get("ufCrm8CompHouse")),
        "DEE_PISO": clean(item.get("ufCrm8CompPiso")),
        "DEE_LOCAL": clean(item.get("ufCrm8CompCity")),
        "DEE_CP": clean(item.get("ufCrm8CompCp")),
        "DEE_PROV": clean(item.get("ufCrm8CompProv")),
        "DEE_TFNO": clean(item.get("ufCrm8CompPhone")),
        "DEE_EMAIL": clean(item.get("ufCrm8CompEmail")),
        "DEE_RL": clean(item.get("ufCrm8CompRep")),
        "DEE_DNI_RL": clean(item.get("ufCrm8CompRepDoc")),
        "DEE_CARGO": clean(item.get("ufCrm8CompRepCargo")),
        "DEE_NRZE": clean(item.get("ufCrm8CompDisp")),
        "DR_APELLIDOS": rep_last or clean(item.get("ufCrm8RepName")),
        "DR_NOMBRE": rep_first,
        "DR_TFNO": clean(item.get("ufCrm8RepPhone")),
        "DR_EMAIL": clean(item.get("ufCrm8RepEmail")),
        "DR_DNI": clean(item.get("ufCrm8RepLegalDoc") or item.get("ufCrm8RepDoc")),
        "NRC_TITULAR": clean(item.get("ufCrm8Nrc")),
        "FIR_PROV": clean(item.get("ufCrm8EsProvince")),
        "FIR_DIA": sign_day,
        "FIR_MES": sign_month,
        "FIR_ANYO": sign_year,
    }


def build_mi_f_fields(item):
    birth_day, birth_month, birth_year = split_date(item.get("ufCrm8Birthdate"))
    sign_day, sign_month, sign_year = split_date(item.get("ufCrm8SignDate") or date.today().isoformat())
    nie_1, nie_2, nie_3 = split_nie(item.get("ufCrm8Nie"))
    main_nie_1, main_nie_2, main_nie_3 = split_nie(item.get("ufCrm8MainNie"))
    rep_first, rep_last = split_person_name(item.get("ufCrm8RepLegal") or item.get("ufCrm8RepName"))
    family_relation = item.get("ufCrm8FamRel")

    return {
        "DS_PASAP": clean(item.get("ufCrm8Passport")),
        "DS_NIE_1": nie_1,
        "DS_NIE_2": nie_2,
        "DS_NIE_3": nie_3,
        "DS_APE1": full_last_name(item),
        "DS_NOMBRE": clean(item.get("ufCrm8ApplName")),
        "DS_LN": clean(item.get("ufCrm8BirthPlace")),
        "DS_SEXO": gender_code(item),
        "DS_EC": marital_code(item),
        "DS_DIA_NAC": birth_day,
        "DS_MES_NAC": birth_month,
        "DS_ANYO_NAC": birth_year,
        "DS_PAIS": clean(item.get("ufCrm8BirthCountry")),
        "DS_NACION": clean(item.get("ufCrm8Nationality")),
        "DS_NP": clean(item.get("ufCrm8FatherName")),
        "DS_NM": clean(item.get("ufCrm8MotherName")),
        "DS_DOMIC": clean(item.get("ufCrm8EsAddress")),
        "DS_NUM": clean(item.get("ufCrm8EsHouse")),
        "DS_PISO": clean(item.get("ufCrm8EsPiso")),
        "DS_LOCAL": clean(item.get("ufCrm8EsCity")),
        "DS_CP": clean(item.get("ufCrm8EsCp")),
        "DS_PROV": clean(item.get("ufCrm8EsProvince")),
        "DS_PAISRES": "ESPAÑA",
        "DS_TFNO_FIJO": clean(item.get("ufCrm8Phone")),
        "DS_EMAIL": clean(item.get("ufCrm8Email")),
        "DS_RL": clean(item.get("ufCrm8RepLegal")),
        "DS_DNI": clean(item.get("ufCrm8RepLegalDoc")),
        "DS_CONY": family_relation == 364,
        "DS_PAREJA": family_relation == 366,
        "DS_M18": family_relation == 368,
        "DS_MAY18": family_relation == 370,
        "DS_AC": family_relation == 372,
        "DFD_NUMREG": clean(item.get("ufCrm8MainRegnum")),
        "DFD_PASAP": clean(item.get("ufCrm8MainPass")),
        "DFD_NIE_1": main_nie_1,
        "DFD_NIE_2": main_nie_2,
        "DFD_NIE_3": main_nie_3,
        "DFD_APE1": clean(item.get("ufCrm8MainLast")),
        "DFD_NOMBRE": clean(item.get("ufCrm8MainName")),
        "DR_APELLIDOS": rep_last or clean(item.get("ufCrm8RepName")),
        "DR_NRS": rep_first,
        "DR_TFNO": clean(item.get("ufCrm8RepPhone")),
        "DR_EMAIL": clean(item.get("ufCrm8RepEmail")),
        "DR_DNI": clean(item.get("ufCrm8RepLegalDoc") or item.get("ufCrm8RepDoc")),
        "NRC_FAMILIAR": clean(item.get("ufCrm8Nrc")),
        "FIR_PROV": clean(item.get("ufCrm8EsProvince")),
        "FIR_DIA": sign_day,
        "FIR_MES": sign_month,
        "FIR_ANYO": sign_year,
    }


def build_mi_tie_fields(item):
    birth_day, birth_month, birth_year = split_date(item.get("ufCrm8Birthdate"))
    sign_day, sign_month, sign_year = split_date(item.get("ufCrm8SignDate") or date.today().isoformat())
    nie_1, nie_2, nie_3 = split_nie(item.get("ufCrm8Nie"))
    marital = marital_code(item)
    gender = gender_code(item)

    return {
        "PASAPORTE": clean(item.get("ufCrm8Passport")),
        "NIE": nie_1,
        "NIE_2": nie_2,
        "NIE_3": nie_3,
        "1er Apellido": clean(item.get("ufCrm_8_APPL_LAST1")),
        "2do Apellido": clean(item.get("ufCrm_8_APPL_LAST2")),
        "Nombre": clean(item.get("ufCrm8ApplName")),
        "H": gender == "H",
        "M": gender == "M",
        "S": marital == "S",
        "C": marital == "C",
        "V": marital == "V",
        "D": marital == "D",
        "SP": marital == "SP",
        "Día": birth_day,
        "Mes": birth_month,
        "Año": birth_year,
        "País": clean(item.get("ufCrm8BirthCountry")),
        "Nacionalidad": clean(item.get("ufCrm8Nationality")),
        "Nombre del padre": clean(item.get("ufCrm8FatherName")),
        "Nombre de la madre": clean(item.get("ufCrm8MotherName")),
        "Domicilio en España": clean(item.get("ufCrm8EsAddress")),
        "Numero": clean(item.get("ufCrm8EsHouse")),
        "Piso": clean(item.get("ufCrm8EsPiso")),
        "Localidad": clean(item.get("ufCrm8EsCity")),
        "CP": clean(item.get("ufCrm8EsCp")),
        "Provincia": clean(item.get("ufCrm8EsProvince")),
        "Tf móvil": clean(item.get("ufCrm8Phone")),
        "Email": clean(item.get("ufCrm8Email")),
        "NombreRazón Social": clean(item.get("ufCrm8CompName")),
        "DNI-NIE-PAS": clean(item.get("ufCrm8CompNif")),
        "Domicilio ClPl": clean(item.get("ufCrm8CompAddress")),
        "Numero_2": clean(item.get("ufCrm8CompHouse")),
        "Piso_2": clean(item.get("ufCrm8CompPiso")),
        "Localidad_2": clean(item.get("ufCrm8CompCity")),
        "CP_2": clean(item.get("ufCrm8CompCp")),
        "Provincia_2": clean(item.get("ufCrm8CompProv")),
        "Tf móvil_2": clean(item.get("ufCrm8CompPhone")),
        "Email_2": clean(item.get("ufCrm8CompEmail")),
        "Representante legal en su caso": clean(item.get("ufCrm8CompRep")),
        "DNI-NIE-PAS_2": clean(item.get("ufCrm8CompRepDoc")),
        "Cargo": clean(item.get("ufCrm8CompRepCargo")),
        "NombreRazón Social_2": clean(item.get("ufCrm8RepName")),
        "DNI-NIE-PAS_3": clean(item.get("ufCrm8RepDoc")),
        "Domicilio en España_2": clean(item.get("ufCrm8RepAddress")),
        "Numero_3": clean(item.get("ufCrm8RepHouse")),
        "Piso_3": clean(item.get("ufCrm8RepPiso")),
        "Localidad_3": clean(item.get("ufCrm8RepCity")),
        "CP_3": clean(item.get("ufCrm8RepCp")),
        "Provincia_3": clean(item.get("ufCrm8RepProv")),
        "Tf móvil_3": clean(item.get("ufCrm8RepPhone")),
        "Email_3": clean(item.get("ufCrm8RepEmail")),
        "Provincia_4": clean(item.get("ufCrm8EsProvince")),
        "Día_1": sign_day,
        "Mes_1": sign_month,
        "Año_1": sign_year,
    }


def build_document_fields(item, config):
    if config.get("builder") == "entrada":
        return build_entrada_fields(item)
    if config.get("builder") == "mi_t":
        return build_mi_t_fields(item)
    if config.get("builder") == "mi_f":
        return build_mi_f_fields(item)
    if config.get("builder") == "mi_tie":
        return build_mi_tie_fields(item)
    if config.get("builder") == "designacion":
        return build_designacion_fields(item)
    return build_common_applicant_fields(item)


def checked(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return bool(value)


def field_font_size(widget, value):
    text = clean(value)
    if not text:
        return 9
    estimated = widget.rect.width / max(len(text) * 0.58, 1)
    return max(6, min(9, estimated))


def fill_pdf(template_path, output_path, fields):
    doc = fitz.open(template_path)
    updated_radio_groups = set()
    for page in doc:
        for widget in page.widgets() or []:
            if widget.field_name not in fields:
                continue
            value = fields[widget.field_name]
            if widget.field_type == fitz.PDF_WIDGET_TYPE_TEXT:
                widget.field_value = clean(value)
                widget.text_font = "Helv"
                widget.text_fontsize = field_font_size(widget, value)
                widget.update()
            elif widget.field_type == fitz.PDF_WIDGET_TYPE_CHECKBOX:
                widget.field_value = widget.on_state() if checked(value) else "Off"
                widget.update()
            elif widget.field_type == fitz.PDF_WIDGET_TYPE_RADIOBUTTON:
                target = clean(value)
                if widget.field_name in updated_radio_groups:
                    continue
                if target and widget.on_state() == target:
                    # Updating only the chosen widget avoids rendering every radio option as selected.
                    widget.field_value = target
                    widget.update()
                    updated_radio_groups.add(widget.field_name)
    doc.need_appearances(True)
    doc.bake(widgets=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path, garbage=4, deflate=True)


def draw_text(page, x, y, text, size=8, max_width=None, background=False):
    value = clean(text)
    if not value:
        return
    if max_width:
        rect = fitz.Rect(x, y - size - 1, x + max_width, y + size + 3)
        if background:
            background_width = max_width
            if background == "tight":
                background_width = min(max_width, max(len(value) * size * 0.55 + 3, 8))
            page.draw_rect(
                fitz.Rect(x - 1, y - size - 1, x + background_width + 1, y + 2),
                color=None,
                fill=(1, 1, 1),
                overlay=True,
            )
        page.insert_textbox(
            rect,
            value,
            fontsize=size,
            fontname="helv",
            color=(0, 0, 0),
        )
        return
    rect = fitz.Rect(x, y - size - 1, x + max(len(value) * size * 0.6, 8), y + size + 3)
    if background:
        page.draw_rect(rect, color=None, fill=(1, 1, 1), overlay=True)
    page.insert_text((x, y), value, fontsize=size, fontname="helv", color=(0, 0, 0))


def fill_overlay_pdf(template_path, output_path, fields):
    doc = fitz.open(template_path)
    for entry in fields.get("page1", []):
        if "clear_rect" in entry:
            doc[0].draw_rect(fitz.Rect(*entry["clear_rect"]), color=None, fill=(1, 1, 1), overlay=True)
            continue
        draw_text(doc[0], **entry)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path, garbage=4, deflate=True)


def build_designacion_fields(item):
    birth_day, birth_month, birth_year = split_date(item.get("ufCrm8Birthdate"))
    sign_day, sign_month, sign_year = split_date(item.get("ufCrm8SignDate") or date.today().isoformat())
    sign_place = clean(item.get("ufCrm8EsCity"))
    sign_date = ", ".join(part for part in (sign_place, f"{sign_day}/{sign_month}/{sign_year}") if part)

    entries = [
        {"x": 62, "y": 143, "text": item.get("ufCrm8ApplName"), "max_width": 145},
        {"x": 253, "y": 143, "text": item.get("ufCrm_8_APPL_LAST1"), "max_width": 155},
        {"x": 460, "y": 143, "text": item.get("ufCrm_8_APPL_LAST2"), "max_width": 100},
        {"x": 73, "y": 161, "text": item.get("ufCrm8Nationality"), "max_width": 175},
        {"x": 276, "y": 161, "text": item.get("ufCrm8Nie"), "max_width": 125},
        {"x": 456, "y": 161, "text": item.get("ufCrm8Passport"), "max_width": 100},
        {"x": 105, "y": 179, "text": birth_day, "max_width": 28},
        {"x": 148, "y": 179, "text": birth_month, "max_width": 28},
        {"x": 188, "y": 179, "text": birth_year, "max_width": 38},
        {"x": 252, "y": 179, "text": item.get("ufCrm8BirthPlace"), "max_width": 145},
        {"x": 438, "y": 179, "text": item.get("ufCrm8BirthCountry"), "max_width": 110},
        {"x": 140, "y": 198, "text": item.get("ufCrm8FatherName"), "max_width": 70},
        {"x": 318, "y": 198, "text": item.get("ufCrm8MotherName"), "max_width": 85},
        {"x": 96, "y": 214, "text": item.get("ufCrm8EsAddress"), "size": 7, "max_width": 360, "background": True},
        {"x": 486, "y": 214, "text": item.get("ufCrm8EsHouse"), "size": 7, "max_width": 28, "background": True},
        {"x": 535, "y": 214, "text": item.get("ufCrm8EsPiso"), "size": 7, "max_width": 24, "background": True},
        {"x": 80, "y": 233, "text": item.get("ufCrm8EsCity"), "max_width": 255, "background": "tight"},
        {"x": 382, "y": 233, "text": item.get("ufCrm8EsCp"), "max_width": 40, "background": "tight"},
        {"x": 462, "y": 233, "text": item.get("ufCrm8EsProvince"), "max_width": 95, "background": "tight"},
        {"x": 82, "y": 249, "text": item.get("ufCrm8Phone"), "max_width": 165, "background": "tight"},
        {"x": 320, "y": 249, "text": item.get("ufCrm8Email"), "max_width": 225, "background": "tight"},
        {"x": 78, "y": 386, "text": item.get("ufCrm8RepDoc"), "max_width": 125},
        {"x": 285, "y": 386, "text": item.get("ufCrm8RepName"), "max_width": 260},
        {"x": 78, "y": 403, "text": item.get("ufCrm8RepLegal"), "max_width": 130},
        {"x": 270, "y": 410, "text": "", "max_width": 150},
        {"x": 455, "y": 410, "text": "", "max_width": 100},
        {"x": 96, "y": 422, "text": item.get("ufCrm8RepAddress"), "size": 8, "max_width": 365, "background": True},
        {"x": 486, "y": 422, "text": item.get("ufCrm8RepHouse"), "size": 8, "max_width": 28, "background": True},
        {"x": 535, "y": 422, "text": item.get("ufCrm8RepPiso"), "size": 8, "max_width": 24, "background": True},
        {"x": 78, "y": 436, "text": item.get("ufCrm8RepCity"), "max_width": 265, "background": True},
        {"x": 410, "y": 436, "text": item.get("ufCrm8RepCp"), "max_width": 25, "background": True},
        {"x": 505, "y": 436, "text": item.get("ufCrm8RepProv"), "max_width": 55, "background": True},
        {"x": 78, "y": 453, "text": item.get("ufCrm8RepPhone"), "max_width": 180},
        # The template already contains the representative email on this line.
        {"clear_rect": (200, 550, 430, 568)},
        {"x": 250, "y": 544, "text": sign_date, "size": 8, "max_width": 140},
    ]
    return {"page1": entries}


def write_pdf(template_path, output_path, fields, mode):
    if mode == "overlay":
        fill_overlay_pdf(template_path, output_path, fields)
    else:
        fill_pdf(template_path, output_path, fields)


def add_timeline_comment(webhook_url, entity_type_id, item_id, pdf_path, title):
    file_content = base64.b64encode(pdf_path.read_bytes()).decode("ascii")
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return call_bitrix_json(
        webhook_url,
        "crm.timeline.comment.add",
        {
            "fields": {
                "ENTITY_ID": item_id,
                "ENTITY_TYPE": f"dynamic_{entity_type_id}",
                "COMMENT": f"Сформирован заполненный PDF: {title} ({generated_at})",
                "FILES": [[pdf_path.name, file_content]],
            }
        },
    )


def update_item_stage(webhook_url, entity_type_id, item_id, stage_id):
    if not stage_id:
        return None
    return call_bitrix_json(
        webhook_url,
        "crm.item.update",
        {
            "entityTypeId": entity_type_id,
            "id": item_id,
            "fields": {"stageId": stage_id},
        },
    )


def configured_pdf_ready_stage_id():
    return os.environ.get(
        "B24_DOCUMENT_PDF_READY_STAGE_ID",
        os.environ.get("B24_DOCUMENT_SUCCESS_STAGE_ID", DEFAULT_PDF_READY_STAGE_ID),
    ).strip()


def configured_pdf_error_stage_id():
    return os.environ.get(
        "B24_DOCUMENT_PDF_ERROR_STAGE_ID",
        os.environ.get("B24_DOCUMENT_FAILURE_STAGE_ID", DEFAULT_PDF_ERROR_STAGE_ID),
    ).strip()


def try_update_item_stage(webhook_url, entity_type_id, item_id, stage_id):
    try:
        return update_item_stage(webhook_url, entity_type_id, item_id, stage_id)
    except Exception:
        return None


def document_type_from_item(item, explicit_type=None):
    if explicit_type:
        return explicit_type
    value = item.get("ufCrm8DocType")
    doc_type = DOC_TYPE_BY_ENUM_ID.get(value)
    if not doc_type:
        raise RuntimeError(f"Unsupported or empty document type enum id: {value!r}")
    return doc_type


def generate_document(webhook_url, entity_type_id, item_id, doc_type=None, output=None, attach_timeline=False):
    try:
        item = call_bitrix(webhook_url, "crm.item.get", {"entityTypeId": entity_type_id, "id": item_id})["item"]
        resolved_type = document_type_from_item(item, doc_type)
        config = DOCUMENTS.get(resolved_type)
        if not config:
            raise RuntimeError(f"Document type is not implemented yet: {resolved_type}")

        fields = build_document_fields(item, config)
        output_path = Path(output or f"generated/{config['output_prefix']}_item_{item_id}.pdf")
        write_pdf(Path(config["template"]), output_path, fields, config.get("mode", "acroform"))

        comment_id = None
        if attach_timeline:
            comment_id = add_timeline_comment(webhook_url, entity_type_id, item_id, output_path, config["timeline_title"])
            update_item_stage(webhook_url, entity_type_id, item_id, configured_pdf_ready_stage_id())
        return output_path, comment_id, resolved_type
    except Exception:
        if attach_timeline:
            try_update_item_stage(webhook_url, entity_type_id, item_id, configured_pdf_error_stage_id())
        raise


def main():
    parser = argparse.ArgumentParser(description="Generate PDF from Bitrix24 document smart process item.")
    parser.add_argument("--item-id", type=int, required=True)
    parser.add_argument("--doc-type", choices=sorted(DOCUMENTS), default=None)
    parser.add_argument("--output", default=None)
    parser.add_argument("--attach-timeline", action="store_true", help="Attach generated PDF to the smart item timeline.")
    args = parser.parse_args()

    webhook_url = os.environ.get("B24_WEBHOOK_URL")
    if not webhook_url:
        raise SystemExit("Set B24_WEBHOOK_URL before running this script.")
    entity_type_id = int(os.environ.get("B24_DOCUMENT_ENTITY_TYPE_ID", DEFAULT_ENTITY_TYPE_ID))

    output_path, comment_id, doc_type = generate_document(
        webhook_url=webhook_url,
        entity_type_id=entity_type_id,
        item_id=args.item_id,
        doc_type=args.doc_type,
        output=args.output,
        attach_timeline=args.attach_timeline,
    )
    print(f"document_type={doc_type}")
    if comment_id:
        print(f"timeline_comment_id={comment_id}")
    print(output_path)


if __name__ == "__main__":
    main()
