import frappe


def get_row_batch_numbers(row):
    batch_nos = set()

    if row.get("batch_no"):
        batch_nos.add(row.batch_no)

    if row.get("serial_and_batch_bundle"):
        bundle = frappe.get_doc(
            "Serial and Batch Bundle",
            row.serial_and_batch_bundle
        )

        for entry in bundle.entries:
            if entry.batch_no:
                batch_nos.add(entry.batch_no)

    return batch_nos


def fetch_batch_mrp_expiry(doc, method=None):
    """Fetch MRP and expiry from the selected Batch."""

    for row in doc.items:
        batch_nos = get_row_batch_numbers(row)

        if len(batch_nos) != 1:
            continue

        batch_no = next(iter(batch_nos))

        batch = frappe.db.get_value(
            "Batch",
            batch_no,
            ["item", "custom_mrp", "expiry_date"],
            as_dict=True
        )

        if not batch:
            continue

        if batch.item != row.item_code:
            frappe.throw(
                f"Batch {batch_no} does not belong to Item {row.item_code}"
            )

        if not frappe.utils.flt(row.custom_mrp) and frappe.utils.flt(batch.custom_mrp) > 0:
            row.custom_mrp = batch.custom_mrp
        if not row.custom_expdate and batch.expiry_date:
            row.custom_expdate = batch.expiry_date


def fetch_sales_invoice_batch_mrp_expiry(doc, method=None):
    """Fetch original Batch MRP without mixing it with discounted selling rate."""

    for row in doc.items:
        batch_nos = get_row_batch_numbers(row)

        if len(batch_nos) != 1:
            continue

        batch_no = next(iter(batch_nos))

        batch = frappe.db.get_value(
            "Batch",
            batch_no,
            ["item", "custom_mrp", "expiry_date"],
            as_dict=True
        )

        if not batch:
            continue

        if batch.item != row.item_code:
            frappe.throw(
                f"Batch {batch_no} does not belong to Item {row.item_code}"
            )

        batch_mrp = frappe.utils.flt(batch.custom_mrp or 0)

        item = frappe.db.get_value(
            "Item",
            row.item_code,
            ["item_group", "stock_uom", "custom_no_of_qtypacks"],
            as_dict=True
        )

        mrp_rate = batch_mrp

        if item and item.stock_uom == "Nos":
            uom_pack = frappe.db.sql(
                """SELECT MAX(IFNULL(conversion_factor, 0))
                   FROM `tabUOM Conversion Detail`
                   WHERE parent = %s AND IFNULL(conversion_factor, 0) > 1""",
                (row.item_code,),
            )[0][0] or 0
            packing_qty = frappe.utils.flt(uom_pack) or (
                frappe.utils.flt(item.custom_no_of_qtypacks)
                if item.item_group in ("Tablets", "CAPSULES")
                else 0.0
            )
            if packing_qty > 1:
                conversion_factor = frappe.utils.flt(row.conversion_factor or 1)
                mrp_rate = batch_mrp * conversion_factor / packing_qty

        prev_list_rate = frappe.utils.flt(row.price_list_rate or 0)
        curr_rate = frappe.utils.flt(row.rate or 0)
        disc_pct = frappe.utils.flt(row.discount_percentage or 0)

        # If Batch MRP is 0/unset, preserve any manually entered MRP on the row instead of resetting to 0.
        if mrp_rate <= 0 and frappe.utils.flt(row.custom_mrp) > 0:
            mrp_rate = frappe.utils.flt(row.custom_mrp)

        # Preserve original MRP separately.
        row.custom_mrp = mrp_rate
        row.price_list_rate = mrp_rate

        # Keep user-edited rate if MRP did not change; otherwise apply existing discount %.
        if curr_rate > 0 and abs(prev_list_rate - mrp_rate) < 0.0001:
            pass
        elif disc_pct > 0:
            row.rate = frappe.utils.flt(mrp_rate * (1.0 - disc_pct / 100.0), 4)
        else:
            row.rate = mrp_rate

        row.custom_expiry_date = batch.expiry_date

