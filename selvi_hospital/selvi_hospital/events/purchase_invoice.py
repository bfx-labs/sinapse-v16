import frappe
from frappe.utils import getdate, add_days, date_diff


def set_due_date_from_bill_date(doc, method=None):
    # If created from a Purchase Receipt and bill_date isn't set,
    # pull posting_date from the first linked Purchase Receipt as bill_date
    if not doc.bill_date and doc.items:
        pr_name = next((d.purchase_receipt for d in doc.items if d.purchase_receipt), None)
        if pr_name:
            pr_date = frappe.db.get_value("Purchase Receipt", pr_name, "posting_date")
            if pr_date:
                doc.bill_date = pr_date

    # Recalculate due_date from bill_date
    if doc.bill_date:
        bill_dt = getdate(doc.bill_date)
        posting_dt = getdate(doc.posting_date) if doc.posting_date else bill_dt

        if doc.payment_terms_template:
            from erpnext.controllers.accounts_controller import get_payment_terms
            schedule = get_payment_terms(
                doc.payment_terms_template,
                posting_date=doc.bill_date,
                grand_total=doc.grand_total or 0,
                base_grand_total=doc.base_grand_total or 0,
            )
            if schedule:
                doc.set("payment_schedule", [])
                for row in schedule:
                    doc.append("payment_schedule", row)
                doc.due_date = max(getdate(r.due_date) for r in doc.payment_schedule)
        elif doc.due_date:
            credit_days = date_diff(getdate(doc.due_date), posting_dt)
            if credit_days >= 0:
                doc.due_date = add_days(bill_dt, credit_days)
