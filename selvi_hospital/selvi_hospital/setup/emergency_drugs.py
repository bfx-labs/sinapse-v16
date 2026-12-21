import frappe


CHILD_DOCTYPE = "Emergency Drug Prescription"
EMERGENCY_WAREHOUSE = "Emergency Drug - SH"


def ensure_emergency_drug_schema():
    """Idempotently create the Emergency Drug Prescription child DocType
    and attach the 'custom_emergency_drugs' Table field below Medications
    on Patient Encounter and Inpatient Record.
    """
    _ensure_child_doctype()
    _ensure_table_field("Patient Encounter", insert_after="drug_prescription")
    _ensure_table_field("Inpatient Record", insert_after="drug_prescription")
    frappe.db.commit()


def _ensure_child_doctype():
    if frappe.db.exists("DocType", CHILD_DOCTYPE):
        print(f"[setup] DocType already exists: {CHILD_DOCTYPE}")
        return

    doc = frappe.get_doc({
        "doctype": "DocType",
        "name": CHILD_DOCTYPE,
        "module": "Selvi Hospital Custom App",
        "custom": 1,
        "istable": 1,
        "editable_grid": 1,
        "engine": "InnoDB",
        "fields": [
            {
                "fieldname": "drug_code",
                "fieldtype": "Link",
                "label": "Drug Code",
                "options": "Item",
                "in_list_view": 1,
                "reqd": 1,
            },
            {
                "fieldname": "drug_name",
                "fieldtype": "Data",
                "label": "Drug Name",
                "fetch_from": "drug_code.item_name",
                "in_list_view": 1,
                "read_only": 1,
            },
            {
                "fieldname": "dosage",
                "fieldtype": "Link",
                "label": "Dosage",
                "options": "Prescription Dosage",
                "in_list_view": 1,
            },
            {
                "fieldname": "period",
                "fieldtype": "Link",
                "label": "Period",
                "options": "Prescription Duration",
                "in_list_view": 1,
            },
            {
                "fieldname": "dosage_form",
                "fieldtype": "Link",
                "label": "Dosage Form",
                "options": "Dosage Form",
            },
            {
                "fieldname": "quantity",
                "fieldtype": "Float",
                "label": "Quantity",
                "default": "1",
                "in_list_view": 1,
            },
            {
                "fieldname": "warehouse",
                "fieldtype": "Link",
                "label": "Warehouse",
                "options": "Warehouse",
                "default": EMERGENCY_WAREHOUSE,
                "in_list_view": 1,
            },
            {
                "fieldname": "comment",
                "fieldtype": "Small Text",
                "label": "Comment",
            },
        ],
    })
    doc.insert(ignore_permissions=True)
    print(f"[setup] Created child DocType: {CHILD_DOCTYPE}")


def _ensure_table_field(parent_dt, insert_after):
    field_name = f"{parent_dt}-custom_emergency_drugs"
    if frappe.db.exists("Custom Field", field_name):
        print(f"[setup] Custom Field already exists: {field_name}")
        return

    # Fall back if the target DocType does not have 'drug_prescription'
    if not frappe.get_meta(parent_dt).has_field(insert_after):
        insert_after = ""

    cf = frappe.get_doc({
        "doctype": "Custom Field",
        "dt": parent_dt,
        "fieldname": "custom_emergency_drugs",
        "label": "Emergency Drugs",
        "fieldtype": "Table",
        "options": CHILD_DOCTYPE,
        "insert_after": insert_after,
    })
    cf.insert(ignore_permissions=True)
    print(f"[setup] Created Custom Field: {field_name}")