def update_generated_batch_details(doc, method=None):
    """Sync generated Batch ID and MRP after Purchase Receipt submission."""

    submitted_doc = frappe.get_doc("Purchase Receipt", doc.name)
    affected_items = set()

    for row in submitted_doc.items:
        batch_nos = get_row_batch_numbers(row)

        if len(batch_nos) != 1:
            continue

        batch_no = next(iter(batch_nos))

        batch_item = frappe.db.get_value(
            "Batch", batch_no, "item"
        )

        if batch_item != row.item_code:
            frappe.throw(
                f"Batch {batch_no} does not belong to Item {row.item_code}"
            )

        frappe.db.set_value(
            "Purchase Receipt Item",
            row.name,
            "batch_no",
            batch_no,
            update_modified=False
        )

        check_and_notify_mrp_spike(
            submitted_doc,
            row.item_code,
            row.item_name,
            batch_no,
            row.custom_mrp or 0,
        )

        frappe.db.set_value(
            "Batch",
            batch_no,
            "custom_mrp",
            row.custom_mrp or 0,
            update_modified=False
        )

        affected_items.add(row.item_code)

    # Refresh Item Available Batches after Batch MRP and stock are updated.
    for item_code in affected_items:
        sync_item_batches(item_code)



def sync_item_batches(item_code):
    """Rebuild Item Available Batches using actual batch-wise stock from submitted bundles and legacy batch_no SLEs."""
    if not item_code or not frappe.db.exists("Item", item_code):
        return

    if getattr(frappe.flags, "in_sync_item_batches", False):
        return

    frappe.flags.in_sync_item_batches = True
    try:
        # Query both v16 Serial and Batch Bundles (submitted & non-cancelled) AND any direct sle.batch_no entries
        batch_stock = frappe.db.sql("""
            SELECT batch_no, SUM(qty) AS actual_qty
            FROM (
                SELECT
                    sbe.batch_no AS batch_no,
                    CASE
                        WHEN sle.actual_qty >= 0 THEN ABS(sbe.qty)
                        ELSE -ABS(sbe.qty)
                    END AS qty
                FROM `tabStock Ledger Entry` sle
                INNER JOIN `tabSerial and Batch Entry` sbe
                    ON sbe.parent = sle.serial_and_batch_bundle
                INNER JOIN `tabSerial and Batch Bundle` sbb
                    ON sbb.name = sbe.parent
                WHERE sle.item_code = %s
                  AND IFNULL(sle.is_cancelled, 0) = 0
                  AND sbb.docstatus = 1
                  AND IFNULL(sbb.is_cancelled, 0) = 0
                  AND IFNULL(sbe.batch_no, '') != ''

                UNION ALL

                SELECT
                    sle.batch_no AS batch_no,
                    sle.actual_qty AS qty
                FROM `tabStock Ledger Entry` sle
                WHERE sle.item_code = %s
                  AND IFNULL(sle.is_cancelled, 0) = 0
                  AND IFNULL(sle.serial_and_batch_bundle, '') = ''
                  AND IFNULL(sle.batch_no, '') != ''
            ) combined
            GROUP BY batch_no
        """, (item_code, item_code), as_dict=True)

        batch_qty_map = {
            row.batch_no: frappe.utils.flt(row.actual_qty)
            for row in batch_stock
        }

        batches = frappe.get_all(
            "Batch",
            filters={"item": item_code},
            fields=[
                "name",
                "custom_mrp",
                "manufacturing_date",
                "expiry_date",
            ],
            order_by="creation desc",
        )

        item = frappe.get_doc("Item", item_code)
        item.set("custom_item_batches", [])

        pack_qty = frappe.utils.flt(item.custom_no_of_qtypacks or 0)
        is_pack_item = (
            item.item_group in ("Tablets", "CAPSULES")
            and item.stock_uom == "Nos"
            and pack_qty > 0
        )

        for batch in batches:
            live_qty = frappe.utils.flt(batch_qty_map.get(batch.name, 0))
            mrp = frappe.utils.flt(batch.custom_mrp or 0)
            frappe.db.set_value("Batch", batch.name, "batch_qty", live_qty, update_modified=False)
            item.append("custom_item_batches", {
                "batch": batch.name,
                "custom_mrp": mrp,
                "custom_individual_mrp": (mrp / pack_qty) if is_pack_item else mrp,
                "manufacturing_date": batch.manufacturing_date,
                "expiry_date": batch.expiry_date,
                "batch_qty": live_qty,
            })

        item.save(ignore_permissions=True)
        frappe.publish_realtime("doc_update", {"doctype": "Item", "name": item_code})
    finally:
        frappe.flags.in_sync_item_batches = False


