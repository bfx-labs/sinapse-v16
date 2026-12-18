import frappe
from frappe import _


def apply_cash_tendered_to_payment_entry(doc, method=None):
    """Calculate Cash to Return when Cash Received is entered."""
    if (doc.mode_of_payment or "").strip() == "Cash":
        paid = frappe.utils.flt(doc.paid_amount)
        tendered = frappe.utils.flt(doc.get("custom_cash_tendered"))
        if tendered > 0:
            doc.custom_change_to_return = max(0.0, tendered - paid)
        else:
            doc.custom_change_to_return = 0.0
    else:
        doc.custom_cash_tendered = 0.0
        doc.custom_change_to_return = 0.0


def _is_purchase_payment(doc):
    if (doc.payment_type or "") == "Pay":
        return True
    if (doc.party_type or "") == "Supplier":
        return True
    for ref in (doc.get("references") or []):
        if (ref.reference_doctype or "") == "Purchase Invoice":
            return True
    return False


def validate_payment_mode_requirements(doc, method=None):
    if getattr(doc, "payment_type", None) == "Receive":
        return
    """Enforce required fields dynamically based on Mode of Payment ONLY for Purchase / Supplier payments."""
    if not _is_purchase_payment(doc):
        return

    mode = (doc.mode_of_payment or "").strip()
    if not mode:
        return

    if mode == "UPI":
        if not (doc.reference_no or "").strip():
            frappe.throw(_("UPI Transaction ID is mandatory when Mode of Payment is UPI."))
        if not doc.reference_date:
            doc.reference_date = doc.posting_date or frappe.utils.today()

    elif mode == "Cash":
        if frappe.utils.flt(doc.get("custom_cash_tendered")) <= 0:
            frappe.throw(_("Cash Received is mandatory when Mode of Payment is Cash."))

    elif mode in ("Credit Card", "Cheque", "Bank Draft", "Wire Transfer"):
        labels = {
            "Credit Card": "Card Approval / Transaction ID",
            "Cheque": "Cheque No",
            "Bank Draft": "Bank Draft / DD No",
            "Wire Transfer": "UTR / Transaction Reference No",
        }
        if not (doc.reference_no or "").strip():
            frappe.throw(_("{0} is mandatory when Mode of Payment is {1}.").format(labels[mode], mode))
        if not doc.reference_date:
            frappe.throw(_("Reference Date is mandatory when Mode of Payment is {0}.").format(mode))


def sync_cash_fields_to_sales_invoice(doc, method=None):
    """Sync Cash Received and Cash to Return from Payment Entry to linked Sales Invoices."""
    is_cancel = method == "on_cancel" or getattr(doc, "docstatus", 0) == 2
    tendered = 0.0 if is_cancel else frappe.utils.flt(doc.get("custom_cash_tendered"))
    change = 0.0 if is_cancel else frappe.utils.flt(doc.get("custom_change_to_return"))

    si_meta = frappe.get_meta("Sales Invoice")
    has_tendered = si_meta.has_field("custom_cash_tendered")
    has_change = si_meta.has_field("custom_change_to_return")
    if not (has_tendered or has_change):
        return

    for ref in (doc.get("references") or []):
        if ref.reference_doctype == "Sales Invoice" and ref.reference_name:
            updates = {}
            if has_tendered:
                updates["custom_cash_tendered"] = tendered
            if has_change:
                updates["custom_change_to_return"] = change
            if updates:
                frappe.db.set_value(
                    "Sales Invoice",
                    ref.reference_name,
                    updates,
                    update_modified=False,
                )


def bypass_receive_transaction_reference(doc, method=None):
    """Allow Payment Type = Receive to save/submit without mandatory UPI/reference_no/reference_date."""
    if getattr(doc, "payment_type", None) != "Receive":
        return
    # Suppress ERPNext core validate_transaction_reference for Receive
    doc.validate_transaction_reference = lambda: None


def populate_encounter_from_sales_invoice(doc, method=None):
    if doc.get("custom_patient_encounter"):
        return
    for ref in (doc.get("references") or []):
        if ref.reference_doctype == "Sales Invoice" and ref.reference_name:
            enc = frappe.db.get_value("Sales Invoice", ref.reference_name, "custom_perscription")
            if not enc:
                enc = frappe.db.get_value(
                    "Sales Invoice Item",
                    {"parent": ref.reference_name, "reference_dt": "Patient Encounter", "reference_dn": ["is", "set"]},
                    "reference_dn",
                )
            if enc:
                doc.custom_patient_encounter = enc
                break
