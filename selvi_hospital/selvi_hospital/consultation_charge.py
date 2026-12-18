import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def setup_consultation_fields():
    create_custom_fields({
        "Patient Appointment": [
            {
                "fieldname": "custom_consultation_day",
                "label": "Consultation Day",
                "fieldtype": "Select",
                "options": "New Visit\nRevisit",
                "default": "New Visit",
                "insert_after": "appointment_type",
            }
        ]
    }, update=True)


def set_consultation_billing_item(doc, method=None):
    if frappe.utils.cint(doc.get("custom_no_fee")) == 1:
        doc.billing_item = None
        doc.paid_amount = 0
        doc.invoiced = 0
        if hasattr(doc, "custom_consultation_charge"):
            doc.custom_consultation_charge = 0
        return

    item_map = {
        "New Visit": "OP-Charge",
        "Revisit": "review-charge",
    }

    day = doc.get("custom_consultation_day") or "New Visit"
    doc.custom_consultation_day = day

    item = item_map.get(day)
    if item:
        if not frappe.db.exists("Item", item):
            frappe.throw(f"Consultation billing item {item} does not exist.")
        doc.billing_item = item


# Disable the previous manual-rate override, if it is still registered
# in hooks.py. The standard item billing flow should determine the rate.
def apply_appointment_consultation_charge(doc, method=None):
    pass


def hide_consultation_charge_field():
    frappe.db.set_value(
        "Custom Field",
        {"dt": "Patient Appointment", "fieldname": "custom_consultation_charge"},
        "hidden",
        1
    )
    frappe.clear_cache(doctype="Patient Appointment")


@frappe.whitelist()
def get_appointment_billing_item_and_rate(doc):
    import json
    from healthcare.healthcare.utils import (
        get_appointment_billing_item_and_rate as standard_pricing
    )

    if isinstance(doc, str):
        doc = frappe._dict(json.loads(doc))
    elif isinstance(doc, dict):
        doc = frappe._dict(doc)

    if doc.get("doctype") != "Patient Appointment":
        return standard_pricing(doc)

    if frappe.utils.cint(doc.get("custom_no_fee")) == 1:
        return {
            "service_item": None,
            "practitioner_charge": 0,
        }

    item_map = {
        "New Visit": "OP-Charge",
        "Revisit": "review-charge",
    }

    day = doc.get("custom_consultation_day") or "New Visit"
    item = item_map.get(day)

    if not item:
        return standard_pricing(doc)

    result = {} if day == "Revisit" else standard_pricing(doc)

    currency = "INR"
    if doc.get("company"):
        currency = frappe.db.get_value(
            "Company", doc.company, "default_currency"
        ) or currency

    rate = frappe.db.get_value(
        "Item Price",
        {
            "item_code": item,
            "price_list": "Standard Selling",
            "selling": 1,
            "currency": currency,
        },
        "price_list_rate",
    )

    if rate is None:
        frappe.throw(
            f"No Standard Selling price configured for {item} in {currency}."
        )

    result["service_item"] = item
    result["practitioner_charge"] = rate
    return result
