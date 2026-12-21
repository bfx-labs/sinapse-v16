import frappe


PURCHASE_RECEIPT_ITEM_COLUMNS = [
    ("item_code", 2),
    ("qty", 1),
    ("stock_qty", 1),
    ("uom", 1),
    ("rate", 1),
    ("expiry_date", 1),
    ("mrp", 1),
    ("batch_no", 1),
    ("discount_percentage", 1),
    ("gst_rate", 1),
    ("amount", 1),
    ("warehouse", 2),
]

PURCHASE_INVOICE_ITEM_COLUMNS = [
    ("item_code", 2),
    ("rate", 1),
    ("qty", 1),
    ("expiry_date", 1),
    ("mrp", 1),
    ("batch_no", 2),
    ("actual_qty", 1),
    ("cgst_rate", 1),
    ("sgst_rate", 1),
    ("discount_percentage", 2),
    ("amount", 2),
    ("warehouse", 2),
]


def ensure_purchase_warehouse_columns():
    """Persist grid columns (including Accepted Warehouse) for both
    Purchase Receipt Item and Purchase Invoice Item."""
    _apply_grid_columns("Purchase Receipt Item", "Purchase Receipt", PURCHASE_RECEIPT_ITEM_COLUMNS)
    _apply_grid_columns("Purchase Invoice Item", "Purchase Invoice", PURCHASE_INVOICE_ITEM_COLUMNS)
    frappe.db.commit()


def _apply_grid_columns(child_dt, parent_dt, columns):
    meta = frappe.get_meta(child_dt)
    for fieldname, width in columns:
        if not meta.has_field(fieldname):
            continue
        _ensure_field_property(child_dt, fieldname, "in_list_view", "Check", "1")
        _ensure_field_property(child_dt, fieldname, "columns", "Int", str(width))

    _ensure_field_property(parent_dt, "set_warehouse", "hidden", "Check", "0")


def _ensure_field_property(doc_type, field_name, prop, prop_type, value):
    ps_name = f"{doc_type}-{field_name}-{prop}"
    if frappe.db.exists("Property Setter", ps_name):
        frappe.db.set_value("Property Setter", ps_name, "value", value)
        return

    frappe.get_doc({
        "doctype": "Property Setter",
        "doctype_or_field": "DocField",
        "doc_type": doc_type,
        "field_name": field_name,
        "property": prop,
        "property_type": prop_type,
        "value": value,
    }).insert(ignore_permissions=True)
