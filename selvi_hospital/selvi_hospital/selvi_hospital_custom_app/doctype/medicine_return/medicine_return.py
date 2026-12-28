
import frappe
from frappe.model.document import Document
from frappe.utils import flt


class MedicineReturn(Document):

    def validate(self):
        self.validate_company()
        self.calculate_refund()

    def validate_company(self):
        if self.company != "Selvi Hospital":
            frappe.throw("Medicine Return is configured for Selvi Hospital.")

        required_records = [
            ("Warehouse", "Pharmacy - SH"),
            ("Account", "Patient Medicine Refunds - SH"),
            ("Account", "Stock Adjustment - SH"),
            ("Cost Center", "Main - SH")
        ]

        for doctype, name in required_records:
            if not frappe.db.exists(doctype, name):
                frappe.throw(f"{doctype} {name} does not exist.")

        account_type = frappe.db.get_value(
            "Account", self.refund_account, "account_type"
        )
        account_company = frappe.db.get_value(
            "Account", self.refund_account, "company"
        )

        expected_type = "Cash" if self.refund_mode == "Cash" else "Bank"

        if account_company != self.company:
            frappe.throw("Refund account must belong to Selvi Hospital.")

        if account_type != expected_type:
            frappe.throw(
                f"{self.refund_mode} refund requires a {expected_type} account."
            )

    def calculate_refund(self):
        if not self.items:
            frappe.throw("Please add at least one returned medicine.")

        total = 0

        for row in self.items:
            if flt(row.qty) <= 0:
                frappe.throw(f"Invalid return quantity for {row.item_code}.")

            item = frappe.get_doc("Item", row.item_code)

            if not item.is_stock_item:
                frappe.throw(f"{row.item_code} is not a stock item.")

            if item.has_batch_no:
                if not row.batch_no:
                    frappe.throw(f"Select a batch for {row.item_code}.")

                batch = frappe.db.get_value(
                    "Batch",
                    row.batch_no,
                    ["item", "expiry_date", "custom_mrp"],
                    as_dict=True
                )

                if not batch or batch.item != row.item_code:
                    frappe.throw(
                        f"Invalid batch {row.batch_no} for {row.item_code}."
                    )

                row.expiry_date = batch.expiry_date

                batch_mrp = flt(batch.custom_mrp)
                pack_qty = flt(item.custom_no_of_qtypacks)

                if item.item_group == "Tablets" and item.stock_uom == "Nos" and pack_qty > 0:
                    row.mrp = batch_mrp / pack_qty
                else:
                    row.mrp = batch_mrp

            elif row.batch_no:
                frappe.throw(
                    f"{row.item_code} does not require a batch number."
                )

            if flt(row.mrp) <= 0:
                frappe.throw(f"Enter a valid MRP for {row.item_code}.")

            bin_rate = frappe.db.get_value(
                "Bin",
                {
                    "item_code": row.item_code,
                    "warehouse": "Pharmacy - SH"
                },
                "valuation_rate"
            )

            sle_rate = frappe.db.get_value(
                "Stock Ledger Entry",
                {"item_code": row.item_code, "valuation_rate": [">", 0], "is_cancelled": 0},
                "valuation_rate",
                order_by="posting_date desc, posting_time desc, creation desc"
            )

            pr_rate = frappe.db.get_value(
                "Purchase Receipt Item",
                {"item_code": row.item_code, "rate": [">", 0], "docstatus": 1},
                "rate",
                order_by="creation desc"
            )

            valuation_rate = (
                flt(bin_rate)
                or flt(item.valuation_rate)
                or flt(item.last_purchase_rate)
                or flt(sle_rate)
                or flt(pr_rate)
                or flt(row.mrp)
            )

            row.valuation_rate = valuation_rate
            row.refund_amount = flt(row.mrp) * flt(row.qty)
            total += flt(row.refund_amount)

        gross_total = flt(total, 2)
        disc_pct = 10.0 if (self.get("facility_type") or "Hospital") == "Clinic" else 20.0
        disc_amt = flt((gross_total * disc_pct) / 100.0, 2)

        self.gross_refund = gross_total
        self.discount_percentage = disc_pct
        self.discount_amount = disc_amt
        self.total_refund = flt(gross_total - disc_amt, 2)

    def on_submit(self):
        self.create_stock_entry()
        self.create_refund_journal_entry()

        # Refresh Available Batches after the return stock is submitted.
        from selvi_hospital.purchase_receipt import sync_item_batches

        item_codes = {
            row.item_code
            for row in (self.items or [])
            if row.item_code
        }

        for item_code in item_codes:
            sync_item_batches(item_code)

    def create_stock_entry(self):
        existing = frappe.db.get_value(
            "Stock Entry",
            {"remarks": f"Medicine Return: {self.name}", "docstatus": ["!=", 2]},
            "name"
        )
        if existing:
            self.db_set("stock_entry", existing, update_modified=False)
            return

        stock_entry = frappe.new_doc("Stock Entry")
        if stock_entry.meta.has_field("custom_note"):
            stock_entry.custom_note = f"Medicine Return: {self.name}"
        if stock_entry.meta.has_field("custom_note_reason"):
            stock_entry.custom_note_reason = "Customer Return"
        if stock_entry.meta.has_field("custom_other_note"):
            stock_entry.custom_other_note = f"Medicine Return: {self.name}"
        if stock_entry.meta.has_field("custom_note"):
            stock_entry.custom_note = f"Medicine Return: {self.name}"
        stock_entry.stock_entry_type = "Material Receipt"
        stock_entry.is_return = 1
        stock_entry.company = self.company
        stock_entry.posting_date = self.return_date
        stock_entry.set_posting_time = 1
        stock_entry.custom_b_no = 0
        stock_entry.remarks = f"Medicine Return: {self.name}"

        for row in self.items:
            item = frappe.get_doc("Item", row.item_code)

            stock_entry.append("items", {
                "item_code": row.item_code,
                "qty": flt(row.stock_qty) or flt(row.qty),
                "uom": item.stock_uom,
                "conversion_factor": 1,
                "basic_rate": row.valuation_rate,
                "custom_total_amount": row.refund_amount,
                "t_warehouse": "Pharmacy - SH",
                "batch_no": row.batch_no,
                "use_serial_batch_fields": 1,
                "expense_account": "Stock Adjustment - SH",
                "cost_center": "Main - SH"
            })

        stock_entry.insert(ignore_permissions=True)
        stock_entry.submit()

        self.db_set(
            "stock_entry",
            stock_entry.name,
            update_modified=False
        )

    def create_refund_journal_entry(self):
        existing = frappe.db.get_value(
            "Journal Entry",
            {"user_remark": f"Medicine refund: {self.name}", "docstatus": ["!=", 2]},
            "name"
        )
        if existing:
            self.db_set("journal_entry", existing, update_modified=False)
            return

        journal = frappe.new_doc("Journal Entry")
        journal.voucher_type = "Journal Entry"
        journal.company = self.company
        journal.posting_date = self.return_date
        journal.user_remark = f"Medicine refund: {self.name}"

        journal.append("accounts", {
            "account": "Patient Medicine Refunds - SH",
            "debit_in_account_currency": self.total_refund,
            "cost_center": "Main - SH"
        })

        journal.append("accounts", {
            "account": self.refund_account,
            "credit_in_account_currency": self.total_refund,
            "cost_center": "Main - SH"
        })

        journal.insert(ignore_permissions=True)
        journal.submit()

        self.db_set(
            "journal_entry",
            journal.name,
            update_modified=False
        )

    def on_cancel(self):
        if self.journal_entry:
            journal = frappe.get_doc("Journal Entry", self.journal_entry)
            if journal.docstatus == 1:
                journal.cancel()

        if self.stock_entry:
            stock_entry = frappe.get_doc("Stock Entry", self.stock_entry)
            if stock_entry.docstatus == 1:
                stock_entry.cancel()


