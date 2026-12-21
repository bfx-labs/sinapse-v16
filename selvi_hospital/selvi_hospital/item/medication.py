import frappe


def sync_item_to_medication(doc, method=None):
    if doc.disabled or not doc.custom_is_drug:
        return

    # Do not link the same Item twice
    if frappe.db.exists("Medication Linked Item", {"item": doc.name}):
        return

    valid_forms = set(frappe.get_all("Dosage Form", pluck="name"))
    valid_classes = set(frappe.get_all("Medication Class", pluck="name"))

    form = (
        doc.custom_dosage_form
        if doc.custom_dosage_form in valid_forms
        else "Consumable"
    )

    medication_class = (
        form if form in valid_classes else "Consumable"
    )

    generic_name = (doc.item_name or doc.name).strip()

    # Match existing Medication by exact name, item_code, or generic_name first
    medication_name = None
    for candidate in (doc.name, generic_name):
        if candidate and frappe.db.exists("Medication", candidate):
            medication_name = candidate
            break

    if not medication_name:
        medication_name = frappe.db.get_value(
            "Medication",
            {"generic_name": generic_name},
            "name",
        )

    if medication_name:
        medication = frappe.get_doc("Medication", medication_name)
    else:
        medication = frappe.get_doc({
            "doctype": "Medication",
            "generic_name": generic_name,
            "medication_class": medication_class,
            "dosage_form": form,
            "strength": 0,
            "strength_uom": "Unit",
        })
        medication.insert(ignore_permissions=True)

    medication.append("linked_items", {
        "item": doc.name,
        "custom_item_name": generic_name,
        "item_group": doc.item_group,
        "stock_uom": doc.stock_uom,
    })

    medication.save(ignore_permissions=True)
