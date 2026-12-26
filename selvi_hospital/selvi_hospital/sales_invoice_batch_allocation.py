import frappe
from frappe import _
from frappe.utils import flt, nowdate, nowtime


def _apply_batch_rate_and_expiry(doc, target_row, batch_no):
    batch = frappe.db.get_value(
        "Batch",
        batch_no,
        ["custom_mrp", "expiry_date"],
        as_dict=True,
    )
    if not batch:
        return

    item_meta = frappe.get_cached_value(
        "Item",
        target_row.item_code,
        ["item_group", "stock_uom", "custom_no_of_qtypacks", "custom_discount"],
        as_dict=True,
    ) or frappe._dict()

    rate = flt(batch.custom_mrp or 0)
    if item_meta.get("stock_uom") == "Nos":
        uom_pack = frappe.db.sql(
            """SELECT MAX(IFNULL(conversion_factor, 0))
               FROM `tabUOM Conversion Detail`
               WHERE parent = %s AND IFNULL(conversion_factor, 0) > 1""",
            (target_row.item_code,),
        )[0][0] or 0
        packing_qty = flt(uom_pack) or (
            flt(item_meta.get("custom_no_of_qtypacks"))
            if item_meta.get("item_group") in ("Tablets", "CAPSULES")
            else 0.0
        )
        if packing_qty > 1:
            conversion_factor = flt(target_row.conversion_factor) or 1.0
            rate = rate * conversion_factor / packing_qty

    if rate <= 0 and flt(target_row.get("custom_mrp")) > 0:
        rate = flt(target_row.get("custom_mrp"))

    if rate > 0:
        discount = min(max(flt(item_meta.get("custom_discount")), 0.0), 100.0)
        discounted_rate = rate * (1.0 - discount / 100.0)
        target_row.custom_mrp = rate
        target_row.price_list_rate = rate
        target_row.discount_percentage = discount
        target_row.rate = discounted_rate

    target_row.custom_expiry_date = batch.expiry_date or None

def _sync_invoice_batches_qty(doc):
    """Reconcile tabBatch.batch_qty from submitted Serial and Batch Bundles for items on this invoice."""
    item_codes = list({r.item_code for r in (doc.get("items") or []) if r.get("item_code")})
    if not item_codes:
        return

    batches = frappe.db.sql("""
        SELECT b.name, b.batch_qty AS cached_qty,
               COALESCE((
                   SELECT SUM(sbbe.qty)
                   FROM `tabSerial and Batch Entry` sbbe
                   JOIN `tabSerial and Batch Bundle` sbb ON sbb.name = sbbe.parent
                   WHERE sbbe.batch_no = b.name AND sbb.docstatus = 1 AND sbb.is_cancelled = 0
               ), 0) AS true_qty
        FROM `tabBatch` b
        WHERE b.item IN %s
    """, [item_codes], as_dict=True)

    for b in batches:
        if abs(flt(b.cached_qty) - flt(b.true_qty)) > 0.0001:
            frappe.db.set_value("Batch", b.name, "batch_qty", flt(b.true_qty), update_modified=False)


def _get_draft_invoice_names(current_name=None):
    """Return all Draft Sales Invoice names so unsubmitted drafts never reserve or block stock."""
    draft_names = frappe.get_all(
        "Sales Invoice",
        filters={"docstatus": 0},
        pluck="name",
    )
    if current_name and current_name not in draft_names:
        draft_names.append(current_name)
    return draft_names


