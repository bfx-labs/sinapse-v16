import frappe
from frappe.utils import flt


@frappe.whitelist()
def get_service_unit_type_pricing():
    rows = frappe.db.sql(
        """
        SELECT
            name,
            service_unit_type,
            disabled,
            IFNULL(rate, 0) AS rate,
            IFNULL(custom_room_rent__charge, 0) AS room_rent,
            IFNULL(custom_nursing_charge, 0) AS nursing_charge,
            IFNULL(custom_house_keeping_charge, 0) AS housekeeping_charge
        FROM `tabHealthcare Service Unit Type`
        """,
        as_dict=True,
    )
    pricing_map = {}
    for r in rows:
        rent = flt(r.room_rent)
        nursing = flt(r.nursing_charge)
        hk = flt(r.housekeeping_charge)
        rate = flt(r.rate)
        total = rate if rate > 0 else (rent + nursing + hk)
        pricing_map[r.name] = {
            "total": total,
            "room_rent": rent,
            "nursing_charge": nursing,
            "housekeeping_charge": hk,
            "disabled": r.disabled,
        }
    return pricing_map


def sync_service_unit_and_type(doc, method=None):
    rent = flt(doc.get("custom_room_rent__charge"))
    nursing = flt(doc.get("custom_nursing_charge"))
    hk = flt(doc.get("custom_house_keeping_charge"))
    entered_rate = flt(doc.get("custom_total_rate"))

    # If user picked an existing Service Unit Type and left unit charges 0, pull charges from the Type
    if doc.service_unit_type and rent == 0 and nursing == 0 and hk == 0 and entered_rate == 0:
        sut = frappe.db.get_value(
            "Healthcare Service Unit Type",
            doc.service_unit_type,
            ["rate", "custom_room_rent__charge", "custom_nursing_charge", "custom_house_keeping_charge"],
            as_dict=True,
        )
        if sut:
            rent = flt(sut.custom_room_rent__charge)
            nursing = flt(sut.custom_nursing_charge)
            hk = flt(sut.custom_house_keeping_charge)
            entered_rate = flt(sut.rate)
            doc.custom_room_rent__charge = rent
            doc.custom_nursing_charge = nursing
            doc.custom_house_keeping_charge = hk

    total = (rent + nursing + hk) if (rent + nursing + hk) > 0 else entered_rate
    doc.custom_total_rate = total

    if doc.is_group:
        return

    # Auto-create a matching Service Unit Type if none was selected on a billable/inpatient room
    if not doc.service_unit_type and (doc.inpatient_occupancy or total > 0):
        type_name = (doc.healthcare_service_unit_name or "").strip()
        if type_name:
            if not frappe.db.exists("Healthcare Service Unit Type", type_name):
                sut_doc = frappe.new_doc("Healthcare Service Unit Type")
                sut_doc.service_unit_type = type_name
                sut_doc.inpatient_occupancy = 1 if doc.inpatient_occupancy else 0
                sut_doc.allow_appointments = 1 if doc.allow_appointments else 0
                sut_doc.is_billable = 1 if total > 0 else 0
                sut_doc.rate = total
                sut_doc.custom_room_rent__charge = rent
                sut_doc.custom_nursing_charge = nursing
                sut_doc.custom_house_keeping_charge = hk
                sut_doc.insert(ignore_permissions=True)
            doc.service_unit_type = type_name

    # Keep linked Service Unit Type pricing updated when charges are edited directly on Healthcare Service Unit
    if doc.service_unit_type and frappe.db.exists("Healthcare Service Unit Type", doc.service_unit_type) and total > 0:
        frappe.db.set_value(
            "Healthcare Service Unit Type",
            doc.service_unit_type,
            {
                "rate": total,
                "custom_room_rent__charge": rent,
                "custom_nursing_charge": nursing,
                "custom_house_keeping_charge": hk,
                "is_billable": 1,
            },
            update_modified=False,
        )
