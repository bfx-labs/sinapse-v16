import frappe
from frappe.utils import flt


def get_true_batch_ledger_qty(batch_no, warehouse=None):
    """Compute exact live batch quantity from submitted Serial and Batch Entries
    and legacy Stock Ledger Entries (ignoring stale Batch.batch_qty cache and
    never restricting to a single Purchase Receipt)."""
    if not batch_no:
        return 0.0

    wh_clause_sbe = "AND sbe.warehouse = %s" if warehouse else ""
    params_sbe = [batch_no, warehouse] if warehouse else [batch_no]

    sbe_qty = frappe.db.sql(
        f"""
        SELECT COALESCE(SUM(sbe.qty), 0)
        FROM `tabSerial and Batch Entry` sbe
        INNER JOIN `tabSerial and Batch Bundle` sbb ON sbb.name = sbe.parent
        WHERE sbe.batch_no = %s
          AND sbb.docstatus = 1
          AND sbb.is_cancelled = 0
          {wh_clause_sbe}
        """,
        tuple(params_sbe),
    )[0][0]

    wh_clause_sle = "AND warehouse = %s" if warehouse else ""
    params_sle = [batch_no, warehouse] if warehouse else [batch_no]

    legacy_sle_qty = frappe.db.sql(
        f"""
        SELECT COALESCE(SUM(actual_qty), 0)
        FROM `tabStock Ledger Entry`
        WHERE batch_no = %s
          AND is_cancelled = 0
          AND IFNULL(serial_and_batch_bundle, '') = ''
          {wh_clause_sle}
        """,
        tuple(params_sle),
    )[0][0]

    return flt(sbe_qty) + flt(legacy_sle_qty)


def reconcile_all_batches():
    """Sync Batch.batch_qty for every Batch in the database with true ledger totals."""
    batches = frappe.get_all("Batch", fields=["name", "batch_qty"])
    updated = 0
    for b in batches:
        true_qty = get_true_batch_ledger_qty(b["name"])
        if abs(flt(b["batch_qty"]) - flt(true_qty)) > 1e-6:
            frappe.db.set_value("Batch", b["name"], "batch_qty", true_qty, update_modified=False)
            updated += 1
    return updated


def apply_batch_stock_guard():
    """Globally patch ERPNext v16 update_batch_qty / get_batch_current_qty so
    stock deductions always check true total batch stock across all receipts
    and allow clean zeroing out (remaining qty == 0)."""
    from erpnext.stock import serial_batch_bundle as sbb_mod

    if getattr(sbb_mod, "_selvi_batch_guard_applied", False):
        return

    _orig_update_batch_qty = sbb_mod.update_batch_qty

    def _safe_get_batch_current_qty(batch):
        true_qty = get_true_batch_ledger_qty(batch)
        # Keep Batch.batch_qty aligned with live ledger before delta check
        frappe.db.set_value("Batch", batch, "batch_qty", true_qty, update_modified=False)
        return true_qty

    def _safe_update_batch_qty(voucher_type, voucher_no, docstatus, via_landed_cost_voucher=False):
        batches = sbb_mod.get_batchwise_qty(voucher_type, voucher_no)
        if not batches:
            return

        precision = frappe.get_precision("Batch", "batch_qty") or 3
        for batch, qty in batches.items():
            # After on_submit / on_cancel creates/cancels the Serial and Batch Bundle,
            # get_true_batch_ledger_qty already reflects all submitted bundles!
            # Only add/subtract if this voucher's bundle has not yet been counted.
            already_counted = frappe.db.exists(
                "Serial and Batch Bundle",
                {
                    "voucher_type": voucher_type,
                    "voucher_no": voucher_no,
                    "docstatus": 1,
                    "is_cancelled": 0,
                },
            )
            true_total = get_true_batch_ledger_qty(batch)

            if docstatus == 1 and already_counted:
                new_qty = flt(true_total, precision)
            elif docstatus == 2 and not already_counted:
                new_qty = flt(true_total, precision)
            else:
                new_qty = flt(true_total + flt(qty, precision) * (-1 if docstatus == 2 else 1), precision)

            if not via_landed_cost_voucher and new_qty < -0.0001:
                sbb_mod.throw_negative_batch_validation(batch, new_qty)

            if abs(new_qty) <= 0.0001:
                new_qty = 0.0

            frappe.db.set_value("Batch", batch, "batch_qty", new_qty, update_modified=False)

    sbb_mod.get_batch_current_qty = _safe_get_batch_current_qty
    sbb_mod.update_batch_qty = _safe_update_batch_qty
    sbb_mod._selvi_batch_guard_applied = True


