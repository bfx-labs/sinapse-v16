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

    if not doc.bill_date:
        return

    bill_dt = getdate(doc.bill_date)
    posting_dt = getdate(doc.posting_date) if doc.posting_date else bill_dt
    gap = date_diff(posting_dt, bill_dt)

    if gap > 0:
        # Shift due_date backward by the gap between posting_date and bill_date
        if doc.due_date:
            doc.due_date = add_days(getdate(doc.due_date), -gap)

        # Shift any existing payment_schedule rows as well
        for row in (doc.payment_schedule or []):
            if row.due_date:
                row.due_date = add_days(getdate(row.due_date), -gap)
