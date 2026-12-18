import json
import frappe
from erpnext.stock.doctype.purchase_receipt.purchase_receipt import (
    make_purchase_invoice as erpnext_make_purchase_invoice,
)


@frappe.whitelist()
def make_purchase_invoice(source_name, target_doc=None, args=None):
    doc = erpnext_make_purchase_invoice(source_name, target_doc=target_doc, args=args)

    pr_vals = frappe.db.get_value(
        "Purchase Receipt",
        source_name,
        ["custom_bill_no", "posting_date"],
        as_dict=True,
    )
    if pr_vals:
        if pr_vals.get("custom_bill_no") and not doc.get("bill_no"):
            doc.bill_no = pr_vals.get("custom_bill_no")
        if pr_vals.get("posting_date") and not doc.get("bill_date"):
            doc.bill_date = pr_vals.get("posting_date")

    # Ensure each mapped item also carries exact rate and CGST/SGST % from Purchase Receipt Item
    pr_items = {
        r.name: r
        for r in frappe.get_all(
            "Purchase Receipt Item",
            filters={"parent": source_name},
            fields=["name", "rate", "discount_percentage", "custom_cgst", "custom_sgst", "item_tax_rate"],
        )
    }
    for row in doc.get("items") or []:
        src = pr_items.get(row.get("pr_detail"))
        if not src:
            continue
        row.rate = src.rate
        row.price_list_rate = src.rate
        row.discount_percentage = src.discount_percentage or 0
        cgst = frappe.utils.flt(src.custom_cgst)
        sgst = frappe.utils.flt(src.custom_sgst)
        if cgst == 0 and sgst == 0 and src.item_tax_rate:
            try:
                parsed = json.loads(src.item_tax_rate)
                for k, v in parsed.items():
                    if "CGST" in k.upper():
                        cgst = frappe.utils.flt(v)
                    elif "SGST" in k.upper():
                        sgst = frappe.utils.flt(v)
            except Exception:
                pass
        row.custom_cgst = cgst
        row.custom_sgst = sgst

    return doc
