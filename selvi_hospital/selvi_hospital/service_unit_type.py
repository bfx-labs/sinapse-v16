import frappe


def enforce_day_hours(doc, method=None):
    if (doc.uom or "").strip() == "Day" and int(doc.no_of_hours or 0) != 24:
        doc.no_of_hours = 24
