import frappe

def link_vital_signs_to_encounter(doc, method=None):
    if not doc.appointment:
        return

    vital_signs = frappe.get_all(
        "Vital Signs",
        filters={"appointment": doc.appointment},
        fields=["name"],
        order_by="creation desc",
        limit=1,
    )

    if vital_signs:
        frappe.db.set_value(
            "Vital Signs",
            vital_signs[0].name,
            "encounter",
            doc.name,
        )
