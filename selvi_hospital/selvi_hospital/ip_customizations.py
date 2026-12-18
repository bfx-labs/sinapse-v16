import frappe
from frappe.utils import getdate


def _ordinal(day: int) -> str:
    if 11 <= (day % 100) <= 13:
        suffix = "TH"
    else:
        suffix = {1: "ST", 2: "ND", 3: "RD"}.get(day % 10, "TH")
    return f"{day}{suffix}"


def _get_patient_age_gender(patient_name):
    if not patient_name:
        return None, None
    patient = frappe.db.get_value(
        "Patient", patient_name, ["sex", "dob"], as_dict=True
    )
    if not patient:
        return None, None
    age_str = None
    if patient.dob:
        dob = getdate(patient.dob)
        today = getdate()
        years = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        age_str = f"{years}"
    return age_str, patient.sex


def format_review_summary(rows):
    if not rows:
        return ""
    by_month = {}
    notes = []
    for r in rows:
        visit_date = r.get("visit_date") if isinstance(r, dict) else getattr(r, "visit_date", None)
        note = (r.get("note") if isinstance(r, dict) else getattr(r, "note", None)) or ""
        if visit_date:
            d = getdate(visit_date)
            month = d.strftime("%B").upper()
            by_month.setdefault(month, []).append(_ordinal(d.day))
        if note.strip() and note.strip() not in notes:
            notes.append(note.strip())

    parts = [f"{m} {', '.join(days)}" for m, days in by_month.items()]
    if not parts:
        return ""
    reason = f" for {', '.join(notes)}" if notes else ""
    return f"Review on {' and '.join(parts)}{reason}."


def populate_ip_age_gender(doc, method=None):
    age, gender = _get_patient_age_gender(doc.get("patient"))
    if age and not doc.get("patient_age"):
        doc.patient_age = age
    if gender and not doc.get("gender"):
        doc.gender = gender


def populate_ip_bill_summary(doc, method=None):
    ip_ref = doc.get("inpatient_record")
    if ip_ref and frappe.db.exists("Inpatient Record", ip_ref):
        ip_age, ip_gender = frappe.db.get_value(
            "Inpatient Record", ip_ref, ["patient_age", "gender"]
        )
        if ip_age:
            doc.patient_age = ip_age
        if ip_gender:
            doc.gender = ip_gender
    if not doc.get("patient_age") or not doc.get("gender"):
        populate_ip_age_gender(doc)



def _valid_drug_rows(rows):
    valid = []
    for r in rows or []:
        code = r.get("drug_code") if isinstance(r, dict) else getattr(r, "drug_code", None)
        if not code or not frappe.db.exists("Item", code):
            continue
        valid.append({
            "drug_code": code,
            "drug_name": (r.get("drug_name") if isinstance(r, dict) else getattr(r, "drug_name", None)) or code,
            "dosage": r.get("dosage") if isinstance(r, dict) else getattr(r, "dosage", None),
            "period": r.get("period") if isinstance(r, dict) else getattr(r, "period", None),
            "dosage_form": r.get("dosage_form") if isinstance(r, dict) else getattr(r, "dosage_form", None),
            "comment": r.get("comment") if isinstance(r, dict) else getattr(r, "comment", None),
        })
    return valid


