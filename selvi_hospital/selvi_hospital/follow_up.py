import re
import frappe
from frappe.utils import getdate, flt, add_days, add_months, now_datetime, today


def get_interval_details(doc):
    interval = doc.custom_follow_up_interval
    values = {
        "Days": doc.custom_follow_up_days,
        "Weeks": doc.custom_follow_up_weeks,
        "Months": doc.custom_follow_up_months,
    }
    value = values.get(interval)
    if interval not in values or not value or value <= 0:
        return None
    visits = doc.custom_number_of_visits or 1
    if visits < 1:
        return None
    return interval, value, visits


def calculate_visit_date(start_date, interval, value, visit_number):
    multiplier = value * visit_number
    if interval == "Days":
        return add_days(start_date, multiplier)
    if interval == "Weeks":
        return add_days(start_date, multiplier * 7)
    if interval == "Months":
        return add_months(start_date, multiplier)


def expand_schedule_row_dates(srow, fallback_start):
    start = getdate(srow.visited_date) if srow.get("visited_date") else getdate(fallback_start)
    spec = (srow.get("custom_specific_days") or "").strip()
    dates = []
    if spec:
        for tok in re.split(r"[,\s]+", spec):
            if tok.isdigit() and int(tok) > 0:
                dates.append(add_days(start, int(tok) - 1))
    else:
        n = int(srow.get("custom_duration_days") or 0)
        step = max(1, int(srow.get("custom_interval_days") or 1))
        if n > 0:
            for i in range(n):
                dates.append(add_days(start, i * step))
        elif srow.get("next_visit_date"):
            dates.append(getdate(srow.next_visit_date))
    return sorted(set(dates))


def set_follow_up_date(doc, method=None):
    all_dates = []
    start_fallback = doc.encounter_date or frappe.utils.today()
    for r in (doc.get("custom_follow_up_schedule") or []):
        if not (r.get("custom_item") or "").strip():
            r.custom_doses_per_day = 0
        elif int(r.get("custom_doses_per_day") or 0) < 1:
            r.custom_doses_per_day = 1
        all_dates.extend(expand_schedule_row_dates(r, start_fallback))
    if all_dates:
        doc.custom_follow_up_date = sorted(all_dates)[0]
        return

    details = get_interval_details(doc)
    if not details:
        doc.custom_follow_up_date = None
        return
    if not doc.encounter_date:
        frappe.throw("Please select Encounter Date before scheduling follow-ups.")
    interval, value, visits = details
    doc.custom_follow_up_date = calculate_visit_date(getdate(doc.encounter_date), interval, value, 1)