def sync_item_batches_from_sle(doc, method=None):
    """Refresh Batch.batch_qty and Item Available Batches whenever a Stock Ledger Entry is posted or updated."""
    if doc.get("item_code") and frappe.db.get_value("Item", doc.item_code, "has_batch_no"):
        sync_item_batches(doc.item_code)


def sync_item_batches_from_bundle(doc, method=None):
    """Sync Item Available Batches after Serial and Batch Bundle is submitted or cancelled."""
    if doc.get("item_code") and frappe.db.get_value("Item", doc.item_code, "has_batch_no"):
        sync_item_batches(doc.item_code)


def sync_item_batches_on_update(doc, method=None):
    """Refresh the Item batch table after a Batch is saved."""
    sync_item_batches(doc.item)


def set_item_shelf_life_from_group(doc, method=None):
    """Apply Item Group shelf-life default when Item shelf life is empty."""
    if doc.get("shelf_life_in_days"):
        return

    item_group = doc.get("item_group")
    if not item_group:
        return

    default_days = frappe.db.get_value(
        "Item Group",
        item_group,
        "custom_shelf_life_in_days"
    )

    if default_days:
        doc.shelf_life_in_days = default_days


def set_batch_expiry_from_shelf_life(doc, method=None):
    """Calculate Batch expiry when no actual expiry date is supplied."""
    if doc.get("expiry_date") or not doc.get("manufacturing_date"):
        return

    if not doc.get("item"):
        return

    shelf_life = frappe.db.get_value(
        "Item",
        doc.item,
        "shelf_life_in_days"
    )

    if shelf_life:
        doc.expiry_date = frappe.utils.add_days(
            doc.manufacturing_date,
            shelf_life
        )


def set_item_gst_from_tax_template(doc, method=None):
    """Populate custom_cgst_ and custom_sgst_ from the selected Item Tax Template."""
    cgst = 0.0
    sgst = 0.0

    template_name = None
    for row in (doc.get("taxes") or []):
        if row.get("item_tax_template"):
            template_name = row.get("item_tax_template")
            break

    if template_name and frappe.db.exists("Item Tax Template", template_name):
        tax_rows = frappe.get_all(
            "Item Tax Template Detail",
            filters={"parent": template_name},
            fields=["tax_type", "tax_rate"],
        )
        for tr in tax_rows:
            acct = (tr.get("tax_type") or "").upper()
            rate = frappe.utils.flt(tr.get("tax_rate") or 0)
            if "CGST" in acct:
                cgst = rate
            elif "SGST" in acct:
                sgst = rate

    if frappe.get_meta("Item").has_field("custom_cgst_"):
        doc.custom_cgst_ = cgst
    if frappe.get_meta("Item").has_field("custom_sgst_"):
        doc.custom_sgst_ = sgst