@frappe.whitelist()
def get_batch_warehouse_available_qty(batch_no, warehouse="Pharmacy - SH"):
    """Return total available stock for a batch across the entire warehouse."""
    return flt(get_true_batch_ledger_qty(batch_no, warehouse=warehouse))


@frappe.whitelist()
def get_batch_rate_and_mrp(item_code, batch_no=""):
    """Server-side lookup for Stock Entry Rate & MRP without calling frappe.get_attr
    on a Server Script api_method name."""
    if not item_code:
        return {"rate": 0, "mrp": 0.0}

    rate = 0.0
    mrp = 0.0

    if batch_no:
        ss = frappe.db.get_value(
            "Server Script",
            {"api_method": "get_batch_unit_purchase_rate", "disabled": 0},
            "name",
        )
        if ss:
            try:
                res = frappe.get_doc("Server Script", ss).execute_method(
                    item_code=item_code, batch_no=batch_no
                )
                rate = float(res or 0)
            except Exception:
                rate = 0.0

        mrp = float(frappe.db.get_value("Batch", batch_no, "custom_mrp") or 0)

    if rate <= 0 or mrp <= 0:
        cond = "item_code = %s AND docstatus = 1"
        params = [item_code]
        if batch_no:
            cond += " AND batch_no = %s"
            params.append(batch_no)

        pr_row = frappe.db.sql(
            f"""
            SELECT rate, base_rate, valuation_rate, custom_mrp
            FROM `tabPurchase Receipt Item`
            WHERE {cond}
            ORDER BY creation DESC
            LIMIT 1
            """,
            tuple(params),
            as_dict=True,
        )
        if pr_row:
            r = pr_row[0]
            if rate <= 0:
                rate = float(r.get("rate") or r.get("base_rate") or r.get("valuation_rate") or 0)
            if mrp <= 0:
                mrp = float(r.get("custom_mrp") or 0)

    if rate <= 0 or mrp <= 0:
        cond = "item_code = %s AND docstatus = 1"
        params = [item_code]
        if batch_no:
            cond += " AND batch_no = %s"
            params.append(batch_no)

        pi_row = frappe.db.sql(
            f"""
            SELECT rate, base_rate, valuation_rate, custom_mrp
            FROM `tabPurchase Invoice Item`
            WHERE {cond}
            ORDER BY creation DESC
            LIMIT 1
            """,
            tuple(params),
            as_dict=True,
        )
        if pi_row:
            r = pi_row[0]
            if rate <= 0:
                rate = float(r.get("rate") or r.get("base_rate") or r.get("valuation_rate") or 0)
            if mrp <= 0:
                mrp = float(r.get("custom_mrp") or 0)

    if mrp <= 0 or rate <= 0:
        item_vals = frappe.db.get_value(
            "Item", item_code, ["custom_mrp", "last_purchase_rate", "valuation_rate"], as_dict=True
        ) or {}
        if mrp <= 0:
            mrp = float(item_vals.get("custom_mrp") or 0)
        if rate <= 0:
            rate = float(item_vals.get("last_purchase_rate") or item_vals.get("valuation_rate") or 0)

    return {"rate": round(rate), "mrp": mrp}
