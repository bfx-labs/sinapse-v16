import frappe
from frappe import _


ALLOWED_ROLES = {"System Manager", "Super Admin"}


def _can_delete_cancelled_invoice(user):
    if user == "Administrator":
        return True
    roles = set(frappe.get_roles(user))
    return bool(roles & ALLOWED_ROLES)


@frappe.whitelist()
def delete_cancelled_sales_invoice(invoice_name):
    user = frappe.session.user
    if not _can_delete_cancelled_invoice(user):
        frappe.throw(_("Only Administrator, Super Admin, or System Manager can delete cancelled invoices."), frappe.PermissionError)

    if not invoice_name or not frappe.db.exists("Sales Invoice", invoice_name):
        frappe.throw(_("Sales Invoice {0} not found.").format(invoice_name))

    doc = frappe.get_doc("Sales Invoice", invoice_name)
    if doc.docstatus != 2:
        frappe.throw(_("Only Cancelled Sales Invoices (docstatus = 2) can be deleted using this action."))

    # 1. Cancel and delete linked Payment Entries referencing this Sales Invoice
    pe_parents = frappe.get_all(
        "Payment Entry Reference",
        filters={"reference_doctype": "Sales Invoice", "reference_name": invoice_name},
        pluck="parent",
    )
    for pe_name in sorted(set(pe_parents or [])):
        if not frappe.db.exists("Payment Entry", pe_name):
            continue
        pe_doc = frappe.get_doc("Payment Entry", pe_name)
        if pe_doc.docstatus == 1:
            pe_doc.cancel()
        frappe.delete_doc("Payment Entry", pe_name, force=True, ignore_permissions=True)

    # 2. Remove Payment Ledger Entries tied to this Sales Invoice as voucher or against_voucher
    frappe.db.sql(
        "DELETE FROM `tabPayment Ledger Entry` WHERE (voucher_type = 'Sales Invoice' AND voucher_no = %s) OR (against_voucher_type = 'Sales Invoice' AND against_voucher_no = %s)",
        (invoice_name, invoice_name),
    )

    # 3. Remove GL Entries and Stock Ledger Entries tied to this Sales Invoice
    frappe.db.sql(
        "DELETE FROM `tabGL Entry` WHERE voucher_type = 'Sales Invoice' AND voucher_no = %s",
        (invoice_name,),
    )
    frappe.db.sql(
        "DELETE FROM `tabStock Ledger Entry` WHERE voucher_type = 'Sales Invoice' AND voucher_no = %s",
        (invoice_name,),
    )

    # 4. Delete the cancelled Sales Invoice document
    frappe.delete_doc("Sales Invoice", invoice_name, force=True, ignore_permissions=True)
    frappe.db.commit()

    return {"status": "deleted", "invoice": invoice_name}


def _is_admin_or_super(user):
    if user == "Administrator":
        return True
    return "Super Admin" in set(frappe.get_roles(user))


@frappe.whitelist()
def get_today_cash_float(posting_date=None):
    target_date = posting_date or frappe.utils.nowdate()
    existing = frappe.get_all(
        "Pharmacy Opening Change",
        filters={"posting_date": target_date},
        fields=["name", "posting_date", "opening_change"],
        order_by="modified desc",
        limit=1,
    )
    row = existing[0] if existing else None
    sales_rows = frappe.get_all(
        "Sales Invoice",
        filters={"posting_date": target_date, "docstatus": 1},
        fields=["grand_total"],
        limit_page_length=0,
    )
    sales_total = sum((r.get("grand_total") or 0.0) for r in (sales_rows or []))
    opening_amt = float(row["opening_change"]) if row else 0.0
    return {
        "date": str(target_date),
        "docname": row["name"] if row else None,
        "has_entry": bool(row),
        "opening_change": opening_amt,
        "sales_total": float(sales_total),
        "end_of_day_total": float(opening_amt + sales_total),
        "can_edit": _is_admin_or_super(frappe.session.user),
    }


@frappe.whitelist()
def set_today_cash_float(amount, posting_date=None):
    target_date = posting_date or frappe.utils.nowdate()
    amt = float(amount)
    if amt < 0:
        frappe.throw("Opening change amount cannot be negative.")

    existing = frappe.get_all(
        "Pharmacy Opening Change",
        filters={"posting_date": target_date},
        fields=["name"],
        limit=1,
    )
    if existing:
        if not _is_admin_or_super(frappe.session.user):
            frappe.throw("Today's Opening Balance is already set. Only Administrator or Super Admin can edit it.", frappe.PermissionError)
        doc = frappe.get_doc("Pharmacy Opening Change", existing[0]["name"])
        doc.opening_change = amt
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.new_doc("Pharmacy Opening Change")
        doc.posting_date = target_date
        doc.opening_change = amt
        doc.insert(ignore_permissions=True)

    frappe.db.commit()
    return get_today_cash_float(target_date)
