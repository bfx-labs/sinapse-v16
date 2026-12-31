import frappe
from frappe import _

def execute(filters=None):
    filters = filters or {}
    columns = [
        {"label": _("Visit Date"), "fieldname": "visit_date", "fieldtype": "Date", "width": 110},
        {"label": _("Visit Type"), "fieldname": "visit_type", "fieldtype": "Data", "width": 85},
        {"label": _("Patient Type"), "fieldname": "patient_type", "fieldtype": "Data", "width": 100},
        {"label": _("Category"), "fieldname": "patient_category", "fieldtype": "Data", "width": 85},
        {"label": _("Reference"), "fieldname": "reference", "fieldtype": "Dynamic Link", "options": "ref_doctype", "width": 170},
        {"label": _("Patient"), "fieldname": "patient", "fieldtype": "Link", "options": "Patient", "width": 120},
        {"label": _("Patient Name"), "fieldname": "patient_name", "fieldtype": "Data", "width": 170},
        {"label": _("Practitioner"), "fieldname": "practitioner", "fieldtype": "Link", "options": "Healthcare Practitioner", "width": 150},
        {"label": _("Department"), "fieldname": "department", "fieldtype": "Data", "width": 140},
        {"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 100},
    ]
    data = get_data(filters)
    def stats(rows):
        return {
            "total": len(rows),
            "new": sum(1 for r in rows if r.get("patient_type") == "New"),
            "old": sum(1 for r in rows if r.get("patient_type") == "Old"),
            "g": sum(1 for r in rows if r.get("patient_category") == "G"),
            "d": sum(1 for r in rows if r.get("patient_category") == "D"),
            "m": sum(1 for r in rows if r.get("patient_category") == "M"),
        }
    def card(title, s, accent, tint):
        return f"""
        <div style="border:1px solid #e2e8f0; border-top:3px solid {accent}; border-radius:8px; padding:12px 14px; background:var(--card-bg);">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <span style="font-size:11px; color:{accent}; text-transform:uppercase; font-weight:600; background:{tint}; padding:3px 8px; border-radius:6px;">{title}</span>
                <span style="font-size:22px; font-weight:700; color:#334155;">{s['total']}</span>
            </div>
            <div style="border-top:1px solid #f1f5f9; padding-top:8px; display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px; font-size:12px;">
                <span>New: <b>{s['new']}</b> | Old: <b>{s['old']}</b></span>
                <span>G: <b>{s['g']}</b> | D: <b>{s['d']}</b> | M: <b>{s['m']}</b></span>
            </div>
        </div>"""
    all_s = stats(data)
    op_s = stats([r for r in data if r.get("visit_type") == "OP"])
    ip_s = stats([r for r in data if r.get("visit_type") == "IP"])
    message = f"""<div style="display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:12px; margin:8px 0 12px 0;">
        {card("All Visits", all_s, "#64748b", "#f1f5f9")}
        {card("OP Visits", op_s, "#3b82f6", "#eff6ff")}
        {card("IP Visits", ip_s, "#10b981", "#ecfdf5")}
    </div>"""
    return columns, data, message, None, None

def get_first_visit_map(patients):
    if not patients: return {}
    fm = {}
    if frappe.db.exists("DocType", "Patient Encounter"):
        for r in frappe.db.sql("SELECT patient, MIN(encounter_date) AS fd FROM `tabPatient Encounter` WHERE docstatus<2 AND patient IN %(p)s GROUP BY patient", {"p": tuple(patients)}, as_dict=True):
            if r.fd: fm[r.patient] = str(r.fd)
    if frappe.db.exists("DocType", "Inpatient Record"):
        for r in frappe.db.sql("SELECT patient, MIN(DATE(COALESCE(admitted_datetime, scheduled_date, creation))) AS fd FROM `tabInpatient Record` WHERE docstatus<2 AND patient IN %(p)s GROUP BY patient", {"p": tuple(patients)}, as_dict=True):
            if r.fd and (r.patient not in fm or str(r.fd) < fm[r.patient]): fm[r.patient] = str(r.fd)
    return fm

def get_data(filters):
    vt = filters.get("visit_type") or "All Visit Types"
    pt = filters.get("patient_type") or "All Patient Types"
    cat = filters.get("patient_category") or "All Categories"
    fd, td = filters.get("from_date"), filters.get("to_date")
    rows = []
    if (vt.startswith("All") or vt == "OP") and frappe.db.exists("DocType", "Patient Encounter"):
        f = {"docstatus": ["<", 2]}
        if fd and td: f["encounter_date"] = ["between", [fd, td]]
        elif fd: f["encounter_date"] = [">=", fd]
        elif td: f["encounter_date"] = ["<=", td]
        for e in frappe.get_all("Patient Encounter", filters=f, fields=["name","encounter_date","patient","patient_name","practitioner","medical_department","status"]):
            rows.append({"visit_date": e.encounter_date, "visit_type": "OP", "ref_doctype": "Patient Encounter", "reference": e.name, "patient": e.patient, "patient_name": e.patient_name, "practitioner": e.practitioner, "department": e.medical_department, "status": e.status})
    if (vt.startswith("All") or vt == "IP") and frappe.db.exists("DocType", "Inpatient Record"):
        cond, params = ["docstatus < 2"], {}
        if fd and td: cond.append("DATE(COALESCE(admitted_datetime, scheduled_date, creation)) BETWEEN %(fd)s AND %(td)s"); params.update({"fd": fd, "td": td})
        elif fd: cond.append("DATE(COALESCE(admitted_datetime, scheduled_date, creation)) >= %(fd)s"); params["fd"] = fd
        elif td: cond.append("DATE(COALESCE(admitted_datetime, scheduled_date, creation)) <= %(td)s"); params["td"] = td
        for ip in frappe.db.sql(f"SELECT name, DATE(COALESCE(admitted_datetime, scheduled_date, creation)) AS visit_date, patient, patient_name, primary_practitioner AS practitioner, medical_department AS department, status FROM `tabInpatient Record` WHERE {' AND '.join(cond)}", params, as_dict=True):
            rows.append({"visit_date": ip.visit_date, "visit_type": "IP", "ref_doctype": "Inpatient Record", "reference": ip.name, "patient": ip.patient, "patient_name": ip.patient_name, "practitioner": ip.practitioner, "department": ip.department, "status": ip.status})
    pts = list({r["patient"] for r in rows if r.get("patient")})
    fmap = get_first_visit_map(pts)
    cmap = {r.name: (r.custom_patient_category or "") for r in frappe.get_all("Patient", filters={"name": ["in", pts]}, fields=["name", "custom_patient_category"])} if pts and frappe.db.has_column("Patient", "custom_patient_category") else {}
    out = []
    for r in rows:
        p, vd = r.get("patient"), str(r.get("visit_date") or "")
        r["patient_type"] = "New" if (fmap.get(p) and vd == fmap.get(p)) else "Old"
        r["patient_category"] = cmap.get(p, "")
        if not pt.startswith("All") and r["patient_type"] != pt: continue
        if not cat.startswith("All") and r["patient_category"] != cat: continue
        out.append(r)
    out.sort(key=lambda r: str(r.get("visit_date") or ""), reverse=True)
    return out