def sync_patient_follow_up(doc, method=None):
    if not doc.patient:
        return

    patient = frappe.get_doc("Patient", doc.patient)
    existing_rows = [
        row for row in (patient.get("custom_follow_up_date") or [])
        if row.custom_patient_encounter == doc.name
    ]

    if doc.get("inpatient_record"):
        for row in existing_rows:
            if row.status not in ("Visited", "Completed") and row.get("custom_item_status") != "Taken":
                patient.remove(row)
        if existing_rows:
            patient.save(ignore_permissions=True)
        return

    schedule_rows = list(doc.get("custom_follow_up_schedule") or [])
    details = get_interval_details(doc)

    if not schedule_rows and not details:
        for row in existing_rows:
            if row.status not in ("Visited", "Completed") and row.get("custom_item_status") != "Taken":
                patient.remove(row)
        if existing_rows:
            patient.save(ignore_permissions=True)
        return

    completed_rows = [
        row for row in existing_rows
        if row.status in ("Visited", "Completed") or row.get("custom_item_status") == "Taken"
    ]
    completed_keys = {
        (str(getdate(r.next_visit_date)), r.get("custom_item") or "", r.get("custom_follow_up_note") or "", int(r.get("custom_dose_number") or 1))
        for r in completed_rows if r.next_visit_date
    }

    for row in existing_rows:
        if row not in completed_rows:
            patient.remove(row)

    start_date = getdate(doc.encounter_date) if doc.encounter_date else getdate()

    if schedule_rows:
        for srow in schedule_rows:
            dates = expand_schedule_row_dates(srow, start_date)
            item_code = srow.get("custom_item") or ""
            dosage = srow.get("custom_dosage_route") or ""
            note = srow.get("custom_follow_up_note") or ""
            step = max(1, int(srow.get("custom_interval_days") or 1))
            if item_code:
                doses_per_day = max(1, min(6, int(srow.get("custom_doses_per_day") or 1)))
                srow.custom_doses_per_day = doses_per_day
                loop_count = doses_per_day
            else:
                doses_per_day = 0
                srow.custom_doses_per_day = 0
                loop_count = 1
            for vdate in dates:
                for dose_num in range(1, loop_count + 1):
                    actual_dose_num = dose_num if item_code else 0
                    key = (str(vdate), item_code, note, actual_dose_num)
                    if key in completed_keys:
                        continue
                    row = patient.append("custom_follow_up_date", {})
                    row.visited_date = getdate(srow.visited_date) if srow.get("visited_date") else start_date
                    row.days = step
                    row.intervals = "Days"
                    row.next_visit_date = vdate
                    row.custom_item = item_code or None
                    row.custom_dosage_route = dosage
                    row.custom_doses_per_day = doses_per_day
                    row.custom_dose_number = actual_dose_num
                    row.custom_follow_up_note = note
                    row.custom_item_status = "Pending" if item_code else ""
                    row.status = "Not Visited"
                    row.custom_patient_encounter = doc.name
    elif details:
        interval, value, visits = details
        remaining_visits = max(0, visits - len(completed_rows))
        for index in range(len(completed_rows) + 1, len(completed_rows) + remaining_visits + 1):
            vdate = calculate_visit_date(start_date, interval, value, index)
            row = patient.append("custom_follow_up_date", {})
            row.visited_date = start_date
            row.days = value
            row.intervals = interval
            row.next_visit_date = vdate
            row.custom_doses_per_day = 0
            row.custom_dose_number = 0
            row.status = "Not Visited"
            row.custom_patient_encounter = doc.name

    patient.save(ignore_permissions=True)


def _get_selling_rate(item_code):
    if not item_code:
        return 0.0
    rate = frappe.db.get_value(
        "Item Price",
        {"item_code": item_code, "price_list": "Standard Selling", "selling": 1},
        "price_list_rate",
    )
    if rate is None:
        rate = frappe.db.get_value("Item", item_code, "standard_rate")
    return flt(rate)


def link_appointment_to_follow_up(doc, method=None):
    if not doc.patient or not doc.appointment_date or doc.status == "Cancelled":
        return

    appt_date = getdate(doc.appointment_date)
    matches = frappe.db.sql("""
        SELECT name, next_visit_date, custom_item, custom_dosage_route, custom_follow_up_note, custom_patient_encounter
        FROM `tabReview`
        WHERE parenttype = 'Patient'
          AND parentfield = 'custom_follow_up_date'
          AND parent = %(patient)s
          AND IFNULL(status, 'Not Visited') NOT IN ('Visited', 'Completed')
          AND next_visit_date = %(appt_date)s
        ORDER BY idx ASC
    """, {"patient": doc.patient, "appt_date": str(appt_date)}, as_dict=True)

    if not matches:
        return

    now_dt = now_datetime()
    summary_parts = []
    source_enc = None
    no_fee_checked = bool(doc.get("custom_no_fee"))
    existing_review_ids = {r.review_id for r in (doc.get("custom_follow_up_drugs") or []) if r.get("review_id")}
    added_drugs = False

    for m in matches:
        frappe.db.set_value("Review", m.name, {
            "status": "Visited",
            "custom_follow_up_appointment": doc.name,
            "custom_completed_on": now_dt,
        }, update_modified=True)
        if not source_enc and m.custom_patient_encounter:
            source_enc = m.custom_patient_encounter
        label = m.custom_item or "Follow-up Consultation"
        if m.custom_dosage_route:
            label += f" ({m.custom_dosage_route})"
        if m.custom_follow_up_note:
            label += f" - {m.custom_follow_up_note}"
        summary_parts.append(label)

        if no_fee_checked and m.custom_item and m.name not in existing_review_ids:
            rate = _get_selling_rate(m.custom_item)
            doc.append("custom_follow_up_drugs", {
                "item_code": m.custom_item,
                "dosage_route": m.custom_dosage_route or "",
                "qty": 1.0,
                "rate": rate,
                "amount": rate,
                "note": m.custom_follow_up_note or "",
                "review_id": m.name,
            })
            added_drugs = True

    frappe.db.set_value("Patient Appointment", doc.name, {
        "custom_is_follow_up_revisit": 1,
        "custom_source_encounter": source_enc,
        "custom_follow_up_items_summary": "\n".join(summary_parts),
    }, update_modified=False)
    if added_drugs:
        doc.save(ignore_permissions=True)