def allocate_sales_invoice_batches(doc, method=None):
    """
    Allocate batch quantities without reserving stock on Draft invoices:
    - Drafts (docstatus == 0) never create or hold Serial and Batch Bundles.
    - Submitting invoices ignore all unsubmitted Draft invoices so the invoice
      being submitted right now gets full priority on available stock.
    - Any item row whose available stock is 0 is removed cleanly.
    """
    if doc.get("is_return") or doc.get("docstatus") == 2:
        return

    if doc.get("docstatus") == 0 and not doc.get("set_posting_time"):
        doc.posting_date = nowdate()
        doc.posting_time = nowtime()

    _sync_invoice_batches_qty(doc)

    from erpnext.stock.doctype.batch.batch import get_available_batches

    settings = frappe.get_single("Stock Settings")
    based_on = settings.get("pick_serial_and_batch_based_on") or "Expiry"

    rows_to_process = list(doc.get("items") or [])
    consumed = {}
    rows_to_remove = []
    removed_messages = []

    old_bundles_to_delete = set(
        doc.flags.get("sales_invoice_old_batch_bundles") or []
    )
    ignored_vouchers = _get_draft_invoice_names(doc.name if not doc.is_new() else None)

    for row in rows_to_process:
        if not row.item_code:
            continue

        item = frappe.get_cached_value(
            "Item",
            row.item_code,
            ["has_batch_no", "has_serial_no"],
            as_dict=True,
        )

        if not item or not item.has_batch_no:
            continue

        if item.has_serial_no:
            frappe.throw(
                _("Automatic batch splitting does not alter serial-tracked items: {0}")
                .format(row.item_code)
            )

        warehouse = row.warehouse or doc.get("set_warehouse")

        if not warehouse:
            warehouses = frappe.get_all(
                "Warehouse",
                filters={"company": doc.company, "is_group": 0},
                pluck="name",
            )
            bins = frappe.get_all(
                "Bin",
                filters={
                    "item_code": row.item_code,
                    "warehouse": ["in", warehouses],
                    "actual_qty": [">", 0],
                },
                fields=["warehouse", "actual_qty"],
                order_by="actual_qty desc",
                limit=1,
            )
            warehouse = bins[0].warehouse if bins else "Pharmacy - SH"

        row.warehouse = warehouse

        conversion_factor = flt(row.conversion_factor) or 1.0
        required_stock_qty = abs(flt(row.qty) * conversion_factor)

        if not required_stock_qty:
            rows_to_remove.append(row)
            continue

        key = (row.item_code, warehouse)

        query_args = frappe._dict({
            "item_code": row.item_code,
            "warehouse": warehouse,
            "qty": 999999999,
            "based_on": based_on,
            "posting_date": doc.posting_date,
            "posting_time": doc.posting_time,
        })
        if ignored_vouchers:
            query_args["ignore_voucher_nos"] = ignored_vouchers

        available = get_available_batches(query_args)
        available = {
            batch_no: max(flt(qty), 0.0)
            for batch_no, qty in (available or {}).items()
            if batch_no and flt(qty) > 0
        }

        already_used = consumed.setdefault(key, {})
        selected_batch = row.get("batch_no")
        old_bundle = row.get("serial_and_batch_bundle")

        if old_bundle and frappe.db.exists("Serial and Batch Bundle", old_bundle):
            old_docstatus = frappe.db.get_value(
                "Serial and Batch Bundle", old_bundle, "docstatus"
            )
            if old_docstatus == 0:
                old_bundles_to_delete.add(old_bundle)

        row.serial_and_batch_bundle = None

        allocations = []
        remaining = required_stock_qty

        if selected_batch and selected_batch in available:
            selected_available = max(
                available[selected_batch] - already_used.get(selected_batch, 0.0),
                0.0,
            )
            selected_qty = min(remaining, selected_available)
            if selected_qty > 0:
                allocations.append((selected_batch, selected_qty))
                remaining -= selected_qty

        for batch_no, batch_available in available.items():
            if remaining <= 0.000001:
                break
            if batch_no == selected_batch:
                continue

            usable_qty = max(
                batch_available - already_used.get(batch_no, 0.0),
                0.0,
            )
            if usable_qty <= 0:
                continue

            allocated_qty = min(remaining, usable_qty)
            allocations.append((batch_no, allocated_qty))
            remaining -= allocated_qty

        if not allocations:
            rows_to_remove.append(row)
            removed_messages.append(
                _("{0} (0 stock available - row removed)").format(row.item_code)
            )
            continue

        if remaining > 0.000001:
            allocated_total = required_stock_qty - remaining
            removed_messages.append(
                _("{0}: adjusted from {1} to available stock {2}").format(
                    row.item_code, required_stock_qty, allocated_total
                )
            )

        merged_allocations = []
        merged_index = {}
        for b_no, b_qty in allocations:
            if b_no in merged_index:
                idx_m = merged_index[b_no]
                merged_allocations[idx_m] = (b_no, merged_allocations[idx_m][1] + b_qty)
            else:
                merged_index[b_no] = len(merged_allocations)
                merged_allocations.append((b_no, b_qty))
        allocations = merged_allocations

        original_data = row.as_dict()
        system_fields = {
            "name", "parent", "parentfield", "parenttype", "idx",
            "doctype", "creation", "modified", "modified_by", "owner",
            "docstatus", "serial_and_batch_bundle", "reference_dt", "reference_dn",
        }
        row_data = {
            field: value
            for field, value in original_data.items()
            if field not in system_fields
        }

        for index, (batch_no, allocated_stock_qty) in enumerate(allocations):
            target_row = (
                row if index == 0 else doc.append("items", dict(row_data))
            )

            allocated_qty = allocated_stock_qty / conversion_factor
            target_row.qty = allocated_qty
            target_row.stock_qty = allocated_stock_qty
            batch_live_stock = flt(available.get(batch_no, 0.0))
            target_row.batch_no = batch_no
            target_row.use_serial_batch_fields = 1
            target_row.serial_and_batch_bundle = None
            target_row.custom_stock = batch_live_stock
            target_row.actual_batch_qty = batch_live_stock
            target_row.actual_qty = batch_live_stock

            if index > 0 or not flt(target_row.rate) or selected_batch != batch_no:
                _apply_batch_rate_and_expiry(doc, target_row, batch_no)

            already_used[batch_no] = (
                already_used.get(batch_no, 0.0) + allocated_stock_qty
            )

    if rows_to_remove:
        remaining_items = [r for r in doc.get("items") or [] if r not in rows_to_remove]
        doc.set("items", [])
        for idx, r in enumerate(remaining_items, 1):
            r.idx = idx
            doc.append("items", r)

    if removed_messages:
        frappe.msgprint(
            "<br>".join(removed_messages),
            title=_("Stock Adjusted"),
            indicator="orange",
        )

    doc.flags.sales_invoice_old_batch_bundles = list(old_bundles_to_delete)