def set_item_dosage_form_from_group(doc, method=None):
    """Auto-mark pharmacy/medical Items as drugs and set default Dosage Form from Item Group."""

    dosage_mapping = {
        "Tablets": "Tablet",
        "Tablet": "Tablet",
        "Capsules": "Capsule",
        "Capsule": "Capsule",
        "Syrups": "Syrups",
        "Syrup": "Syrups",
        "Suspensions": "Syrups",
        "Drops": "Drops",
        "Ointment": "Oinment",
        "Injections": "Injection",
        "Injection": "Injection",
        "IV Fluid": "Consumable",
        "Inhalers": "Inhaler",
        "Medicines": "Tablet",
        "Pharmacy": "Tablet",
        "Surgicals": "Consumable",
        "Consumables": "Consumable",
    }

    item_group = (doc.get("item_group") or "").strip()
    dosage_form = dosage_mapping.get(item_group)

    if dosage_form or doc.get("custom_dosage_form"):
        doc.custom_is_drug = 1

    if not doc.get("custom_dosage_form") and dosage_form and frappe.db.exists("Dosage Form", dosage_form):
        doc.custom_dosage_form = dosage_form

def set_tablet_item_uom(doc, method=None):
    """Automatically configure Strip UOM for Tablet Items."""
    if doc.item_group != "Tablets":
        return

    packing_qty = doc.get("custom_no_of_qtypacks")

    if not packing_qty or packing_qty <= 0 or doc.stock_uom != "Nos":
        return

    strip_row = next(
        (row for row in doc.uoms if row.uom == "Strip"),
        None
    )

    if strip_row:
        strip_row.conversion_factor = packing_qty
    else:
        doc.append("uoms", {
            "uom": "Strip",
            "conversion_factor": packing_qty
        })

    doc.purchase_uom = "Strip"


def apply_op_ip_discount(doc, method=None):
    for item in doc.items:
        item.discount_percentage = 0
        item.discount_amount = 0

def clear_item_tax_template_for_purchase_docs(doc, method=None):
    """Use Purchase Taxes and Charges Template as the GST source; zero rate & GST on free items."""
    items = doc.get("items") or []
    for item in items:
        item.item_tax_template = None
        if frappe.utils.cint(item.get("is_free_item")) or (item.get("custom_type") == "Free"):
            item.rate = 0
            item.amount = 0
            item.item_tax_rate = frappe.as_json({
                "Input CGST - SH": 0,
                "Input SGST - SH": 0,
            })

    if items and all(
        frappe.utils.cint(i.get("is_free_item")) or (i.get("custom_type") == "Free")
        for i in items
    ):
        doc.taxes_and_charges = None
        doc.set("taxes", [])


def remove_duplicate_purchase_output_taxes(doc, method=None):
    """Keep Input GST only on Purchase Receipt/Invoice, zero free rows, and sync row CGST%/SGST%."""

    output_accounts = {
        "Output CGST - SH",
        "Output SGST - SH",
    }

    items = doc.get("items") or []

    # Determine active Input CGST / SGST rates from document taxes
    doc_cgst = 0.0
    doc_sgst = 0.0
    for row in (doc.get("taxes") or []):
        acc = (row.account_head or "").upper()
        if "INPUT CGST" in acc:
            doc_cgst = frappe.utils.flt(row.rate)
        elif "INPUT SGST" in acc:
            doc_sgst = frappe.utils.flt(row.rate)

    for item in items:
        item.item_tax_template = None
        is_free = bool(
            frappe.utils.cint(item.get("is_free_item"))
            or (item.get("custom_type") == "Free")
        )

        tax_rates = frappe.parse_json(item.item_tax_rate or "{}") or {}
        if not isinstance(tax_rates, dict):
            tax_rates = {}

        for account in output_accounts:
            tax_rates.pop(account, None)

        if is_free:
            item.rate = 0
            item.amount = 0
            tax_rates["Input CGST - SH"] = 0
            tax_rates["Input SGST - SH"] = 0
            row_cgst = 0.0
            row_sgst = 0.0
        else:
            row_cgst = frappe.utils.flt(tax_rates.get("Input CGST - SH", doc_cgst))
            row_sgst = frappe.utils.flt(tax_rates.get("Input SGST - SH", doc_sgst))

        item.item_tax_rate = frappe.as_json(tax_rates)

        if hasattr(item, "custom_cgst"):
            item.custom_cgst = row_cgst
        if hasattr(item, "custom_sgst"):
            item.custom_sgst = row_sgst
        if hasattr(item, "custom_gst"):
            item.custom_gst = row_cgst + row_sgst

    if items and all(
        frappe.utils.cint(i.get("is_free_item")) or (i.get("custom_type") == "Free")
        for i in items
    ):
        doc.taxes_and_charges = None
        doc.set("taxes", [])
    else:
        doc.set(
            "taxes",
            [
                row for row in (doc.get("taxes") or [])
                if row.account_head not in output_accounts
            ],
        )

    doc.calculate_taxes_and_totals()