@frappe.whitelist()
def create_appointment_drug_invoice(appointment_name):
    if not appointment_name or not frappe.db.exists("Patient Appointment", appointment_name):
        frappe.throw("Patient Appointment not found.")

    appt = frappe.get_doc("Patient Appointment", appointment_name)
    if appt.get("custom_follow_up_invoice") and frappe.db.exists("Sales Invoice", appt.custom_follow_up_invoice):
        return appt.custom_follow_up_invoice

    unbilled = [r for r in (appt.get("custom_follow_up_drugs") or []) if r.item_code and not r.invoiced]
    if not unbilled:
        frappe.throw("Please select at least one unbilled Drug / Injection in Today's Scheduled Drugs / Injections.")

    customer = frappe.db.get_value("Patient", appt.patient, "customer")
    if not customer:
        frappe.throw(f"No Customer linked to Patient {appt.patient}.")

    si = frappe.new_doc("Sales Invoice")
    si.patient = appt.patient
    si.patient_name = appt.patient_name
    si.customer = customer
    si.company = appt.company or "Selvi Hospital"
    si.posting_date = appt.appointment_date or today()
    si.ref_practitioner = appt.practitioner

    for row in unbilled:
        si.append("items", {
            "item_code": row.item_code,
            "qty": flt(row.qty) or 1.0,
            "rate": flt(row.rate) if flt(row.rate) > 0 else _get_selling_rate(row.item_code),
        })

    si.set_missing_values()
    si.calculate_taxes_and_totals()
    si.insert(ignore_permissions=True)

    now_dt = now_datetime()
    for row in unbilled:
        row.invoiced = 1
        if row.review_id and frappe.db.exists("Review", row.review_id):
            frappe.db.set_value("Review", row.review_id, {
                "status": "Visited",
                "custom_item_status": "Taken",
                "custom_sales_invoice": si.name,
                "custom_completed_on": now_dt,
            }, update_modified=True)

    appt.custom_follow_up_invoice = si.name
    appt.save(ignore_permissions=True)
    frappe.db.commit()
    return si.name


@frappe.whitelist()
def get_appointment_followup_drugs(appointment_name):
    if not appointment_name or not frappe.db.exists("Patient Appointment", appointment_name):
        return {"has_drugs": False}

    appt = frappe.get_doc("Patient Appointment", appointment_name)
    if not appt.get("custom_no_fee"):
        return {"has_drugs": False}

    drugs = []
    for r in (appt.get("custom_follow_up_drugs") or []):
        if r.item_code:
            drugs.append({
                "item_code": r.item_code,
                "item_name": frappe.db.get_value("Item", r.item_code, "item_name") or r.item_code,
                "dosage_route": r.dosage_route or "",
                "qty": flt(r.qty) or 1.0,
                "note": r.note or "",
            })

    return {
        "has_drugs": bool(drugs),
        "appointment": appt.name,
        "source_encounter": appt.get("custom_source_encounter") or "",
        "drugs": drugs,
    }


