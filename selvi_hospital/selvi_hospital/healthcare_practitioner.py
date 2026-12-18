import re
import frappe
from frappe.model.naming import make_autoname


def autoname_practitioner(doc, method=None):
    practitioner_name = (doc.practitioner_name or "").strip()
    if not practitioner_name:
        parts = [doc.first_name, doc.middle_name, doc.last_name]
        practitioner_name = " ".join(p.strip() for p in parts if p and p.strip())
        doc.practitioner_name = practitioner_name

    # Remove Dr prefix
    practitioner_name = re.sub(
        r"^dr\s*\.?\s*",
        "",
        practitioner_name,
        flags=re.IGNORECASE
    ).strip()

    # Extract first name
    first_name = practitioner_name.split()[0] if practitioner_name else ""
    first_name = re.sub(r"[^A-Za-z0-9]", "", first_name).upper()

    if not first_name:
        frappe.throw("Please enter a valid Practitioner Name.")

    # One global sequence for all practitioners
    sequence = make_autoname("PRACTITIONER-.####").split("-")[-1]

    doc.name = f"{first_name}-{sequence}"


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def practitioner_link_query(doctype, txt, searchfield, start, page_len, filters):
    filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})

    or_filters = []
    if txt:
        or_filters = [
            ["Healthcare Practitioner", "name", "like", f"%{txt}%"],
            ["Healthcare Practitioner", "practitioner_name", "like", f"%{txt}%"]
        ]

    practitioners = frappe.get_list(
        "Healthcare Practitioner",
        filters=filters,
        or_filters=or_filters,
        fields=["name", "practitioner_name"],
        order_by="name asc",
        start=start,
        page_length=page_len
    )

    return [[p.name, p.practitioner_name] for p in practitioners]



# Sort practitioners by the numeric sequence at the end of their ID
@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def practitioner_link_query(doctype, txt, searchfield, start, page_len, filters):
    filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})

    or_filters = []
    if txt:
        or_filters = [
            ["Healthcare Practitioner", "name", "like", f"%{txt}%"],
            ["Healthcare Practitioner", "practitioner_name", "like", f"%{txt}%"]
        ]

    records = frappe.get_list(
        "Healthcare Practitioner",
        filters=filters,
        or_filters=or_filters,
        fields=["name", "practitioner_name"],
        page_length=500
    )

    records.sort(
        key=lambda p: int(p.name.rsplit("-", 1)[-1])
        if p.name.rsplit("-", 1)[-1].isdigit() else 999999
    )

    start = int(start or 0)
    page_len = int(page_len or 20)

    return [
        [p.name, p.practitioner_name]
        for p in records[start:start + page_len]
    ]
