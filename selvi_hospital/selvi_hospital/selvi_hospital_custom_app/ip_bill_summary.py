import frappe
from frappe.model.document import Document


class IPBillSummary(Document):
    def on_submit(self):
        if self.consolidated_sales_invoice:
            return

        customer = frappe.db.get_value("Patient", self.patient, "customer")
        if not customer:
            frappe.throw(
                frappe._("No Customer is linked to Patient {0}.").format(self.patient)
            )

        si_items = []
        for row in self.get("items", []):
            if row.invoiced or not row.item_code:
                continue
            si_items.append({
                "item_code": row.item_code,
                "item_name": row.item_name or row.item_code,
                "qty": row.quantity or 1,
                "uom": row.uom or row.stock_uom,
                "stock_uom": row.stock_uom,
                "conversion_factor": row.conversion_factor or 1,
                "rate": row.rate or 0,
            })

        if not si_items:
            frappe.msgprint(frappe._("No unbilled items found to create a Sales Invoice."))
            return

        si = frappe.get_doc({
            "doctype": "Sales Invoice",
            "patient": self.patient,
            "customer": customer,
            "company": "Selvi Hospital",
            "posting_date": self.bill_date or None,
            "set_posting_time": 1,
            "update_stock": 0,
            "allocate_advances_automatically": 1,
            "items": si_items,
        })

        # Carry over discount if the field exists on IP Bill Summary
        if self.get("discount_amount"):
            si.apply_discount_on = self.get("apply_discount_on") or "Grand Total"
            si.discount_amount = self.get("discount_amount")

        si.flags.ignore_permissions = True
        si.flags.ignore_mandatory = True
        si.set_missing_values()
        si.set_advances()
        si.calculate_taxes_and_totals()
        si.insert()

        self.db_set("consolidated_sales_invoice", si.name)