@frappe.whitelist()
def get_medicine_return_batches(item_code, warehouse="Pharmacy - SH", posting_date=None):
    """Return all enabled batches with current warehouse-wise available stock."""
    if not item_code:
        return []

    from erpnext.stock.doctype.batch.batch import get_batch_qty

    # Fetch current stock. Do not pass posting_date or posting_time.
    batch_quantities = get_batch_qty(
        item_code=item_code,
        warehouse=warehouse,
        for_stock_levels=True
    )

    qty_map = {
        batch.get("batch_no"): flt(batch.get("qty"))
        for batch in (batch_quantities or [])
    }

    batches = frappe.get_all(
        "Batch",
        filters={"item": item_code, "disabled": 0},
        fields=[
            "name",
            "batch_id",
            "item",
            "manufacturing_date",
            "expiry_date",
            "custom_mrp"
        ],
        order_by="expiry_date asc"
    )

    for batch in batches:
        batch["available_qty"] = qty_map.get(batch.name, 0)

    return batches


# Event handlers for the Medicine Return Custom DocType.
# Custom DocTypes use the standard Frappe Document controller.

def medicine_return_validate(doc, method=None):
    MedicineReturn.validate_company(doc)
    MedicineReturn.calculate_refund(doc)


def medicine_return_on_submit(doc, method=None):
    # Prevent duplicate generated entries.
    if not doc.stock_entry:
        MedicineReturn.create_stock_entry(doc)

    if not doc.journal_entry:
        MedicineReturn.create_refund_journal_entry(doc)

    # Refresh Available Batches in the Item master.
    from selvi_hospital.purchase_receipt import sync_item_batches

    item_codes = {
        row.item_code
        for row in (doc.items or [])
        if row.item_code
    }

    for item_code in item_codes:
        sync_item_batches(item_code)

