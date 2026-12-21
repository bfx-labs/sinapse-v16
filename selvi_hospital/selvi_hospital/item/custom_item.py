import frappe

GST_TEMPLATE = "GST - CGST & SGST - SH"
NO_GST_TEMPLATE = "GST - Not Applicable - SH"


def set_item_tax_template(doc, method=None):
    template = GST_TEMPLATE if doc.custom_is_drug else NO_GST_TEMPLATE

    # Respect any manually selected Item Tax Template (e.g., GST 18% - SH)
    # unless the doc has no tax rows yet or custom_is_drug was just toggled.
    if doc.taxes and not doc.is_new() and not doc.has_value_changed("custom_is_drug"):
        return

    if doc.taxes:
        doc.taxes[0].item_tax_template = template
        if len(doc.taxes) > 1:
            doc.set("taxes", [doc.taxes[0]])
    else:
        doc.append("taxes", {
            "item_tax_template": template
        })
