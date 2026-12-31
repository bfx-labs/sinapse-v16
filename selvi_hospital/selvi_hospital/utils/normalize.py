import frappe

TARGET_FIELDNAMES = {
    "first_name", "middle_name", "last_name", "full_name",
    "patient_name", "practitioner_name", "customer_name", "supplier_name",
    "item_name", "lead_name", "contact_name", "employee_name",
    "company_name", "account_name", "warehouse_name",
    "address_line1", "address_line2", "city", "county", "state",
}

SKIP_DOCTYPES = {
    "DocType", "Custom Field", "Property Setter", "Client Script", "Server Script",
    "Report", "Page", "Workspace", "Workspace Sidebar", "Role", "User",
    "File", "Error Log", "Activity Log", "Comment", "Version", "Communication",
    "Email Queue", "Scheduled Job Type", "Module Def", "Patch Log",
}

def to_title_case(val: str) -> str:
    if not val or not isinstance(val, str):
        return val
    return " ".join(w[:1].upper() + w[1:].lower() for w in val.strip().split())

def normalize_doc_names(doc, method=None):
    if doc.doctype in SKIP_DOCTYPES or getattr(frappe.flags, "in_migrate", False) or getattr(frappe.flags, "in_install", False):
        return

    meta = frappe.get_meta(doc.doctype)
    for df in meta.fields:
        if df.fieldtype not in ("Data", "Small Text"):
            continue
        if df.options in ("Email", "URL", "Phone", "Barcode"):
            continue
        if df.fieldname in TARGET_FIELDNAMES:
            val = doc.get(df.fieldname)
            if val:
                normalized = to_title_case(val)
                if normalized != val:
                    doc.set(df.fieldname, normalized)