def check_and_notify_mrp_spike(doc, item_code, item_name, batch_no, new_mrp):
    """Notify Super Admin if new MRP exceeds historical batch MRP by > 20%."""
    new_mrp = frappe.utils.flt(new_mrp)
    if not item_code or new_mrp <= 0:
        return

    historical_batches = frappe.get_all(
        "Batch",
        filters={
            "item": item_code,
            "name": ["!=", batch_no or ""],
            "custom_mrp": [">", 0],
        },
        fields=["name", "custom_mrp"],
        order_by="creation desc",
    )

    if not historical_batches:
        return

    mrp_values = [frappe.utils.flt(b.custom_mrp) for b in historical_batches if frappe.utils.flt(b.custom_mrp) > 0]
    if not mrp_values:
        return

    min_mrp = min(mrp_values)
    avg_mrp = sum(mrp_values) / len(mrp_values)
    latest_mrp = mrp_values[0]

    # Trigger if new MRP increased by MORE than 20% over any existing batch (min across all batches)
    if new_mrp <= min_mrp * 1.20:
        return

    pct_increase = ((new_mrp - min_mrp) / min_mrp) * 100.0

    super_admins = frappe.db.sql_list("""
        SELECT DISTINCT hr.parent
        FROM `tabHas Role` hr
        INNER JOIN `tabUser` u ON u.name = hr.parent
        WHERE hr.role = 'Super Admin'
          AND hr.parenttype = 'User'
          AND IFNULL(u.enabled, 0) = 1
    """)

    if not super_admins:
        return

    display_name = item_name or frappe.db.get_value("Item", item_code, "item_name") or item_code
    subject = f"MRP Spike Alert (+{pct_increase:.1f}%): {display_name}"
    email_content = (
        f"<b>Drastic MRP Increase Detected (&gt;20%)</b><br>"
        f"<b>Item:</b> {display_name} ({item_code})<br>"
        f"<b>New Batch:</b> {batch_no or 'N/A'} | <b>New MRP:</b> ₹{new_mrp:.2f}<br>"
        f"<b>Historical Batches ({len(mrp_values)}):</b> Lowest ₹{min_mrp:.2f} | Avg ₹{avg_mrp:.2f} | Latest ₹{latest_mrp:.2f}<br>"
        f"<b>Increase vs Lowest Batch:</b> +{pct_increase:.1f}%<br>"
        f"<b>Document:</b> {doc.doctype} ({doc.name})"
    )

    for user in super_admins:
        notification = frappe.new_doc("Notification Log")
        notification.for_user = user
        notification.from_user = frappe.session.user
        notification.subject = subject
        notification.email_content = email_content
        notification.type = "Alert"
        notification.document_type = doc.doctype
        notification.document_name = doc.name
        notification.insert(ignore_permissions=True)


def check_purchase_invoice_mrp_spike(doc, method=None):
    """Check MRP spike when Purchase Invoice updates stock directly."""
    if not getattr(doc, "update_stock", 0):
        return
    for row in doc.items:
        batch_nos = get_row_batch_numbers(row)
        batch_no = next(iter(batch_nos)) if len(batch_nos) == 1 else row.batch_no
        check_and_notify_mrp_spike(
            doc, row.item_code, row.item_name, batch_no, row.custom_mrp
        )