def _cleanup_old_draft_bundles(doc):
    old_bundles_to_delete = doc.flags.get("sales_invoice_old_batch_bundles") or []
    for old_bundle in old_bundles_to_delete:
        if not frappe.db.exists("Serial and Batch Bundle", old_bundle):
            continue
        if frappe.db.get_value("Serial and Batch Bundle", old_bundle, "docstatus") == 0:
            frappe.db.sql("DELETE FROM `tabSerial and Batch Entry` WHERE parent = %s", old_bundle)
            frappe.db.sql("DELETE FROM `tabSerial and Batch Bundle` WHERE name = %s", old_bundle)
    doc.flags.sales_invoice_old_batch_bundles = []


def prepare_sales_invoice_before_submit(doc, method=None):
    """
    Allocate against live stock and create Serial and Batch Bundles ONLY at submit time.
    """
    if doc.get("is_return"):
        return

    if not doc.get("set_posting_time"):
        doc.posting_date = nowdate()
        doc.posting_time = nowtime()

    doc.flags.creating_bundles_for_submit = True
    try:
        allocate_sales_invoice_batches(doc, method=method)
        create_sales_invoice_batch_bundles(doc, method=method)
    finally:
        doc.flags.creating_bundles_for_submit = False


def create_sales_invoice_batch_bundles(doc, method=None):
    """
    Create Serial and Batch Bundles ONLY during Submit; on Draft saves, clean up any
    old draft bundles and leave serial_and_batch_bundle empty so drafts never reserve stock.
    """
    if doc.get("is_return") or doc.get("docstatus") == 2:
        return

    _cleanup_old_draft_bundles(doc)

    # Never create Serial and Batch Bundles for Draft invoices
    if not doc.flags.get("creating_bundles_for_submit") and doc.get("docstatus") != 1:
        for row in doc.get("items") or []:
            if row.get("serial_and_batch_bundle"):
                row.serial_and_batch_bundle = None
        return

    from erpnext.stock.serial_batch_bundle import SerialBatchCreation

    for row in doc.get("items") or []:
        if not row.item_code or row.get("serial_and_batch_bundle"):
            continue

        item = frappe.get_cached_value(
            "Item",
            row.item_code,
            ["has_batch_no", "has_serial_no"],
            as_dict=True,
        )

        if not item or not item.has_batch_no or item.has_serial_no:
            continue

        batch_no = row.get("batch_no")
        if not batch_no:
            continue

        if not row.name or not frappe.db.exists("Sales Invoice Item", row.name):
            continue

        warehouse = row.warehouse or doc.get("set_warehouse") or "Pharmacy - SH"
        conversion_factor = flt(row.conversion_factor) or 1.0
        allocated_stock_qty = abs(
            flt(row.stock_qty) or flt(row.qty) * conversion_factor
        )

        if not allocated_stock_qty:
            continue

        bundle = SerialBatchCreation({
            "item_code": row.item_code,
            "warehouse": warehouse,
            "company": doc.company,
            "qty": allocated_stock_qty,
            "actual_qty": allocated_stock_qty,
            "batches": frappe._dict({
                batch_no: allocated_stock_qty,
            }),
            "posting_date": doc.posting_date,
            "posting_time": doc.posting_time,
            "voucher_type": "Sales Invoice",
            "voucher_no": doc.name,
            "voucher_detail_no": row.name,
            "type_of_transaction": "Outward",
            "do_not_submit": True,
        }).make_serial_and_batch_bundle()

        if not bundle or not bundle.name:
            frappe.throw(
                _("Could not create batch bundle for {0}.").format(batch_no)
            )

        frappe.db.set_value(
            "Sales Invoice Item",
            row.name,
            {
                "serial_and_batch_bundle": bundle.name,
                "use_serial_batch_fields": 1,
            },
            update_modified=False,
        )

        row.serial_and_batch_bundle = bundle.name
        row.use_serial_batch_fields = 1


