import frappe
from frappe.utils import flt
from erpnext.stock.doctype.purchase_receipt.purchase_receipt import (
    make_purchase_invoice as erpnext_make_purchase_invoice,
)


@frappe.whitelist()
def make_purchase_invoice(source_name, target_doc=None, args=None):
    doc = erpnext_make_purchase_invoice(source_name, target_doc=target_doc, args=args)

    pr = frappe.get_doc("Purchase Receipt", source_name)

    # 1. Mirror header bill & discount fields
    if pr.get("custom_bill_no") and not doc.get("bill_no"):
        doc.bill_no = pr.custom_bill_no
    if pr.get("posting_date") and not doc.get("bill_date"):
        doc.bill_date = pr.posting_date

    doc.additional_discount_percentage = flt(pr.additional_discount_percentage)
    doc.discount_amount = flt(pr.discount_amount)
    if pr.meta.has_field("custom_total_before_discount") and doc.meta.has_field("custom_total_before_discount"):
        doc.custom_total_before_discount = flt(pr.get("custom_total_before_discount"))
    if pr.meta.has_field("custom_item_discount_amount") and doc.meta.has_field("custom_item_discount_amount"):
        doc.custom_item_discount_amount = flt(pr.get("custom_item_discount_amount"))

    # 2. Mirror every item row's pricing, discount, free-item flag, and GST fields verbatim
    pr_by_name = {r.name: r for r in pr.items}
    for row in doc.get("items") or []:
        src = pr_by_name.get(row.get("pr_detail"))
        if not src:
            continue

        row.is_free_item = int(src.get("is_free_item") or 0)
        row.price_list_rate = flt(src.price_list_rate)
        row.discount_percentage = flt(src.discount_percentage)
        row.discount_amount = flt(src.discount_amount)
        row.rate = flt(src.rate)
        row.amount = flt(src.amount)

        for fn in (
            "custom_gst_rate",
            "custom_cgst",
            "custom_sgst",
            "custom_amount_before_discount",
            "custom_total_with_gst",
        ):
            if src.meta.has_field(fn) and row.meta.has_field(fn):
                row.set(fn, flt(src.get(fn)))

    # 3. Mirror the taxes table (Input CGST / Input SGST) verbatim
    if pr.taxes:
        doc.set("taxes", [])
        for t in pr.taxes:
            doc.append("taxes", {
                "category": t.category or "Total",
                "add_deduct_tax": t.add_deduct_tax or "Add",
                "charge_type": t.charge_type or "Actual",
                "account_head": t.account_head,
                "description": t.description,
                "rate": flt(t.rate),
                "tax_amount": flt(t.tax_amount),
                "base_tax_amount": flt(t.base_tax_amount or t.tax_amount),
                "total": flt(t.total),
                "base_total": flt(t.base_total or t.total),
            })

    # 4. Mirror summary totals verbatim
    doc.total_taxes_and_charges = flt(pr.total_taxes_and_charges)
    doc.base_total_taxes_and_charges = flt(pr.base_total_taxes_and_charges or pr.total_taxes_and_charges)
    doc.grand_total = flt(pr.grand_total)
    doc.base_grand_total = flt(pr.base_grand_total or pr.grand_total)
    doc.rounded_total = flt(pr.rounded_total)
    doc.base_rounded_total = flt(pr.base_rounded_total or pr.rounded_total)
    doc.rounding_adjustment = flt(pr.rounding_adjustment)

    return doc