def check_mrp_spike_on_purchase_save(doc, method=None):
    """Automatically notify Super Admin and Administrator if new MRP exceeds historical batch MRP by > 20%."""
    admin_users = set(frappe.db.sql_list("""
        SELECT DISTINCT hr.parent
        FROM `tabHas Role` hr
        INNER JOIN `tabUser` u ON u.name = hr.parent
        WHERE hr.role IN ('Super Admin', 'Administrator')
          AND hr.parenttype = 'User'
          AND IFNULL(u.enabled, 0) = 1
    """))

    for extra_user in ("Administrator", "administrator123@gmail.com"):
        if frappe.db.exists("User", {"name": extra_user, "enabled": 1}):
            admin_users.add(extra_user)

    if not admin_users:
        return

    alert_lines = []

    for row in (doc.items or []):
        new_mrp = frappe.utils.flt(row.custom_mrp)
        item_code = row.item_code
        if not item_code or new_mrp <= 0:
            continue

        batch_nos = get_row_batch_numbers(row)
        batch_no = next(iter(batch_nos)) if len(batch_nos) == 1 else (row.batch_no or "")

        historical_batches = frappe.get_all(
            "Batch",
            filters={
                "item": item_code,
                "name": ["!=", batch_no],
                "custom_mrp": [">", 0],
            },
            fields=["name", "custom_mrp"],
            order_by="creation desc",
        )

        mrp_values = [
            frappe.utils.flt(b.custom_mrp)
            for b in historical_batches
            if frappe.utils.flt(b.custom_mrp) > 0
        ]
        if not mrp_values:
            continue

        min_mrp = min(mrp_values)
        avg_mrp = sum(mrp_values) / len(mrp_values)
        latest_mrp = mrp_values[0]

        if new_mrp <= min_mrp * 1.20:
            continue

        pct_increase = ((new_mrp - min_mrp) / min_mrp) * 100.0
        display_name = row.item_name or frappe.db.get_value("Item", item_code, "item_name") or item_code
        subject = f"MRP Spike Alert (+{pct_increase:.1f}%): {display_name} [₹{new_mrp:.2f}]"

        email_content = (
            f"<b>Drastic MRP Increase Detected (&gt;20%)</b><br>"
            f"<b>Item:</b> {display_name} ({item_code})<br>"
            f"<b>Batch:</b> {batch_no or 'New / Unassigned'} | <b>Entered MRP:</b> ₹{new_mrp:.2f}<br>"
            f"<b>Historical Batches ({len(mrp_values)}):</b> Lowest ₹{min_mrp:.2f} | Avg ₹{avg_mrp:.2f} | Latest ₹{latest_mrp:.2f}<br>"
            f"<b>Increase vs Lowest Batch:</b> +{pct_increase:.1f}%<br>"
            f"<b>Document:</b> {doc.doctype} ({doc.name})"
        )

        alert_lines.append(
            f"• <b>{display_name}</b>: ₹{new_mrp:.2f} (Lowest past MRP: ₹{min_mrp:.2f}, <b>+{pct_increase:.1f}%</b>)"
        )

        for user in admin_users:
            if not frappe.db.exists("Notification Log", {
                "for_user": user,
                "document_type": doc.doctype,
                "document_name": doc.name,
                "subject": subject,
            }):
                notification = frappe.new_doc("Notification Log")
                notification.for_user = user
                notification.from_user = frappe.session.user
                notification.subject = subject
                notification.email_content = email_content
                notification.type = "Alert"
                notification.document_type = doc.doctype
                notification.document_name = doc.name
                notification.insert(ignore_permissions=True)

            frappe.publish_realtime(
                event="msgprint",
                message={
                    "message": email_content,
                    "title": "⚠️ Admin Alert: Drastic MRP Increase (>20%)",
                    "indicator": "red",
                },
                user=user,
            )

    if alert_lines:
        frappe.msgprint(
            msg="<br>".join(alert_lines) + "<br><br><i>Super Admin & Administrator have been alerted.</i>",
            title="⚠️ MRP Increased More Than 20%",
            indicator="red",
        )


