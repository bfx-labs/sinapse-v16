import re
import frappe
from frappe.model.naming import make_autoname


def autoname_practitioner(doc, method=None):
    practitioner_name = (doc.practitioner_name or "").strip()
    if not practitioner_name:
        parts = [doc.first_name, doc.middle_name, doc.last_name]
        practitioner_name = " ".join(p.strip() for p in parts if p and p.strip())
        doc.practitioner_name = practitioner_name

    # Remove Dr prefix
    practitioner_name = re.sub(
        r"^dr\s*\.?\s*",
        "",
        practitioner_name,
        flags=re.IGNORECASE
    ).strip()

    # Extract first name
    first_name = practitioner_name.split()[0] if practitioner_name else ""
    first_name = re.sub(r"[^A-Za-z0-9]", "", first_name).upper()

    if not first_name:
        frappe.throw("Please enter a valid Practitioner Name.")

    # One global sequence for all practitioners
    sequence = make_autoname("PRACTITIONER-.####").split("-")[-1]

    doc.name = f"{first_name}-{sequence}"


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def practitioner_link_query(doctype, txt, searchfield, start, page_len, filters):
    filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})

    or_filters = []
    if txt:
        or_filters = [
            ["Healthcare Practitioner", "name", "like", f"%{txt}%"],
            ["Healthcare Practitioner", "practitioner_name", "like", f"%{txt}%"]
        ]

    practitioners = frappe.get_list(
        "Healthcare Practitioner",
        filters=filters,
        or_filters=or_filters,
        fields=["name", "practitioner_name"],
        order_by="name asc",
        start=start,
        page_length=page_len
    )

    return [[p.name, p.practitioner_name] for p in practitioners]



# Sort practitioners by the numeric sequence at the end of their ID
@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def practitioner_link_query(doctype, txt, searchfield, start, page_len, filters):
    filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})

    or_filters = []
    if txt:
        or_filters = [
            ["Healthcare Practitioner", "name", "like", f"%{txt}%"],
            ["Healthcare Practitioner", "practitioner_name", "like", f"%{txt}%"]
        ]

    records = frappe.get_list(
        "Healthcare Practitioner",
        filters=filters,
        or_filters=or_filters,
        fields=["name", "practitioner_name"],
        page_length=500
    )

    records.sort(
        key=lambda p: int(p.name.rsplit("-", 1)[-1])
        if p.name.rsplit("-", 1)[-1].isdigit() else 999999
    )

    start = int(start or 0)
    page_len = int(page_len or 20)

    return [
        [p.name, p.practitioner_name]
        for p in records[start:start + page_len]
    ]


SCHEDULE_NAME = "24x7 - 5 Min Slot"
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _build_5min_slots():
    slots = []
    for day in DAYS:
        for minutes in range(0, 24 * 60, 5):
            h1, m1 = divmod(minutes, 60)
            end = minutes + 5
            if end >= 24 * 60:
                to_time = "23:59:59"
            else:
                h2, m2 = divmod(end, 60)
                to_time = f"{h2:02d}:{m2:02d}:00"
            slots.append({
                "day": day,
                "from_time": f"{h1:02d}:{m1:02d}:00",
                "to_time": to_time,
                "duration": 5,
                "maximum_appointments": 0,
            })
    return slots


def ensure_24x7_schedule():
    """Create or rebuild the 24-hour / 5-minute Practitioner Schedule with individual 5-min rows."""
    if frappe.db.exists("Practitioner Schedule", SCHEDULE_NAME):
        sched = frappe.get_doc("Practitioner Schedule", SCHEDULE_NAME)
        if len(sched.time_slots) >= 24 * 12 * 7:
            return SCHEDULE_NAME
        sched.set("time_slots", _build_5min_slots())
        sched.save(ignore_permissions=True)
        return sched.name

    sched = frappe.new_doc("Practitioner Schedule")
    sched.schedule_name = SCHEDULE_NAME
    sched.set("time_slots", _build_5min_slots())
    sched.insert(ignore_permissions=True)
    return sched.name


def _get_default_service_unit(doc=None):
    if doc and doc.practitioner_schedules:
        for row in doc.practitioner_schedules:
            if row.service_unit:
                return row.service_unit
    return frappe.db.get_value(
        "Healthcare Service Unit",
        {"is_group": 0, "allow_appointments": 1},
        "name",
    ) or frappe.db.get_value("Healthcare Service Unit", {"is_group": 0}, "name")


def attach_24x7_schedule(doc, method=None):
    """Set ONLY the 24x7 - 5 Min Slot schedule on a Healthcare Practitioner (preserving Service Unit)."""
    schedule_name = ensure_24x7_schedule()
    default_su = _get_default_service_unit(doc)

    doc.set("practitioner_schedules", [{
        "schedule": schedule_name,
        "service_unit": default_su,
    }])


def apply_24x7_schedule_to_all_practitioners():
    """One-time utility: attach the 24x7 - 5 Min Slot schedule with Service Unit to all practitioners."""
    schedule_name = ensure_24x7_schedule()
    practitioners = frappe.get_all("Healthcare Practitioner", pluck="name")
    updated = 0
    for name in practitioners:
        doc = frappe.get_doc("Healthcare Practitioner", name)
        before = [(r.schedule, r.service_unit) for r in (doc.practitioner_schedules or [])]
        attach_24x7_schedule(doc)
        after = [(r.schedule, r.service_unit) for r in (doc.practitioner_schedules or [])]
        if before != after:
            doc.save(ignore_permissions=True)
            updated += 1
    frappe.db.commit()
    print(f"Schedule '{schedule_name}' attached/updated on {updated} / {len(practitioners)} practitioners.")
