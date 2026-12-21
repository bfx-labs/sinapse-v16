import frappe

PRIVILEGED_ROLES = {"System Manager", "Super Admin", "Accounts Manager", "Nursing Staff"}


def _doctor_practitioner(user):
    if not user or user == "Administrator":
        return None
    roles = set(frappe.get_roles(user))
    if roles & PRIVILEGED_ROLES:
        return None
    if "Doctor" in roles:
        return frappe.db.get_value("Healthcare Practitioner", {"user_id": user}, "name")
    return None


def healthcare_practitioner_query(user=None):
    user = user or frappe.session.user
    roles = set(frappe.get_roles(user))
    if user != "Administrator" and not (roles & PRIVILEGED_ROLES) and "Doctor" in roles:
        prac = _doctor_practitioner(user)
        if prac:
            return f"`tabHealthcare Practitioner`.name = {frappe.db.escape(prac)}"
        return "1=0"
    return ""


def patient_appointment_query(user=None):
    user = user or frappe.session.user
    roles = set(frappe.get_roles(user))
    if user != "Administrator" and not (roles & PRIVILEGED_ROLES) and "Doctor" in roles:
        prac = _doctor_practitioner(user)
        if prac:
            return f"IFNULL(`tabPatient Appointment`.practitioner, '') = {frappe.db.escape(prac)}"
        return "1=0"
    return ""


def patient_encounter_query(user=None):
    user = user or frappe.session.user
    roles = set(frappe.get_roles(user))
    if user != "Administrator" and not (roles & PRIVILEGED_ROLES) and "Doctor" in roles:
        prac = _doctor_practitioner(user)
        if prac:
            return f"IFNULL(`tabPatient Encounter`.practitioner, '') = {frappe.db.escape(prac)}"
        return "1=0"
    return ""
