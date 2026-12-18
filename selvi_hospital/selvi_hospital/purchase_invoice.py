import frappe
from frappe.utils import flt


def calculate_purchase_invoice_totals(doc, method=None):
    buy_total = 0.0
    total_discount = 0.0
    total_cgst = 0.0
    total_sgst = 0.0

    for item in doc.items:
        qty = flt(item.qty)

        buy_rate = flt(item.custom_buy_rate) or flt(item.rate)
        item.custom_buy_rate = buy_rate

        mrp = flt(item.custom_mrp)
        item.custom_amount_mrp = flt(qty * mrp, 2)

        buy_amount = flt(qty * buy_rate, 2)
        item.custom_buy_amount = buy_amount

        discount_percent = flt(item.custom_buy_discount_) or flt(item.discount_percentage)
        discount_amount = flt(buy_amount * discount_percent / 100.0, 2)
        taxable_amount = flt(buy_amount - discount_amount, 2)

        cgst_percent = flt(item.custom_cgst)
        sgst_percent = flt(item.custom_sgst)

        if cgst_percent == 0 and sgst_percent == 0 and item.item_code:
            item_gst = frappe.db.get_value(
                "Item", item.item_code, [f for f in ("custom_cgst_", "custom_sgst_", "custom_cgst", "custom_sgst") if frappe.db.has_column("Item", f)], as_dict=True
            ) or {}
            cgst_percent = flt((item_gst.get("custom_cgst_") or item_gst.get("custom_cgst")))
            sgst_percent = flt((item_gst.get("custom_sgst_") or item_gst.get("custom_sgst")))
            item.custom_cgst = cgst_percent
            item.custom_sgst = sgst_percent

        item.custom_gst = flt(cgst_percent + sgst_percent, 2)

        cgst_amount = flt(taxable_amount * cgst_percent / 100.0, 2)
        sgst_amount = flt(taxable_amount * sgst_percent / 100.0, 2)

        item.custom_buy_net_amount_ = flt(
            taxable_amount + cgst_amount + sgst_amount, 2
        )

        buy_total += buy_amount
        total_discount += discount_amount
        total_cgst += cgst_amount
        total_sgst += sgst_amount

    total_cgst = flt(total_cgst, 2)
    total_sgst = flt(total_sgst, 2)

    doc.custom_buy_total = flt(buy_total, 2)
    doc.custom_total_discount = flt(total_discount, 2)

    # Sync item-wise CGST/SGST into Purchase Taxes and Charges rows so standard & custom totals match
    has_cgst_row = False
    has_sgst_row = False
    for tax in doc.taxes:
        account = (tax.account_head or "").upper()
        if "CGST" in account:
            has_cgst_row = True
            if flt(tax.tax_amount) == 0 and total_cgst > 0:
                tax.charge_type = "Actual"
                tax.tax_amount = total_cgst
        elif "SGST" in account:
            has_sgst_row = True
            if flt(tax.tax_amount) == 0 and total_sgst > 0:
                tax.charge_type = "Actual"
                tax.tax_amount = total_sgst

    if not has_cgst_row and total_cgst > 0:
        doc.append("taxes", {
            "category": "Total",
            "add_deduct_tax": "Add",
            "charge_type": "Actual",
            "account_head": "Input CGST - SH",
            "description": "Input CGST",
            "tax_amount": total_cgst,
        })

    if not has_sgst_row and total_sgst > 0:
        doc.append("taxes", {
            "category": "Total",
            "add_deduct_tax": "Add",
            "charge_type": "Actual",
            "account_head": "Input SGST - SH",
            "description": "Input SGST",
            "tax_amount": total_sgst,
        })

    invoice_cgst = sum(flt(t.tax_amount) for t in doc.taxes if "CGST" in (t.account_head or "").upper()) or total_cgst
    invoice_sgst = sum(flt(t.tax_amount) for t in doc.taxes if "SGST" in (t.account_head or "").upper()) or total_sgst

    doc.custom_cgst = flt(invoice_cgst, 2)
    doc.custom_sgst = flt(invoice_sgst, 2)
    doc.custom_total_gst = flt(invoice_cgst + invoice_sgst, 2)
    doc.custom_buy_net_total_ = flt(
        buy_total - total_discount + invoice_cgst + invoice_sgst, 2
    )
