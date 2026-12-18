import frappe
from frappe.utils import format_datetime, now_datetime, strip_html


ADMIN_ROLES = {"Administrator", "Super Admin", "System Manager"}
DOCTOR_ROLES = {"Physician", "Doctor", "Healthcare Administrator"} | ADMIN_ROLES
NURSE_ROLES = {"Nursing User", "Nurse", "Healthcare Administrator"} | ADMIN_ROLES


def _user_roles():
    if frappe.session.user == "Administrator":
        return {"Administrator", "Super Admin", "System Manager"}
    return set(frappe.get_roles(frappe.session.user))


@frappe.whitelist()
def get_ip_clinical_notes(inpatient_record):
    if not inpatient_record:
        return {"doctor_notes": [], "nurse_notes": [], "permissions": {}}

    roles = _user_roles()
    can_add_doctor = bool(roles & DOCTOR_ROLES)
    can_add_nurse = bool(roles & NURSE_ROLES)

    notes = frappe.db.sql(
        """
        SELECT
            cn.name,
            cn.clinical_note_type,
            cn.posting_date,
            cn.practitioner,
            hp.practitioner_name,
            cn.user,
            u.full_name AS user_full_name,
            cn.note,
            IFNULL(cn.custom_advice_orders, '') AS advice_orders
        FROM `tabClinical Note` cn
        LEFT JOIN `tabHealthcare Practitioner` hp ON hp.name = cn.practitioner
        LEFT JOIN `tabUser` u ON u.name = cn.user
        WHERE cn.reference_doc = 'Inpatient Record'
          AND cn.reference_name = %s
        ORDER BY cn.posting_date ASC, cn.creation ASC
        """,
        (inpatient_record,),
        as_dict=True,
    )

    doctor_notes = []
    nurse_notes = []
    for row in notes:
        row["formatted_dt"] = format_datetime(row.posting_date, "dd-MM-yyyy hh:mm a") if row.posting_date else ""
        row["recorded_by"] = row.practitioner_name or row.user_full_name or row.user or ""
        if row.clinical_note_type == "Doctor's Instruction":
            doctor_notes.append(row)
        elif row.clinical_note_type == "Nurse's Notes":
            nurse_notes.append(row)

    return {
        "doctor_notes": doctor_notes,
        "nurse_notes": nurse_notes,
        "permissions": {
            "can_add_doctor": can_add_doctor,
            "can_add_nurse": can_add_nurse,
        },
    }


@frappe.whitelist()
def add_ip_clinical_note(inpatient_record, note_type, note_text, advice_orders="", practitioner="", posting_date=None):
    roles = _user_roles()
    if note_type == "Doctor's Instruction" and not (roles & DOCTOR_ROLES):
        frappe.throw("Only Doctors or Administrators can add Doctor's Instructions.", frappe.PermissionError)
    if note_type == "Nurse's Notes" and not (roles & NURSE_ROLES):
        frappe.throw("Only Nursing Staff or Administrators can add Nurse's Notes.", frappe.PermissionError)

    if not strip_html(note_text or "").strip() and not (advice_orders or "").strip():
        frappe.throw("Please enter clinical notes or instructions before saving.")

    ip_doc = frappe.get_doc("Inpatient Record", inpatient_record)

    if not practitioner and note_type == "Doctor's Instruction":
        practitioner = (
            frappe.db.get_value("Healthcare Practitioner", {"user_id": frappe.session.user}, "name")
            or ip_doc.primary_practitioner
            or ""
        )

    doc = frappe.new_doc("Clinical Note")
    doc.patient = ip_doc.patient
    doc.clinical_note_type = note_type
    doc.posting_date = posting_date or now_datetime()
    doc.practitioner = practitioner or None
    doc.user = frappe.session.user
    doc.note = note_text or ""
    doc.custom_advice_orders = advice_orders or ""
    doc.reference_doc = "Inpatient Record"
    doc.reference_name = inpatient_record
    doc.insert(ignore_permissions=True)
    frappe.db.commit()

    return {"status": "ok", "name": doc.name}