def populate_discharge_summary(doc, method=None):
    populate_ip_age_gender(doc)

    ip_ref = doc.get("inpatient_record")
    if ip_ref and frappe.db.exists("Inpatient Record", ip_ref):
        ip = frappe.get_doc("Inpatient Record", ip_ref)
        if not doc.get("patient_age") and ip.get("patient_age"):
            doc.patient_age = ip.patient_age
        if not doc.get("gender") and ip.get("gender"):
            doc.gender = ip.gender
        if not doc.get("chief_complaint") and ip.get("chief_complaint"):
            doc.set("chief_complaint", [
                {"complaint": r.complaint} for r in ip.chief_complaint
            ])
        if not doc.get("diagnosis") and ip.get("diagnosis"):
            doc.set("diagnosis", [
                {"diagnosis": r.diagnosis} for r in ip.diagnosis
            ])
        if not doc.get("drug_prescription") and ip.get("drug_prescription"):
            doc.set("drug_prescription", _valid_drug_rows(ip.drug_prescription))
        if not doc.get("custom_procedure_done"):
            proc_note = ip.get("custom_procedure_note")
            if proc_note:
                doc.custom_procedure_done = proc_note
            elif ip.get("procedure_prescription"):
                procs = [r.procedure for r in ip.procedure_prescription if r.procedure]
                if procs:
                    doc.custom_procedure_done = ", ".join(procs)

    # Consolidate Follow-up Schedule & Notes from Discharge Summary or latest Encounter
    rows = doc.get("custom_follow_up_schedule") or []
    if not rows and doc.get("patient"):
        enc = frappe.get_all(
            "Patient Encounter",
            filters={"patient": doc.patient},
            order_by="encounter_date desc, creation desc",
            limit=1,
            pluck="name",
        )
        if enc:
            enc_doc = frappe.get_doc("Patient Encounter", enc[0])
            rows = enc_doc.get("custom_follow_up_schedule") or []
            if rows:
                doc.set("custom_follow_up_schedule", [
                    {
                        "visit_date": r.visit_date,
                        "item": getattr(r, "item", None),
                        "dosage_route": getattr(r, "dosage_route", None),
                        "doses_per_day": getattr(r, "doses_per_day", None),
                        "note": getattr(r, "note", None),
                    }
                    for r in rows
                ])

    doc.custom_review_summary = format_review_summary(rows)


@frappe.whitelist()
def get_ip_discharge_data(inpatient_record=None, patient=None):
    data = {
        "patient_age": None,
        "gender": None,
        "chief_complaint": [],
        "diagnosis": [],
        "drug_prescription": [],
        "custom_procedure_done": "",
        "custom_follow_up_schedule": [],
        "custom_review_summary": "",
    }
    if inpatient_record and frappe.db.exists("Inpatient Record", inpatient_record):
        ip = frappe.get_doc("Inpatient Record", inpatient_record)
        patient = patient or ip.patient
        data["patient_age"] = ip.get("patient_age")
        data["gender"] = ip.get("gender")
        data["chief_complaint"] = [{"complaint": r.complaint} for r in (ip.get("chief_complaint") or [])]
        data["diagnosis"] = [{"diagnosis": r.diagnosis} for r in (ip.get("diagnosis") or [])]
        data["drug_prescription"] = [
            {
                "drug_code": r.drug_code,
                "drug_name": r.drug_name,
                "dosage": r.dosage,
                "period": r.period,
                "dosage_form": r.dosage_form,
                "comment": r.comment,
            }
            for r in (ip.get("drug_prescription") or [])
        ]
        if ip.get("custom_procedure_note"):
            data["custom_procedure_done"] = ip.custom_procedure_note
        elif ip.get("procedure_prescription"):
            procs = [r.procedure for r in ip.procedure_prescription if r.procedure]
            data["custom_procedure_done"] = ", ".join(procs)

    age, gender = _get_patient_age_gender(patient)
    data["patient_age"] = data["patient_age"] or age
    data["gender"] = data["gender"] or gender

    if patient:
        enc = frappe.get_all(
            "Patient Encounter",
            filters={"patient": patient},
            order_by="encounter_date desc, creation desc",
            limit=1,
            pluck="name",
        )
        if enc:
            enc_doc = frappe.get_doc("Patient Encounter", enc[0])
            rows = enc_doc.get("custom_follow_up_schedule") or []
            data["custom_follow_up_schedule"] = [
                {
                    "visit_date": r.visit_date,
                    "item": getattr(r, "item", None),
                    "dosage_route": getattr(r, "dosage_route", None),
                    "doses_per_day": getattr(r, "doses_per_day", None),
                    "note": getattr(r, "note", None),
                }
                for r in rows
            ]
            data["custom_review_summary"] = format_review_summary(rows)

    return data
