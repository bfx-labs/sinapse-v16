import frappe

def format_patient_name(doc, method=None):
    import re

    # Preserve existing name formatting
    for field in ("first_name", "middle_name", "last_name"):
        value = getattr(doc, field, None)
        if value:
            setattr(doc, field, value.strip().title())

    if doc.patient_name:
        doc.patient_name = doc.patient_name.strip().title()




def validate_duplicate_patient(doc, method=None):
    import re

    mobile = re.sub(r"\D", "", doc.mobile or "")
    raw_name = doc.patient_name or " ".join(
        filter(None, [
            doc.first_name,
            doc.middle_name,
            doc.last_name
        ])
    )
    patient_name = " ".join(raw_name.strip().lower().split())

    if not mobile or not patient_name:
        return

    patients = frappe.get_all(
        "Patient",
        filters={"mobile": doc.mobile},
        fields=["name", "patient_name"]
    )

    for patient in patients:
        existing_name = " ".join(
            (patient.patient_name or "").strip().lower().split()
        )

        if patient_name == existing_name:
            frappe.throw(
                f"Patient already exists: {patient.name}. "
                "Please use the existing Patient record.",
                title="Duplicate Patient"
            )


@frappe.whitelist()
def get_previous_patient_encounters(patient, current_encounter=None):
    if not patient:
        return []

    if not frappe.has_permission("Patient", "read", patient):
        frappe.throw("Not permitted to view this patient's records.")

    filters = {
        "patient": patient,
        "docstatus": ["!=", 2]
    }

    current_date = None
    current_creation = None
    if current_encounter and frappe.db.exists("Patient Encounter", current_encounter):
        filters["name"] = ["!=", current_encounter]
        cur = frappe.db.get_value(
            "Patient Encounter",
            current_encounter,
            ["encounter_date", "creation"],
            as_dict=True,
        )
        if cur:
            current_date = frappe.utils.getdate(cur.encounter_date) if cur.encounter_date else None
            current_creation = cur.creation

    records = frappe.get_list(
        "Patient Encounter",
        filters=filters,
        fields=["name", "encounter_date", "creation", "status",
                "practitioner_name", "medical_department",
                "custom_advice", "custom_investigation_findings", "custom_encounter_note"],
        order_by="encounter_date desc, creation desc",
        limit_page_length=0
    )

    result = []

    for record in records:
        if current_date and record.encounter_date:
            rec_date = frappe.utils.getdate(record.encounter_date)
            if rec_date > current_date:
                continue
            if rec_date == current_date and current_creation and record.creation and record.creation >= current_creation:
                continue

        doc = frappe.get_doc("Patient Encounter", record.name)

        if not frappe.has_permission(
            "Patient Encounter", "read", doc=doc
        ):
            continue

        data = dict(record)

        for field in (
            "symptoms",
            "diagnosis",
            "drug_prescription",
            "lab_test_prescription",
            "procedure_prescription"
        ):
            data[field] = [
                row.as_dict()
                for row in doc.get(field, [])
            ]

        result.append(data)

    return result


def sync_patient_name_on_update(doc, method=None):
    """Sync updated patient_name to linked Customer and existing records."""
    if doc.is_new() or not doc.has_value_changed("patient_name"):
        return

    new_name = (doc.patient_name or "").strip()
    if not new_name:
        return

    # 1. Rename linked Customer and update customer_name
    if doc.customer and frappe.db.exists("Customer", doc.customer):
        old_customer = doc.customer
        if old_customer != new_name:
            target_cust = (
                new_name
                if not frappe.db.exists("Customer", new_name)
                else f"{new_name} - {doc.name}"
            )
            frappe.rename_doc("Customer", old_customer, target_cust, force=True, merge=False)
            frappe.db.set_value("Customer", target_cust, "customer_name", new_name, update_modified=False)
            frappe.db.set_value("Patient", doc.name, "customer", target_cust, update_modified=False)
            doc.customer = target_cust
        else:
            frappe.db.set_value("Customer", old_customer, "customer_name", new_name, update_modified=False)

    # 2. Sync copied patient_name across all existing DocTypes (Encounters, Visits, Invoices, etc.)
    for dt in frappe.get_all("DocType", filters={"issingle": 0, "istable": 0}, pluck="name"):
        if dt == "Patient":
            continue
        meta = frappe.get_meta(dt)
        if meta.has_field("patient") and meta.has_field("patient_name"):
            frappe.db.sql(
                f"UPDATE `tab{dt}` SET patient_name = %s WHERE patient = %s AND IFNULL(patient_name, '') != %s",
                (new_name, doc.name, new_name),
            )

    if doc.customer:
        frappe.db.sql(
            "UPDATE `tabSales Invoice` SET customer_name = %s WHERE customer = %s AND IFNULL(customer_name, '') != %s",
            (new_name, doc.customer, new_name),
        )
