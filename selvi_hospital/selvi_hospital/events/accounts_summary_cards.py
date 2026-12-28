import frappe
from frappe.utils import flt


@frappe.whitelist()
def get_accounts_dashboard_stats(from_date=None, to_date=None):
    si_conds = ["docstatus = 1", "is_return = 0"]
    pi_conds = ["docstatus = 1", "is_return = 0"]
    pe_conds = ["docstatus = 1"]
    vals = {}

    if from_date:
        si_conds.append("posting_date >= %(from_date)s")
        pi_conds.append("posting_date >= %(from_date)s")
        pe_conds.append("posting_date >= %(from_date)s")
        vals["from_date"] = from_date
    if to_date:
        si_conds.append("posting_date <= %(to_date)s")
        pi_conds.append("posting_date <= %(to_date)s")
        pe_conds.append("posting_date <= %(to_date)s")
        vals["to_date"] = to_date

    outgoing_bills = flt(frappe.db.sql(f"""
        SELECT IFNULL(SUM(base_grand_total), 0)
        FROM `tabSales Invoice`
        WHERE {" AND ".join(si_conds)}
    """, vals)[0][0])

    total_income = flt(frappe.db.sql(f"""
        SELECT IFNULL(SUM(IFNULL(sii.base_net_amount, sii.amount)), 0)
        FROM `tabSales Invoice Item` sii
        INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
        WHERE {" AND ".join(["si." + c for c in si_conds])}
    """, vals)[0][0])

    incoming_bills = flt(frappe.db.sql(f"""
        SELECT IFNULL(SUM(base_grand_total), 0)
        FROM `tabPurchase Invoice`
        WHERE {" AND ".join(pi_conds)}
    """, vals)[0][0])

    total_expense = flt(frappe.db.sql(f"""
        SELECT IFNULL(SUM(IFNULL(pii.base_net_amount, pii.amount)), 0)
        FROM `tabPurchase Invoice Item` pii
        INNER JOIN `tabPurchase Invoice` pi ON pi.name = pii.parent
        WHERE {" AND ".join(["pi." + c for c in pi_conds])}
    """, vals)[0][0])

    incoming_payment = flt(frappe.db.sql(f"""
        SELECT IFNULL(SUM(paid_amount), 0)
        FROM `tabPayment Entry`
        WHERE {" AND ".join(pe_conds + ["payment_type = 'Receive'"])}
    """, vals)[0][0])

    outgoing_payment = flt(frappe.db.sql(f"""
        SELECT IFNULL(SUM(paid_amount), 0)
        FROM `tabPayment Entry`
        WHERE {" AND ".join(pe_conds + ["payment_type = 'Pay'"])}
    """, vals)[0][0])

    mop_rows = frappe.db.sql(f"""
        SELECT
            CASE
                WHEN TRIM(IFNULL(mode_of_payment, '')) IN ('UPI', 'GPay') THEN 'GPay'
                WHEN TRIM(IFNULL(mode_of_payment, '')) = 'Paytm' THEN 'Paytm'
                WHEN TRIM(IFNULL(mode_of_payment, '')) = '' THEN 'Unspecified'
                ELSE TRIM(mode_of_payment)
            END AS mode_of_payment,
            COUNT(*) AS txn_count,
            ROUND(SUM(paid_amount), 2) AS amount
        FROM `tabPayment Entry`
        WHERE {" AND ".join(pe_conds + ["payment_type = 'Receive'"])}
        GROUP BY
            CASE
                WHEN TRIM(IFNULL(mode_of_payment, '')) IN ('UPI', 'GPay') THEN 'GPay'
                WHEN TRIM(IFNULL(mode_of_payment, '')) = 'Paytm' THEN 'Paytm'
                WHEN TRIM(IFNULL(mode_of_payment, '')) = '' THEN 'Unspecified'
                ELSE TRIM(mode_of_payment)
            END
        ORDER BY amount DESC
    """, vals, as_dict=True)

    existing_modes = {row.get("mode_of_payment") for row in mop_rows}
    for required_mode in ("GPay", "Paytm"):
        if required_mode not in existing_modes:
            mop_rows.append({
                "mode_of_payment": required_mode,
                "txn_count": 0,
                "amount": 0.0,
            })

    net_profit = round(total_income - total_expense, 2)

    
    _pr_filters = {"docstatus": 1, "outstanding_amount": [">", 0]}
    if from_date and to_date:
        _pr_filters["posting_date"] = ["between", [from_date, to_date]]
    elif from_date:
        _pr_filters["posting_date"] = [">=", from_date]
    elif to_date:
        _pr_filters["posting_date"] = ["<=", to_date]
    _pending_rows = frappe.get_all("Sales Invoice", filters=_pr_filters, fields=["outstanding_amount"])
    pending_receivable = sum(float(r.outstanding_amount or 0) for r in _pending_rows)
    return {
        "pending_receivable": pending_receivable,
        "total_income": round(total_income, 2),
        "outgoing_bills": round(outgoing_bills, 2),
        "total_expense": round(total_expense, 2),
        "incoming_bills": round(incoming_bills, 2),
        "incoming_payment": round(incoming_payment, 2),
        "outgoing_payment": round(outgoing_payment, 2),
        "net_profit": net_profit,
        "ip_advance_breakdown": _get_ip_advance_breakdown(from_date, to_date),
        "op_payment_breakdown": _get_split_mop_breakdown(from_date, to_date, is_ip=False),
        "ip_payment_breakdown": _get_split_mop_breakdown(from_date, to_date, is_ip=True),
        "ip_advance_only_breakdown": _get_split_mop_breakdown(from_date, to_date, is_ip=True, advance_only=True),
        "mode_of_payment_breakdown": mop_rows,
    }


