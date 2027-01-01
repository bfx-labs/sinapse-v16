import frappe
from frappe import _
from frappe.utils import getdate


def execute(filters=None):
    filters = frappe._dict(filters or {})
    today = getdate()

    conditions = [
        "r.parenttype = 'Patient'",
        "r.parentfield = 'custom_follow_up_date'",
    ]
    values = {}

    if filters.get("patient"):
        conditions.append("r.parent = %(patient)s")
        values["patient"] = filters.patient

    if filters.get("from_date"):
        conditions.append("r.next_visit_date >= %(from_date)s")
        values["from_date"] = filters.from_date

    if filters.get("to_date"):
        conditions.append("r.next_visit_date <= %(to_date)s")
        values["to_date"] = filters.to_date

    records = frappe.db.sql(f"""
        SELECT
            r.name AS review_id,
            r.parent AS patient,
            p.patient_name,
            p.mobile,
            r.visited_date,
            r.next_visit_date,
            r.days,
            r.intervals,
            r.custom_item AS item_code,
            r.custom_dosage_route AS dosage_route,
            r.custom_follow_up_note AS follow_up_note,
            r.status AS visit_status,
            r.custom_patient_encounter AS patient_encounter,
            r.custom_follow_up_appointment AS follow_up_appointment,
            pe.practitioner_name AS doctor_name
        FROM `tabReview` r
        INNER JOIN `tabPatient` p ON p.name = r.parent
        LEFT JOIN `tabPatient Encounter` pe ON pe.name = r.custom_patient_encounter
        WHERE {" AND ".join(conditions)}
        ORDER BY r.next_visit_date ASC, p.patient_name ASC, r.idx ASC
    """, values, as_dict=True)

    data = []
    counts = {"Upcoming": 0, "Due Today": 0, "Overdue": 0, "Visited": 0}

    for r in records:
        if not frappe.has_permission("Patient", "read", r.patient):
            continue

        nd = getdate(r.next_visit_date) if r.next_visit_date else None
        is_visited = r.visit_status in ("Visited", "Completed")

        if is_visited:
            f_status = "Visited"
        elif nd and nd < today:
            f_status = "Overdue"
        elif nd and nd == today:
            f_status = "Due Today"
        else:
            f_status = "Upcoming"

        counts[f_status] += 1

        selected_status = filters.get("follow_up_status")
        if selected_status and selected_status != "All" and f_status != selected_status:
            continue

        interval_str = f"{r.days} {r.intervals}" if r.days and r.intervals else ""
        data.append({
            "review_id": r.review_id,
            "patient": r.patient,
            "patient_name": r.patient_name,
            "mobile": r.mobile,
            "visited_date": r.visited_date,
            "next_visit_date": r.next_visit_date,
            "interval": interval_str,
            "item_code": r.item_code or "",
            "dosage_route": r.dosage_route or "",
            "follow_up_note": r.follow_up_note or "",
            "follow_up_status": f_status,
            "visit_status": "Visited" if is_visited else "Not Visited",
            "doctor_name": r.doctor_name or "",
            "patient_encounter": r.patient_encounter or "",
            "follow_up_appointment": r.follow_up_appointment or "",
        })

    columns = [
        {"fieldname": "patient", "label": _("Patient"), "fieldtype": "Link", "options": "Patient", "width": 120},
        {"fieldname": "patient_name", "label": _("Patient Name"), "fieldtype": "Data", "width": 150},
        {"fieldname": "visited_date", "label": _("Visited Date"), "fieldtype": "Date", "width": 110},
        {"fieldname": "next_visit_date", "label": _("Next Visit Date"), "fieldtype": "Date", "width": 115},
        {"fieldname": "follow_up_status", "label": _("Follow-up Status"), "fieldtype": "Data", "width": 120},
        {"fieldname": "visit_status", "label": _("Visit Status"), "fieldtype": "Data", "width": 115},
        {"fieldname": "interval", "label": _("Interval"), "fieldtype": "Data", "width": 90},
        {"fieldname": "item_code", "label": _("Item / Injection"), "fieldtype": "Link", "options": "Item", "width": 155},
        {"fieldname": "dosage_route", "label": _("Dosage / Route"), "fieldtype": "Data", "width": 105},
        {"fieldname": "follow_up_note", "label": _("Note"), "fieldtype": "Data", "width": 150},
        {"fieldname": "doctor_name", "label": _("Doctor"), "fieldtype": "Data", "width": 140},
        {"fieldname": "patient_encounter", "label": _("Patient Encounter"), "fieldtype": "Link", "options": "Patient Encounter", "width": 145},
        {"fieldname": "follow_up_appointment", "label": _("Revisit Appointment"), "fieldtype": "Link", "options": "Patient Appointment", "width": 155},
        {"fieldname": "mobile", "label": _("Mobile"), "fieldtype": "Data", "width": 110},
    ]

    summary = [
        {"label": _("Upcoming"), "value": counts["Upcoming"], "datatype": "Int", "indicator": "Blue"},
        {"label": _("Due Today"), "value": counts["Due Today"], "datatype": "Int", "indicator": "Orange"},
        {"label": _("Overdue"), "value": counts["Overdue"], "datatype": "Int", "indicator": "Red"},
        {"label": _("Visited"), "value": counts["Visited"], "datatype": "Int", "indicator": "Green"},
    ]

    return columns, data, None, None, summary
