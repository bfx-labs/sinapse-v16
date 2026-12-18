import frappe
from frappe.utils import flt


@frappe.whitelist()
def get_supplier_purchase_details(supplier):
    user_roles = set(frappe.get_roles(frappe.session.user))
    if frappe.session.user != "Administrator" and "Super Admin" not in user_roles:
        return {}
    if not supplier:
        return {}

    invoices = frappe.db.sql(
        """
        SELECT
            'Purchase Invoice' AS voucher_type,
            name,
            posting_date,
            bill_no,
            grand_total,
            outstanding_amount,
            status
        FROM `tabPurchase Invoice`
        WHERE supplier = %s AND docstatus = 1
        ORDER BY posting_date DESC, creation DESC
        LIMIT 100
        """,
        (supplier,),
        as_dict=True,
    )

    receipts = frappe.db.sql(
        """
        SELECT
            'Purchase Receipt' AS voucher_type,
            name,
            posting_date,
            supplier_delivery_note AS bill_no,
            grand_total,
            0 AS outstanding_amount,
            status
        FROM `tabPurchase Receipt`
        WHERE supplier = %s AND docstatus = 1
        ORDER BY posting_date DESC, creation DESC
        LIMIT 100
        """,
        (supplier,),
        as_dict=True,
    )

    # Purchased items from Purchase Invoices + standalone Purchase Receipts
    pi_items = frappe.db.sql(
        """
        SELECT
            'Purchase Invoice' AS voucher_type,
            pi.name AS voucher_no,
            pi.posting_date,
            pii.item_code,
            pii.item_name,
            pii.batch_no,
            pii.qty,
            pii.uom,
            pii.rate,
            pii.amount
        FROM `tabPurchase Invoice Item` pii
        INNER JOIN `tabPurchase Invoice` pi ON pi.name = pii.parent
        WHERE pi.supplier = %s AND pi.docstatus = 1
        ORDER BY pi.posting_date DESC, pi.creation DESC, pii.idx ASC
        LIMIT 200
        """,
        (supplier,),
        as_dict=True,
    )

    pr_items = frappe.db.sql(
        """
        SELECT
            'Purchase Receipt' AS voucher_type,
            pr.name AS voucher_no,
            pr.posting_date,
            pri.item_code,
            pri.item_name,
            pri.batch_no,
            pri.qty,
            pri.uom,
            pri.rate,
            pri.amount
        FROM `tabPurchase Receipt Item` pri
        INNER JOIN `tabPurchase Receipt` pr ON pr.name = pri.parent
        WHERE pr.supplier = %s
          AND pr.docstatus = 1
          AND IFNULL(pri.purchase_invoice, '') = ''
          AND NOT EXISTS (
              SELECT 1 FROM `tabPurchase Invoice Item` pii
              WHERE pii.purchase_receipt = pr.name AND pii.docstatus = 1
          )
        ORDER BY pr.posting_date DESC, pr.creation DESC, pri.idx ASC
        LIMIT 200
        """,
        (supplier,),
        as_dict=True,
    )

    total_billed = sum(flt(d.grand_total) for d in invoices)
    total_due = sum(flt(d.outstanding_amount) for d in invoices)
    total_paid = max(total_billed - total_due, 0)

    vouchers = sorted(
        invoices + receipts,
        key=lambda x: str(x.get("posting_date") or ""),
        reverse=True,
    )
    items = sorted(
        pi_items + pr_items,
        key=lambda x: str(x.get("posting_date") or ""),
        reverse=True,
    )

    return {
        "summary": {
            "total_billed": total_billed,
            "total_paid": total_paid,
            "total_due": total_due,
            "invoice_count": len(invoices),
            "receipt_count": len(receipts),
        },
        "vouchers": vouchers,
        "items": items,
    }