@frappe.whitelist()
def get_nearest_expiry_batch(item_code, warehouse, posting_date=None, posting_time=None):
    """Return nearest-expiry batch with available stock > 0, ignoring unsubmitted Draft invoices."""
    from erpnext.stock.doctype.batch.batch import get_available_batches

    if not item_code or not warehouse:
        return None

    available = get_available_batches(frappe._dict({
        "item_code": item_code,
        "warehouse": warehouse,
        "qty": 1,
        "based_on": "Expiry",
        "posting_date": posting_date or frappe.utils.today(),
        "posting_time": posting_time or frappe.utils.nowtime(),
        "ignore_voucher_nos": _get_draft_invoice_names(),
    })) or {}

    for batch_no, qty in available.items():
        if batch_no and flt(qty) > 0:
            return {"batch_no": batch_no, "qty": flt(qty)}
    return None


@frappe.whitelist()
def get_live_batch_stock(item_code, batch_no, warehouse, posting_date=None, posting_time=None):
    """Return exact live stock for a specific batch in a warehouse (ignoring unsubmitted Drafts)."""
    from erpnext.stock.doctype.batch.batch import get_available_batches

    if not item_code or not batch_no or not warehouse:
        return 0.0

    available = get_available_batches(frappe._dict({
        "item_code": item_code,
        "warehouse": warehouse,
        "qty": 999999999,
        "based_on": "Expiry",
        "posting_date": posting_date or nowdate(),
        "posting_time": posting_time or nowtime(),
        "ignore_voucher_nos": _get_draft_invoice_names(),
    })) or {}

    return max(flt(available.get(batch_no, 0.0)), 0.0)
