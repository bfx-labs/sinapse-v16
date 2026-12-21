import frappe
from frappe.utils import flt
from selvi_hospital.sales_invoice import update_overall_discount


def is_gst(value):
    value = str(value or "").upper()
    return any(term in value for term in ("CGST", "SGST", "IGST", "GST"))


def block_sales_invoice_gst(doc, method=None):
    if doc.doctype != "Sales Invoice" or doc.docstatus == 2:
        return

    # Snapshot existing item pricing/discount fields so tax recalculation never resets them.
    row_pricing = {}
    for idx, row in enumerate(doc.get("items") or []):
        row_pricing[idx] = {
            "price_list_rate": flt(row.get("price_list_rate")),
            "discount_percentage": flt(row.get("discount_percentage")),
            "discount_amount": flt(row.get("discount_amount")),
            "rate": flt(row.get("rate")),
        }

    # 1. Keep GST percentage visible as informational text using Item Master template.
    for row in doc.get("items") or []:
        rates = {}
        item_code = row.get("item_code")

        if item_code:
            item = frappe.get_cached_doc("Item", item_code)

            for item_tax in item.get("taxes", []):
                template_name = item_tax.item_tax_template

                if not template_name or not frappe.db.exists("Item Tax Template", template_name):
                    continue

                template = frappe.get_cached_doc("Item Tax Template", template_name)
                template_rates = {
                    tax.tax_type: flt(tax.tax_rate)
                    for tax in template.taxes
                }

                if any(is_gst(account) for account in template_rates):
                    rates = template_rates
                    break

        cgst = next(
            (rate for account, rate in rates.items() if "CGST" in account.upper()), 0
        )
        sgst = next(
            (rate for account, rate in rates.items() if "SGST" in account.upper()), 0
        )

        if cgst or sgst:
            row.custom_gst_rate_display = (
                f"CGST {cgst:g}% + SGST {sgst:g}% (Included in MRP)"
            )

        # Prevent ERPNext from applying Item Master GST rates on this Sales Invoice.
        row.item_tax_template = None
        row.item_tax_rate = "{}"

    # 2. Remove GST tax rows while retaining any non-GST charges.
    remaining_taxes = [
        tax for tax in (doc.get("taxes") or [])
        if not (
            is_gst(tax.get("account_head"))
            or is_gst(tax.get("description"))
        )
    ]
    doc.set("taxes", remaining_taxes)

    # 3. Clear GST Sales Taxes and Charges Template so it is not re-fetched.
    template_name = doc.get("taxes_and_charges")
    if template_name and frappe.db.exists("Sales Taxes and Charges Template", template_name):
        template = frappe.get_cached_doc("Sales Taxes and Charges Template", template_name)
        if any(
            is_gst(tax.get("account_head")) or is_gst(tax.get("description"))
            for tax in template.get("taxes", [])
        ):
            doc.taxes_and_charges = None

    # Restore exact item pricing/discount values before recalculating totals.
    for idx, row in enumerate(doc.get("items") or []):
        saved = row_pricing.get(idx)
        if saved:
            row.price_list_rate = saved["price_list_rate"]
            row.discount_percentage = saved["discount_percentage"]
            if saved["discount_percentage"] > 0 and saved["price_list_rate"] > 0:
                row.discount_amount = flt(saved["price_list_rate"] * saved["discount_percentage"] / 100.0)
                row.rate = flt(saved["price_list_rate"] - row.discount_amount)
            else:
                row.discount_amount = saved["discount_amount"]
                row.rate = saved["rate"]

    # 4. Recalculate totals cleanly with zero GST, then clear all item-wise tax tracking.
    doc.set("item_wise_tax_details", [])
    doc._item_wise_tax_details = []
    doc.calculate_taxes_and_totals()

    doc.set("item_wise_tax_details", [])
    doc._item_wise_tax_details = []
    doc.update_item_wise_tax_details = False
    doc.other_charges_calculation = ""

    # 5. Re-apply overall rounding and payable totals on the tax-free Net Total.
    update_overall_discount(doc, method)