def send_purchase_due_date_alerts():
    """Daily alert to Super Admin and Administrator for upcoming (<=3 days) and overdue Purchase Invoices."""
    admin_users = set(frappe.db.sql_list("""
        SELECT DISTINCT hr.parent
        FROM `tabHas Role` hr
        INNER JOIN `tabUser` u ON u.name = hr.parent
        WHERE hr.role IN ('Super Admin', 'Administrator')
          AND hr.parenttype = 'User'
          AND IFNULL(u.enabled, 0) = 1
    """))

    for extra_user in ("Administrator", "administrator123@gmail.com"):
        if frappe.db.exists("User", {"name": extra_user, "enabled": 1}):
            admin_users.add(extra_user)

    if not admin_users:
        return

    today = frappe.utils.getdate(frappe.utils.today())
    upcoming_cutoff = frappe.utils.add_days(today, 3)

    invoices = frappe.db.sql("""
        SELECT name, supplier_name, posting_date, due_date, grand_total, outstanding_amount
        FROM `tabPurchase Invoice`
        WHERE docstatus = 1
          AND IFNULL(is_return, 0) = 0
          AND outstanding_amount > 0
          AND due_date <= %s
        ORDER BY due_date ASC
    """, (upcoming_cutoff,), as_dict=True)

    for inv in invoices:
        due_date = frappe.utils.getdate(inv.due_date)
        diff_days = frappe.utils.date_diff(due_date, today)

        if diff_days < 0:
            status_tag = f"OVERDUE by {abs(diff_days)} day(s)"
        elif diff_days == 0:
            status_tag = "DUE TODAY"
        else:
            status_tag = f"Due in {diff_days} day(s)"

        subject = f"Supplier Payment {status_tag}: {inv.supplier_name} (₹{frappe.utils.flt(inv.outstanding_amount):,.2f})"
        email_content = (
            f"<b>Purchase Invoice Payment Reminder ({status_tag})</b><br>"
            f"<b>Supplier:</b> {inv.supplier_name}<br>"
            f"<b>Invoice:</b> {inv.name} | <b>Bill Date:</b> {inv.posting_date}<br>"
            f"<b>Due Date:</b> {inv.due_date}<br>"
            f"<b>Outstanding Amount:</b> ₹{frappe.utils.flt(inv.outstanding_amount):,.2f} (Total: ₹{frappe.utils.flt(inv.grand_total):,.2f})"
        )

        for user in admin_users:
            already_sent_today = frappe.db.exists(
                "Notification Log",
                {
                    "for_user": user,
                    "document_type": "Purchase Invoice",
                    "document_name": inv.name,
                    "subject": subject,
                    "creation": [">=", f"{today} 00:00:00"],
                },
            )
            if already_sent_today:
                continue

            notification = frappe.new_doc("Notification Log")
            notification.for_user = user
            notification.from_user = "Administrator"
            notification.subject = subject
            notification.email_content = email_content
            notification.type = "Alert"
            notification.document_type = "Purchase Invoice"
            notification.document_name = inv.name
            notification.insert(ignore_permissions=True)


def sync_item_available_batch_on_batch_save(doc, method=None):
    """Sync Batch custom_mrp, expiry_date, and batch_qty to Item Batch Details whenever a Batch is saved."""
    if not doc.get("item") or not doc.get("name"):
        return

    item_meta = frappe.db.get_value(
        "Item",
        doc.item,
        ["item_group", "stock_uom", "custom_no_of_qtypacks"],
        as_dict=True,
    ) or {}

    mrp = frappe.utils.flt(doc.get("custom_mrp"))
    if (
        item_meta.get("item_group") in ("Tablets", "CAPSULES")
        and item_meta.get("stock_uom") == "Nos"
        and frappe.utils.flt(item_meta.get("custom_no_of_qtypacks")) > 0
    ):
        indiv_mrp = mrp / frappe.utils.flt(item_meta.get("custom_no_of_qtypacks"))
    else:
        indiv_mrp = mrp

    ibd_rows = frappe.get_all(
        "Item Batch Details",
        filters={"parent": doc.item, "batch": doc.name},
        pluck="name",
    )
    for row_name in ibd_rows:
        frappe.db.set_value(
            "Item Batch Details",
            row_name,
            {
                "custom_mrp": mrp,
                "custom_individual_mrp": indiv_mrp,
                "batch_qty": frappe.utils.flt(doc.get("batch_qty")),
                "expiry_date": doc.get("expiry_date"),
            },
            update_modified=False,
        )