@frappe.whitelist()
def get_printable_ip_sheet(inpatient_record, note_type):
    ip_doc = frappe.get_doc("Inpatient Record", inpatient_record)
    patient = frappe.get_doc("Patient", ip_doc.patient)
    data = get_ip_clinical_notes(inpatient_record)
    rows = data["doctor_notes"] if note_type == "Doctor's Instruction" else data["nurse_notes"]

    age_str = ""
    if getattr(patient, "dob", None):
        age_years = frappe.utils.date_diff(frappe.utils.nowdate(), patient.dob) // 365
        age_str = f"{age_years}Y"
    sex_short = (patient.sex or "")[:1].upper()
    age_sex = f"{age_str}/{sex_short}" if age_str and sex_short else (age_str or sex_short)

    sheet_title = "DOCTOR'S INSTRUCTION" if note_type == "Doctor's Instruction" else "NURSE'S NOTES"
    doctor_header = ""
    if note_type == "Doctor's Instruction" and ip_doc.primary_practitioner:
        doc_full = frappe.db.get_value("Healthcare Practitioner", ip_doc.primary_practitioner, "practitioner_name") or ip_doc.primary_practitioner
        doctor_header = f'<div style="text-align:center;font-weight:700;font-size:13px;padding:6px;border-bottom:1px solid #222;">C/S/B {frappe.utils.escape_html(doc_full)}</div>'

    body_rows = ""
    for r in rows:
        dt_parts = (r.get("formatted_dt") or "").split(" ")
        date_part = dt_parts[0] if dt_parts else ""
        time_part = " ".join(dt_parts[1:]) if len(dt_parts) > 1 else ""
        note_html = (r.get("note") or "").replace("\n", "<br>")
        adv_html = (r.get("advice_orders") or "").replace("\n", "<br>")
        adv_block = f'<div style="margin-top:6px;padding-top:4px;border-top:1px dashed #999;"><strong>Adv:</strong><br>{adv_html}</div>' if adv_html else ""
        sig = frappe.utils.escape_html(r.get("recorded_by") or "")

        body_rows += f"""
        <tr>
            <td style="width:115px;vertical-align:top;padding:8px 6px;border-right:1.5px solid #222;border-bottom:1px solid #777;font-size:11.5px;line-height:1.45;">
                <strong>{frappe.utils.escape_html(date_part)}</strong><br>
                <span>{frappe.utils.escape_html(time_part)}</span>
            </td>
            <td style="vertical-align:top;padding:8px 10px;border-bottom:1px solid #777;font-size:12.5px;line-height:1.55;">
                {note_html}
                {adv_block}
                <div style="text-align:right;font-size:10.5px;color:#555;margin-top:4px;">? {sig}</div>
            </td>
        </tr>
        """

    # Fill minimum ruled rows so printed sheet looks clean even with few entries
    min_rows = max(0, 12 - len(rows))
    for _ in range(min_rows):
        body_rows += """
        <tr>
            <td style="height:28px;border-right:1.5px solid #222;border-bottom:1px solid #bbb;">&nbsp;</td>
            <td style="height:28px;border-bottom:1px solid #bbb;">&nbsp;</td>
        </tr>
        """

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>{sheet_title} - {frappe.utils.escape_html(patient.patient_name)}</title>
        <style>
            @page {{ size: A4 portrait; margin: 12mm; }}
            body {{ font-family: Arial, Helvetica, sans-serif; color: #111; margin: 0; }}
            .top-meta {{ display:flex; justify-content:space-between; font-size:12.5px; font-weight:700; margin-bottom:4px; padding:0 4px; }}
            .sheet-box {{ border: 1.5px solid #111; }}
            .hosp-header {{ text-align:center; padding:8px 10px 6px; border-bottom:1.5px solid #111; }}
            .hosp-name {{ font-size:18px; font-weight:800; letter-spacing:0.5px; }}
            .hosp-addr {{ font-size:11px; margin-top:2px; }}
            .sheet-title {{ text-align:center; font-size:14px; font-weight:800; padding:5px; border-bottom:1.5px solid #111; letter-spacing:0.6px; }}
            table {{ width:100%; border-collapse:collapse; }}
            th {{ text-align:left; padding:5px 8px; font-size:12px; border-bottom:1.5px solid #111; border-right:1.5px solid #222; }}
            @media print {{ .no-print {{ display:none; }} }}
        </style>
    </head>
    <body>
        <div class="no-print" style="padding:10px;background:#f3f4f6;border-bottom:1px solid #ddd;text-align:right;">
            <button onclick="window.print()" style="padding:6px 16px;font-weight:600;cursor:pointer;">Print Sheet</button>
        </div>
        <div style="padding:10px;">
            <div class="top-meta">
                <span>{frappe.utils.escape_html(patient.patient_name)} &nbsp;&nbsp; {frappe.utils.escape_html(age_sex)}</span>
                <span>IP No: {frappe.utils.escape_html(ip_doc.name)}</span>
            </div>
            <div class="sheet-box">
                <div class="hosp-header">
                    <div class="hosp-name">SELVI HOSPITAL</div>
                    <div class="hosp-addr">K. Vadamadurai, MTP Road, Coimbatore - 641 017. Cell : 80728 55054</div>
                </div>
                <div class="sheet-title">{sheet_title}</div>
                {doctor_header}
                <table>
                    <thead>
                        <tr>
                            <th style="width:115px;">Date / Time</th>
                            <th style="border-right:none;">Clinical Notes &amp; Instructions</th>
                        </tr>
                    </thead>
                    <tbody>
                        {body_rows}
                    </tbody>
                </table>
            </div>
        </div>
    </body>
    </html>
    """
