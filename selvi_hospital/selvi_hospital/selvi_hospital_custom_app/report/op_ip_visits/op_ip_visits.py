import frappe
from frappe import _

def execute(filters=None):
    filters = filters or {}
    columns = [
        {"label": _("Visit Date"), "fieldname": "visit_date", "fieldtype": "Date", "width": 110},
        {"label": _("Visit Type"), "fieldname": "visit_type", "fieldtype": "Data", "width": 90},
        {"label": _("Reference"), "fieldname": "reference", "fieldtype": "Dynamic Link", "options": "ref_doctype", "width": 170},
        {"label": _("Patient"), "fieldname": "patient", "fieldtype": "Link", "options": "Patient", "width": 130},
        {"label": _("Patient Name"), "fieldname": "patient_name", "fieldtype": "Data", "width": 180},
        {"label": _("Practitioner"), "fieldname": "practitioner", "fieldtype": "Link", "options": "Healthcare Practitioner", "width": 170},
        {"label": _("Department"), "fieldname": "department", "fieldtype": "Data", "width": 140},
        {"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 110},
    ]
    data = get_data(filters)
    op_cnt = sum(1 for r in data if r.get("visit_type") == "OP")
    ip_cnt = sum(1 for r in data if r.get("visit_type") == "IP")
    summary = [
        {"value": op_cnt, "label": _("OP Visits"), "datatype": "Int", "indicator": "Blue"},
        {"value": ip_cnt, "label": _("IP Visits"), "datatype": "Int", "indicator": "Green"},
        {"value": op_cnt + ip_cnt, "label": _("Total Visits"), "datatype": "Int", "indicator": "Grey"},
    ]
    return columns, data, None, None, summary

def get_data(filters):
    vt = filters.get("visit_type") or "All"
    fd, td = filters.get("from_date"), filters.get("to_date")
    rows = []

    if vt in ("All", "OP") and frappe.db.exists("DocType", "Patient Encounter"):
        f = {"docstatus": ["<", 2]}
        if fd and td: f["encounter_date"] = ["between", [fd, td]]
        elif fd: f["encounter_date"] = [">=", fd]
        elif td: f["encounter_date"] = ["<=", td]
        for e in frappe.get_all("Patient Encounter", filters=f, fields=["name", "encounter_date", "patient", "patient_name", "practitioner", "medical_department", "status"]):
            rows.append({"visit_date": e.encounter_date, "visit_type": "OP", "ref_doctype": "Patient Encounter", "reference": e.name, "patient": e.patient, "patient_name": e.patient_name, "practitioner": e.practitioner, "department": e.medical_department, "status": e.status})

    if vt in ("All", "IP") and frappe.db.exists("DocType", "Inpatient Record"):
        cond, params = ["docstatus < 2"], {}
        if fd and td:
            cond.append("DATE(COALESCE(admitted_datetime, scheduled_date, creation)) BETWEEN %(fd)s AND %(td)s")
            params.update({"fd": fd, "td": td})
        elif fd:
            cond.append("DATE(COALESCE(admitted_datetime, scheduled_date, creation)) >= %(fd)s")
            params["fd"] = fd
        elif td:
            cond.append("DATE(COALESCE(admitted_datetime, scheduled_date, creation)) <= %(td)s")
            params["td"] = td
        for ip in frappe.db.sql(f"SELECT name, DATE(COALESCE(admitted_datetime, scheduled_date, creation)) AS visit_date, patient, patient_name, primary_practitioner AS practitioner, medical_department AS department, status FROM `tabInpatient Record` WHERE {' AND '.join(cond)}", params, as_dict=True):
            rows.append({"visit_date": ip.visit_date, "visit_type": "IP", "ref_doctype": "Inpatient Record", "reference": ip.name, "patient": ip.patient, "patient_name": ip.patient_name, "practitioner": ip.practitioner, "department": ip.department, "status": ip.status})

    rows.sort(key=lambda r: str(r.get("visit_date") or ""), reverse=True)
    return rows
