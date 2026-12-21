import frappe
from frappe.utils import flt, now_datetime, today

DEFAULT_DAYCARE_CHARGES = [
    ("THEATRE-CHG", "Theatre Charges (Incl. CSSD)"),
    ("SICU-CHG", "SICU Charges (Incl. O2)"),
    ("SURGEON-CHG", "Surgeon Charge"),
    ("ASST-SURGEON-CHG", "Asst. Surgeon Charge"),
    ("ANAESTHESIA-CHG", "Anaesthesia Charge"),
    ("ASSIST-CHG", "Assisting Charges"),
    ("IMPLANT-CHG", "Implant (Incl. Rent and Transportation)"),
    ("CARM-CHG", "C-Arm"),
    ("ROOM-CHG", "Room (Incl. Nursing, housekeeping)"),
    ("CONSULT-CHG", "Consultation"),
]


def _add_charge_row(dc, item_code, item_name=None, qty=1.0, rate=0.0):
    if not item_code or not frappe.db.exists("Item", item_code):
        return
    meta = frappe.db.get_value("Item", item_code, ["item_name", "stock_uom"], as_dict=True)
    row = dc.append("items", {})
    row.item_code = item_code
    row.item_name = item_name or (meta.item_name if meta else item_code)
    row.uom = (meta.stock_uom if meta else None) or "Nos"
    row.stock_uom = (meta.stock_uom if meta else None) or "Nos"
    row.quantity = flt(qty) or 1.0
    row.rate = flt(rate)
    row.amount = flt(row.quantity) * flt(row.rate)


@frappe.whitelist()
def get_default_charge_items():
    out = []
    for code, label in DEFAULT_DAYCARE_CHARGES:
        if frappe.db.exists("Item", code):
            uom = frappe.db.get_value("Item", code, "stock_uom") or "Nos"
            out.append({
                "item_code": code,
                "item_name": label,
                "uom": uom,
                "stock_uom": uom,
                "quantity": 1.0,
                "rate": 0.0,
                "amount": 0.0,
            })
    return out


@frappe.whitelist()
def prepare_daycare_from_encounter(encounter_name):
    if not encounter_name or not frappe.db.exists("Patient Encounter", encounter_name):
        frappe.throw("Patient Encounter not found.")

    pe = frappe.get_doc("Patient Encounter", encounter_name)
    dc = frappe.new_doc("Day Care")
    dc.patient = pe.patient
    dc.patient_name = pe.patient_name
    dc.gender = pe.get("patient_sex") or frappe.db.get_value("Patient", pe.patient, "sex")
    dc.mobile = frappe.db.get_value("Patient", pe.patient, "mobile")
    dc.company = pe.company or "Selvi Hospital"
    dc.status = "Admitted"
    dc.room_no = "Day Care Room 1"
    dc.admitted_datetime = now_datetime()
    dc.admission_encounter = pe.name
    dc.practitioner = pe.practitioner
    dc.medical_department = pe.medical_department
    dc.price_list = "Standard Selling"
    dc.currency = "INR"

    for sym in (pe.get("symptoms") or []):
        dc.append("chief_complaint", {"complaint": sym.complaint})
    for diag in (pe.get("diagnosis") or []):
        dc.append("diagnosis", {"diagnosis": diag.diagnosis})

    for med in (pe.get("drug_prescription") or []):
        dc.append("drug_prescription", {
            "drug_code": med.drug_code,
            "drug_name": med.drug_name,
            "dosage": med.dosage,
            "period": med.period,
            "dosage_form": med.dosage_form,
            "comment": med.comment,
        })

    for lab in (pe.get("lab_test_prescription") or []):
        dc.append("lab_test_prescription", {
            "lab_test_code": lab.lab_test_code,
            "lab_test_name": lab.lab_test_name,
            "lab_test_comment": lab.lab_test_comment,
        })

    for proc in (pe.get("procedure_prescription") or []):
        dc.append("procedure_prescription", {
            "procedure": proc.procedure,
            "procedure_name": proc.procedure_name,
            "comments": proc.comments,
        })

    for code, label in DEFAULT_DAYCARE_CHARGES:
        _add_charge_row(dc, code, item_name=label, qty=1.0, rate=0.0)

    dc.total = 0.0
    return dc.as_dict()


@frappe.whitelist()
def link_encounter_daycare(encounter_name, daycare_name):
    if encounter_name and daycare_name and frappe.db.exists("Patient Encounter", encounter_name) and frappe.db.exists("Day Care", daycare_name):
        frappe.db.set_value("Patient Encounter", encounter_name, "custom_day_care", daycare_name, update_modified=False)
        frappe.db.commit()
    return {"ok": True}


@frappe.whitelist()
def create_invoice_on_submit(daycare_name):
    if not daycare_name or not frappe.db.exists("Day Care", daycare_name):
        frappe.throw("Day Care record not found.")

    dc = frappe.get_doc("Day Care", daycare_name)
    if dc.docstatus != 1:
        frappe.throw("Please Submit the Day Care document first.")

    if dc.sales_invoice and frappe.db.exists("Sales Invoice", dc.sales_invoice):
        return dc.sales_invoice

    customer = frappe.db.get_value("Patient", dc.patient, "customer")
    if not customer:
        frappe.throw(f"No Customer linked to Patient {dc.patient}.")

    si = frappe.new_doc("Sales Invoice")
    si.patient = dc.patient
    si.patient_name = dc.patient_name
    si.customer = customer
    si.company = dc.company or "Selvi Hospital"
    si.posting_date = today()
    si.ref_practitioner = dc.practitioner
    si.selling_price_list = dc.price_list or "Standard Selling"
    si.custom_day_care = dc.name

    for row in (dc.items or []):
        if not row.item_code or row.invoiced:
            continue
        if flt(row.rate) <= 0 and flt(row.amount) <= 0:
            continue
        si.append("items", {
            "item_code": row.item_code,
            "item_name": row.item_name or row.item_code,
            "qty": flt(row.quantity) or 1.0,
            "uom": row.uom or "Nos",
            "rate": flt(row.rate),
        })

    if not si.items:
        frappe.throw("Please enter a rate greater than 0 on at least one charge row before submitting.")

    si.set_missing_values()
    si.calculate_taxes_and_totals()
    si.insert(ignore_permissions=True)

    for row in (dc.items or []):
        if not row.invoiced and (flt(row.rate) > 0 or flt(row.amount) > 0):
            frappe.db.set_value("Inpatient Record Item", row.name, "invoiced", 1, update_modified=False)

    discharge_dt = dc.discharge_datetime or now_datetime()
    frappe.db.set_value("Day Care", dc.name, {
        "status": "Discharged",
        "discharge_datetime": discharge_dt,
        "sales_invoice": si.name,
    }, update_modified=False)
    frappe.db.commit()
    return si.name
