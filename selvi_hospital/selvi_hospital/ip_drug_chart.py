import frappe
from frappe import _


def lock_saved_chart_entries(doc, method=None):
    if doc.is_new() or not doc.name or frappe.flags.get("allow_chart_edit"):
        return

    existing_rows = {
        r.name: r
        for r in frappe.get_all(
            "IP Drug Investigation Entry",
            filters={"parent": doc.name, "parentfield": "custom_ip_drug_chart"},
            fields=[
                "name",
                "entry_datetime",
                "entry_type",
                "investigation_test",
                "reading_value",
                "dose_given",
                "vital_signs",
                "medication",
                "drug_code",
                "service_request",
                "recorded_by",
                "remarks",
            ],
        )
    }

    current_rows = doc.get("custom_ip_drug_chart") or []
    current_names = {r.name for r in current_rows if r.name and not r.get("__islocal")}

    for old_name in existing_rows:
        if old_name not in current_names:
            frappe.throw(
                _("Saved Drug & Investigation Chart row {0} cannot be deleted once recorded.").format(old_name)
            )

    tracked_fields = [
        "entry_datetime",
        "entry_type",
        "investigation_test",
        "reading_value",
        "dose_given",
        "vital_signs",
        "medication",
        "drug_code",
        "service_request",
        "recorded_by",
        "remarks",
    ]

    for r in current_rows:
        if r.name in existing_rows:
            old = existing_rows[r.name]
            for fn in tracked_fields:
                old_val = "" if old.get(fn) is None else str(old.get(fn))
                new_val = "" if r.get(fn) is None else str(r.get(fn))
                if old_val != new_val:
                    frappe.throw(
                        _("Chart entry #{0} ({1}) is already recorded and cannot be edited.").format(
                            r.idx or r.name, fn
                        )
                    )
