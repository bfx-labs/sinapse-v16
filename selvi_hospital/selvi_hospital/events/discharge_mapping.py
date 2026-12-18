import frappe


FIELD_MAP = {
    "discharge_practitioner": "discharge_practitioner",
    "followup_date": "followup_date",
    "discharge_instructions": "instructions",
    "discharge_note": "advice_on_discharge",
    "discharge_encounter": "admission_encounter",
}


def map_discharge_order_to_summary(doc, method=None):
    ip_name = doc.get("inpatient_record")
    if not ip_name or not frappe.db.exists("Inpatient Record", ip_name):
        return

    ip = frappe.get_doc("Inpatient Record", ip_name)
    for src, target in FIELD_MAP.items():
        val = ip.get(src)
        if val and not doc.get(target):
            doc.set(target, val)