def _get_ip_advance_breakdown(from_date=None, to_date=None):
    conds = [
        "pe.docstatus = 1",
        "pe.payment_type = 'Receive'",
        "IFNULL(pe.custom_inpatient_record, '') != ''",
    ]
    vals = {}
    if from_date:
        conds.append("pe.posting_date >= %(from_date)s")
        vals["from_date"] = from_date
    if to_date:
        conds.append("pe.posting_date <= %(to_date)s")
        vals["to_date"] = to_date

    rows = frappe.db.sql(f"""
        SELECT
            CASE
                WHEN pe.mode_of_payment IN ('GPay', 'UPI') THEN 'GPay'
                WHEN pe.mode_of_payment = 'Paytm' THEN 'Paytm'
                WHEN pe.mode_of_payment = 'Cash' THEN 'Cash'
                ELSE IFNULL(pe.mode_of_payment, 'Other')
            END AS mode_of_payment,
            COUNT(DISTINCT pe.name) AS txn_count,
            ROUND(SUM(IFNULL(pe.base_paid_amount, pe.paid_amount)), 2) AS amount
        FROM `tabPayment Entry` pe
        WHERE {" AND ".join(conds)}
        GROUP BY mode_of_payment
    """, vals, as_dict=True)

    by_mop = {d.mode_of_payment: {"mode_of_payment": d.mode_of_payment, "txn_count": int(d.txn_count or 0), "amount": float(d.amount or 0)} for d in rows}
    ordered = []
    for key in ("Cash", "GPay", "Paytm"):
        ordered.append(by_mop.get(key, {"mode_of_payment": key, "txn_count": 0, "amount": 0.0}))
    return ordered


def _get_split_mop_breakdown(from_date=None, to_date=None, is_ip=False, advance_only=False):
    conds = [
        "pe.docstatus = 1",
        "pe.payment_type = 'Receive'",
    ]
    if is_ip:
        conds.append("IFNULL(pe.custom_inpatient_record, '') != ''")
    else:
        conds.append("IFNULL(pe.custom_inpatient_record, '') = ''")

    if advance_only:
        conds.append("IFNULL(pe.unallocated_amount, 0) > 0")

    vals = {}
    if from_date:
        conds.append("pe.posting_date >= %(from_date)s")
        vals["from_date"] = from_date
    if to_date:
        conds.append("pe.posting_date <= %(to_date)s")
        vals["to_date"] = to_date

    amt_col = "pe.unallocated_amount" if advance_only else "IFNULL(pe.base_paid_amount, pe.paid_amount)"
    rows = frappe.db.sql(f"""
        SELECT
            CASE
                WHEN pe.mode_of_payment IN ('GPay', 'UPI') THEN 'GPay'
                WHEN pe.mode_of_payment = 'Paytm' THEN 'Paytm'
                WHEN pe.mode_of_payment = 'Cash' THEN 'Cash'
                ELSE IFNULL(pe.mode_of_payment, 'Other')
            END AS mode_of_payment,
            COUNT(DISTINCT pe.name) AS txn_count,
            ROUND(SUM({amt_col}), 2) AS amount
        FROM `tabPayment Entry` pe
        WHERE {" AND ".join(conds)}
        GROUP BY mode_of_payment
    """, vals, as_dict=True)

    by_mop = {
        d.mode_of_payment: {
            "mode_of_payment": d.mode_of_payment,
            "txn_count": int(d.txn_count or 0),
            "amount": float(d.amount or 0),
        }
        for d in rows
    }
    return [
        by_mop.get(k, {"mode_of_payment": k, "txn_count": 0, "amount": 0.0})
        for k in ("Cash", "GPay", "Paytm")
    ]

