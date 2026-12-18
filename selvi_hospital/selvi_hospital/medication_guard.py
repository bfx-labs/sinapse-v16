import re
import frappe


def _resolve_item_code(code):
    if not code:
        return None
    code = code.strip()
    if frappe.db.exists("Item", code):
        return code

    if frappe.db.exists("DocType", "Medication Linked Item") and frappe.db.exists("Medication", code):
        linked = frappe.db.get_value(
            "Medication Linked Item",
            {"parent": code},
            ["item", "item_code"],
            as_dict=True,
        )
        if linked:
            target = linked.get("item") or linked.get("item_code")
            if target and frappe.db.exists("Item", target):
                return target

    exact_ci = frappe.db.get_value("Item", {"name": ["like", code]}, "name")
    if exact_ci and exact_ci.strip().upper() == code.upper():
        return exact_ci

    by_name = frappe.db.get_value("Item", {"item_name": code}, "name")
    if by_name:
        return by_name

    # Strip trailing -1, -2, INJ, INJECTION, TAB, CAP, SYP
    cleaned = re.sub(r"\s*-\s*\d+$", "", code).strip()
    if cleaned != code and frappe.db.exists("Item", cleaned):
        return cleaned

    for suffix in (" INJECTION", " INJ", " TAB", " CAP", " SYP", " ING"):
        if cleaned.upper().endswith(suffix):
            stripped = cleaned[: -len(suffix)].strip()
            if frappe.db.exists("Item", stripped):
                return stripped

    return None


def sync_medication_linked_items(doc, method=None):
    for row in doc.get("linked_items") or []:
        target = _resolve_item_code(row.get("item") or row.get("item_code"))
        if target and frappe.db.exists("Item", target):
            row.item = target
            row.item_code = target
            if hasattr(row, "custom_item_name"):
                row.custom_item_name = target


def normalize_encounter_drug_codes(doc, method=None):
    for row in doc.get("drug_prescription") or []:
        raw_code = (row.get("drug_code") or "").strip()
        if not raw_code:
            continue
        resolved = _resolve_item_code(raw_code)
        if resolved:
            row.drug_code = resolved
            if not row.get("drug_name"):
                row.drug_name = resolved
        else:
            # Preserve the prescribed medicine name in drug_name/comment and clear invalid Item link so save never fails
            if not row.get("drug_name"):
                row.drug_name = raw_code
            note = f"[Prescribed: {raw_code}]"
            if note not in (row.get("comment") or ""):
                row.comment = f"{row.get('comment') or ''} {note}".strip()
            row.drug_code = None