def medicine_return_on_cancel(doc, method=None):
    MedicineReturn.on_cancel(doc)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def get_medicine_return_batch_query(doctype, txt, searchfield, start, page_len, filters):
    """Return all batches for the selected item, including zero-stock batches."""

    filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})
    item_code = filters.get("item_code")

    if not item_code:
        return []

    pick_based_on = frappe.db.get_single_value(
        "Stock Settings", "pick_serial_and_batch_based_on"
    )

    order_by = (
        "b.expiry_date ASC, b.creation ASC"
        if pick_based_on == "Expiry"
        else "b.creation ASC"
    )

    search_text = f"%{txt}%"

    return frappe.db.sql(f"""
        SELECT
            b.name,
            b.batch_id,
            b.item_name,
            b.expiry_date
        FROM `tabBatch` b
        WHERE b.item = %s
          AND IFNULL(b.disabled, 0) = 0
          AND (
              b.name LIKE %s
              OR IFNULL(b.batch_id, '') LIKE %s
          )
        ORDER BY {order_by}
        LIMIT %s, %s
    """, (
        item_code,
        search_text,
        search_text,
        start,
        page_len
    ))


@frappe.whitelist()
def get_sales_invoice_for_medicine_return(sales_invoice):
    """Fetch complete invoice header, payment mode/account, patient info, and returnable stock items."""
    if not sales_invoice or not frappe.db.exists("Sales Invoice", sales_invoice):
        return {"valid": False, "message": f"Sales Invoice {sales_invoice} not found."}

    si = frappe.get_doc("Sales Invoice", sales_invoice)
    if si.docstatus != 1 or si.is_return:
        return {"valid": False, "message": "Only submitted regular Sales Invoices are eligible for Medicine Return."}

    # Already returned qty per (item_code, batch_no)
    returned_rows = frappe.db.sql("""
        SELECT mri.item_code, IFNULL(mri.batch_no, '') AS batch_no, SUM(IFNULL(mri.qty, 0)) AS returned_qty
        FROM `tabMedicine Return Item` mri
        INNER JOIN `tabMedicine Return` mr ON mr.name = mri.parent
        WHERE mr.original_purchase_reference = %s
          AND mr.docstatus = 1
        GROUP BY mri.item_code, IFNULL(mri.batch_no, '')
    """, (si.name,), as_dict=True)

    returned_map = {}
    for r in returned_rows:
        returned_map[(r.item_code, r.batch_no)] = flt(r.returned_qty)

    # 1. Resolve Patient ID, Patient Name, and Mobile Number
    patient_id = (si.get("patient") or "").strip()
    patient_name = (si.get("patient_name") or "").strip()
    mobile = ""

    if not patient_id and si.get("customer"):
        pat_row = frappe.db.get_value(
            "Patient",
            {"customer": si.customer},
            ["name", "patient_name", "mobile"],
            as_dict=True,
        )
        if pat_row:
            patient_id = pat_row.name or ""
            if not patient_name:
                patient_name = pat_row.patient_name or ""
            mobile = pat_row.mobile or ""

    if patient_id and (not patient_name or not mobile):
        pat_info = frappe.db.get_value(
            "Patient",
            patient_id,
            ["patient_name", "mobile"],
            as_dict=True,
        )
        if pat_info:
            if not patient_name:
                patient_name = pat_info.patient_name or ""
            if not mobile:
                mobile = pat_info.mobile or ""

    if not patient_name:
        patient_name = (si.get("customer_name") or "").strip()

    if not patient_id and patient_name:
        matches = frappe.get_all(
            "Patient",
            filters={"patient_name": patient_name},
            fields=["name", "mobile"],
            limit=2,
        )
        if len(matches) == 1:
            patient_id = matches[0].name
            if not mobile and matches[0].mobile:
                mobile = matches[0].mobile
    if not mobile and si.get("contact_mobile"):
        mobile = si.contact_mobile

    # 2. Resolve Refund Mode & Refund Payment Account from Sales Invoice Payments (or default Cash account)
    refund_mode = "Cash"
    refund_account = ""
    for p in si.get("payments") or []:
        if flt(p.amount) > 0:
            mop = (p.mode_of_payment or "").strip()
            if "upi" in mop.lower():
                refund_mode = "UPI"
            elif "bank" in mop.lower() or "card" in mop.lower() or "neft" in mop.lower():
                refund_mode = "Bank"
            else:
                refund_mode = "Cash"
            if p.account and frappe.db.exists("Account", p.account):
                acc_type = frappe.db.get_value("Account", p.account, "account_type")
                expected = "Cash" if refund_mode == "Cash" else "Bank"
                if acc_type == expected:
                    refund_account = p.account
            break

    if not refund_account:
        expected_type = "Cash" if refund_mode == "Cash" else "Bank"
        refund_account = frappe.db.get_value(
            "Account",
            {"company": si.company, "account_type": expected_type, "is_group": 0, "disabled": 0},
            "name",
        ) or ""

    # 3. Resolve Facility Type (Hospital vs Clinic)
    facility = "Hospital"
    if (
        (si.get("naming_series") or "").upper().startswith("CLINIC")
        or "clinic" in (si.get("title") or "").lower()
        or "clinic" in (si.get("custom_facility_type") or "").lower()
    ):
        facility = "Clinic"

    # 4. Fetch all returnable stock items with full batch, expiry, MRP, stock, and valuation details
    eligible_items = []
    for row in si.items or []:
        if not row.item_code or row.item_code == "Previous Due":
            continue
        item_meta = frappe.db.get_value(
            "Item",
            row.item_code,
            [
                "is_stock_item",
                "item_name",
                "item_group",
                "stock_uom",
                "has_batch_no",
                "custom_no_of_qtypacks",
                "valuation_rate",
                "last_purchase_rate",
            ],
            as_dict=True,
        )
        if not item_meta or not item_meta.is_stock_item:
            continue

        batch_no = (row.get("batch_no") or "").strip()
        already_returned = returned_map.get((row.item_code, batch_no), 0.0)
        remaining_qty = flt(row.qty) - already_returned
        if remaining_qty <= 0:
            continue

        expiry_date = row.get("custom_expiry_date") or ""
        mrp = flt(row.get("custom_mrp") or row.get("price_list_rate") or row.get("rate"))

        if batch_no:
            b_info = frappe.db.get_value("Batch", batch_no, ["expiry_date", "custom_mrp"], as_dict=True)
            if b_info:
                if not expiry_date:
                    expiry_date = b_info.expiry_date or ""
                if flt(b_info.custom_mrp) > 0:
                    pack_qty = flt(item_meta.custom_no_of_qtypacks)
                    if item_meta.item_group == "Tablets" and item_meta.stock_uom == "Nos" and pack_qty > 0:
                        mrp = flt(b_info.custom_mrp) / pack_qty
                    else:
                        mrp = flt(b_info.custom_mrp)

        warehouse = row.get("warehouse") or si.get("set_warehouse") or "Pharmacy - SH"
        avail_stock = 0.0
        if batch_no:
            from erpnext.stock.doctype.batch.batch import get_batch_qty
            avail_stock = flt(get_batch_qty(batch_no=batch_no, warehouse=warehouse, item_code=row.item_code))
        else:
            avail_stock = flt(frappe.db.get_value("Bin", {"item_code": row.item_code, "warehouse": warehouse}, "actual_qty"))

        bin_val = flt(frappe.db.get_value("Bin", {"item_code": row.item_code, "warehouse": warehouse}, "valuation_rate"))
        val_rate = bin_val or flt(item_meta.valuation_rate) or flt(item_meta.last_purchase_rate) or flt(mrp)

        conv = flt(row.conversion_factor) or 1.0
        eligible_items.append({
            "item_code": row.item_code,
            "item_name": row.item_name or item_meta.item_name,
            "item_group": item_meta.item_group,
            "stock_uom": item_meta.stock_uom,
            "uom": row.uom or item_meta.stock_uom,
            "conversion_factor": conv,
            "batch_no": batch_no,
            "expiry_date": expiry_date,
            "mrp": flt(mrp, 4),
            "qty": remaining_qty,
            "stock_qty": remaining_qty * conv,
            "custom_available_stock": avail_stock,
            "valuation_rate": flt(val_rate, 4),
            "refund_amount": flt(flt(mrp, 4) * remaining_qty, 2),
        })

    if not eligible_items:
        return {"valid": False, "message": "No returnable stock items remain on this Sales Invoice."}

    first_stock = eligible_items[0]["custom_available_stock"] if eligible_items else 0.0
    remarks = f"Return against Sales Invoice {si.name} (Dated: {si.posting_date})"

    return {
        "valid": True,
        "sales_invoice": si.name,
        "company": si.company,
        "patient": patient_id,
        "patient_name": patient_name,
        "mobile_number": mobile,
        "refund_mode": refund_mode,
        "refund_account": refund_account,
        "facility_type": facility,
        "available_stock": first_stock,
        "remarks": remarks,
        "items": eligible_items,
    }
