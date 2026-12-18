import frappe
from frappe.utils import getdate, today


@frappe.whitelist()
def get_logged_in_doctor_practitioner():
    if frappe.session.user == "Administrator":
        return None

    if "Doctor" not in frappe.get_roles():
        return None

    return frappe.db.get_value(
        "Healthcare Practitioner",
        {"user_id": frappe.session.user},
        "name"
    )


@frappe.whitelist()
def get_doctor_appointment_summary(selected_date=None, diagnosis_note=None):
    practitioner = get_logged_in_doctor_practitioner()

    if not practitioner:
        return {
            "total": 0,
            "upcoming": 0,
            "completed": 0,
            "matching_names": [],
            "upcoming_names": [],
            "completed_names": []
        }

    search_term = (diagnosis_note or "").strip()
    appt_filters = {"practitioner": practitioner}
    appointment_date = None

    if not search_term:
        try:
            appointment_date = getdate(selected_date) if selected_date else getdate(today())
        except (TypeError, ValueError):
            frappe.throw("Invalid appointment date.")
        appt_filters["appointment_date"] = appointment_date

    appointments = frappe.get_all(
        "Patient Appointment",
        filters=appt_filters,
        fields=["name", "status"]
    )

    names = [row.name for row in appointments]

    if names and search_term:
        like_term = f"%{search_term}%"
        matched_appointments = frappe.db.sql(
            """
            SELECT DISTINCT pe.appointment
            FROM `tabPatient Encounter` pe
            INNER JOIN `tabPatient Encounter Diagnosis` ped
                ON ped.parent = pe.name AND ped.parenttype = 'Patient Encounter'
            WHERE pe.appointment IN %(names)s
              AND pe.docstatus < 2
              AND IFNULL(ped.diagnosis, '') LIKE %(like_term)s
            """,
            {"names": tuple(names), "like_term": like_term},
            pluck=True
        )
        matched_set = set(matched_appointments or [])
        appointments = [row for row in appointments if row.name in matched_set]
        names = [row.name for row in appointments]

    completed_names = []
    upcoming_names = []

    if names:
        completed_names = frappe.get_all(
            "Patient Encounter",
            filters={
                "appointment": ["in", names],
                "docstatus": 1
            },
            pluck="appointment"
        )

        completed_names = list(set(completed_names))

        for appointment in appointments:
            if (
                appointment.name not in completed_names
                and appointment.status not in ["Cancelled", "No Show", "Closed"]
            ):
                upcoming_names.append(appointment.name)

    return {
        "selected_date": str(appointment_date) if appointment_date else "",
        "total": len(appointments),
        "upcoming": len(upcoming_names),
        "completed": len(completed_names),
        "matching_names": names,
        "upcoming_names": upcoming_names,
        "completed_names": completed_names
    }