@frappe.whitelist()
def get_patient_drug_chart(patient, encounter=None):
    if not patient or not frappe.db.exists("Patient", patient):
        return []
    conds = ["parenttype = 'Patient'", "parentfield = 'custom_follow_up_date'", "parent = %(patient)s", "IFNULL(custom_item, '') != ''"]
    vals = {"patient": patient}
    if encounter:
        conds.append("custom_patient_encounter = %(encounter)s")
        vals["encounter"] = encounter

    rows = frappe.db.sql(f"""
        SELECT name, next_visit_date, custom_item, custom_dosage_route,
               CASE WHEN IFNULL(custom_item, '') = '' THEN 0 ELSE IFNULL(custom_doses_per_day, 1) END AS doses_per_day,
               CASE WHEN IFNULL(custom_item, '') = '' THEN 0 ELSE IFNULL(custom_dose_number, 1) END AS dose_number,
               custom_item_status, custom_follow_up_note, custom_compliance_remarks,
               status, custom_completed_on, custom_patient_encounter, custom_follow_up_appointment
        FROM `tabReview`
        WHERE {" AND ".join(conds)}
        ORDER BY next_visit_date ASC, custom_item ASC, custom_dose_number ASC
    """, vals, as_dict=True)

    today_dt = getdate()
    for r in rows:
        nd = getdate(r.next_visit_date) if r.next_visit_date else today_dt
        r["is_past"] = bool(nd < today_dt)
        r["is_today"] = bool(nd == today_dt)
        r["is_future"] = bool(nd > today_dt)
        r["is_confirmed"] = bool(r.custom_item_status == "Taken" or (not r.custom_item and r.status in ("Visited", "Completed")))
    return rows


@frappe.whitelist()
def confirm_dose_tick(review_id, remarks=None):
    if not review_id or not frappe.db.exists("Review", review_id):
        frappe.throw("Follow-up dose record not found.")
    row = frappe.get_doc("Review", review_id)
    if row.next_visit_date and getdate(row.next_visit_date) < getdate():
        frappe.throw("Previous days' entries are locked and cannot be edited.")
    if row.get("custom_item_status") == "Taken" or (not row.get("custom_item") and row.status in ("Visited", "Completed")):
        frappe.throw("This dose has already been confirmed and locked.")
    if not frappe.has_permission("Patient", "write", row.parent):
        frappe.throw("Not permitted to update this patient's drug chart.", frappe.PermissionError)

    now_dt = now_datetime()
    frappe.db.set_value("Review", review_id, {
        "status": "Visited",
        "custom_item_status": "Taken" if row.get("custom_item") else "",
        "custom_compliance_remarks": remarks or row.get("custom_compliance_remarks") or "",
        "custom_completed_on": now_dt,
    }, update_modified=True)
    frappe.db.commit()
    return {"ok": True}


@frappe.whitelist()
def update_follow_up_tracking(review_id, visit_status, item_status=None, compliance_remarks=None):
    if not review_id or not frappe.db.exists("Review", review_id):
        frappe.throw("Follow-up record not found.")
    row = frappe.get_doc("Review", review_id)
    if row.next_visit_date and getdate(row.next_visit_date) < getdate():
        frappe.throw("Previous days' follow-up records are locked and cannot be edited.")
    if not frappe.has_permission("Patient", "write", row.parent):
        frappe.throw("Not permitted to update this patient's follow-up.", frappe.PermissionError)

    now_dt = now_datetime()
    updates = {
        "status": visit_status or "Not Visited",
        "custom_item_status": item_status or "",
        "custom_compliance_remarks": compliance_remarks or "",
        "custom_completed_on": now_dt if (visit_status == "Visited" or item_status == "Taken") else None,
    }
    frappe.db.set_value("Review", review_id, updates, update_modified=True)
    frappe.db.commit()
    return {"ok": True}