def validate_purchase_receipt_mrp(doc, method=None):
    """Block submitting Purchase Receipts if any non-return item row has MRP <= 0."""
    if doc.get("is_return"):
        return

    zero_mrp_rows = []
    for row in doc.get("items") or []:
        if not row.get("item_code"):
            continue
        if frappe.utils.flt(row.get("custom_mrp")) <= 0:
            batch_label = f" (Batch: {row.batch_no})" if row.get("batch_no") else ""
            zero_mrp_rows.append(f"Row #{row.idx}: {row.item_code}{batch_label}")

    if zero_mrp_rows:
        frappe.throw(
            frappe._(
                "Cannot submit Purchase Receipt because MRP is 0 for:<br><br>{0}<br><br>Please enter the MRP (full strip MRP for Tablets/Capsules) before submitting."
            ).format("<br>".join(zero_mrp_rows)),
            title=frappe._("Missing MRP"),
        )


def calculate_purchase_receipt_gst(doc, method=None):
    from frappe.utils import flt

    # Default GST template disabled — leave blank when GST is empty/0

    total_cgst = 0.0
    total_sgst = 0.0

    for item in doc.items:
        amt = flt(item.amount or (flt(item.qty) * flt(item.rate)), 2)
        c_rate = flt(getattr(item, "custom_cgst", 0))
        s_rate = flt(getattr(item, "custom_sgst", 0))

        if c_rate == 0 and s_rate == 0 and item.item_code:
            item_gst = frappe.db.get_value(
                "Item", item.item_code, ["custom_cgst", "custom_sgst"], as_dict=True
            ) or {}
            c_rate = flt(item_gst.get("custom_cgst"))
            s_rate = flt(item_gst.get("custom_sgst"))
            if hasattr(item, "custom_cgst"):
                item.custom_cgst = c_rate
            if hasattr(item, "custom_sgst"):
                item.custom_sgst = s_rate

        disc_factor = 1.0
        if getattr(doc, "apply_discount_on", "Grand Total") == "Net Total":
            total_before = flt(getattr(doc, "total", 0))
            if flt(getattr(doc, "additional_discount_percentage", 0)) > 0:
                disc_factor = 1.0 - (flt(doc.additional_discount_percentage) / 100.0)
            elif flt(getattr(doc, "discount_amount", 0)) > 0 and total_before > 0:
                disc_factor = max(0.0, 1.0 - (flt(doc.discount_amount) / total_before))
        taxable_amt = flt(amt * disc_factor, 2)
        total_cgst += flt(taxable_amt * c_rate / 100.0, 2)
        total_sgst += flt(taxable_amt * s_rate / 100.0, 2)

    total_cgst = flt(total_cgst, 2)
    total_sgst = flt(total_sgst, 2)

    has_cgst = False
    has_sgst = False
    for tax in doc.taxes:
        head = (tax.account_head or "").upper()
        if "CGST" in head:
            has_cgst = True
            tax.charge_type = "Actual"
            tax.tax_amount = total_cgst
        elif "SGST" in head:
            has_sgst = True
            tax.charge_type = "Actual"
            tax.tax_amount = total_sgst

    if not has_cgst:
        doc.append("taxes", {
            "category": "Total",
            "add_deduct_tax": "Add",
            "charge_type": "Actual",
            "account_head": "Input CGST - SH",
            "description": "Input CGST",
            "tax_amount": total_cgst,
        })

    if not has_sgst:
        doc.append("taxes", {
            "category": "Total",
            "add_deduct_tax": "Add",
            "charge_type": "Actual",
            "account_head": "Input SGST - SH",
            "description": "Input SGST",
            "tax_amount": total_sgst,
        })

    doc.calculate_taxes_and_totals()
