const STANDARD_IP_ITEMS = [
    { item: "Theatre Charges (Incl. CSSD)", field: "theatre_charges", uom: "Nos" },
    { item: "SICU Charges (Incl.O2)", field: "sicu_charges", uom: "Nos" },
    { item: "Surgeon Charge", field: "surgeon_charge", uom: "Nos" },
    { item: "Anaesthesia Charge", field: "anaesthesia_charge", uom: "Nos" },
    { item: "Assisting Charges", field: "assisting_charges", uom: "Nos" },
    { item: "Implant (Incl. Rent and Transportation)", field: "implant_charges", uom: "Nos" },
    { item: "C-Arm", field: "c_arm_charges", uom: "Nos" },
    { item: "Room (Incl: Nursing, housekeeping)", field: "room_charges", uom: "Day" },
    { item: "Consultant Doctor", field: "consultant_doctor_charges", uom: "Nos" }
];

frappe.ui.form.on("IP Bill Summary", {
    onload(frm) {
        if (frm.is_new() && !(frm.doc.items || []).length) {
            if (frm.doc.inpatient_record) {
                load_from_inpatient_record(frm);
            } else {
                ensure_standard_9_items(frm, null);
            }
        }
    },
    inpatient_record(frm) {
        if (frm.doc.inpatient_record) {
            load_from_inpatient_record(frm);
        }
    },
    discount(frm) {
        recalculate_totals(frm);
    },
    amount_paid(frm) {
        recalculate_totals(frm);
    }
});

async function load_from_inpatient_record(frm) {
    const inp_name = frm.doc.inpatient_record;
    if (!inp_name) return;

    const r = await frappe.call({
        method: "frappe.client.get",
        args: { doctype: "Inpatient Record", name: inp_name }
    });
    const inp = r.message;
    if (!inp) return;

    if (inp.patient && !frm.doc.patient) frm.set_value("patient", inp.patient);
    if (inp.patient_name) frm.set_value("patient_name", inp.patient_name);
    if (inp.patient_age && frm.fields_dict.patient_age) frm.set_value("patient_age", inp.patient_age);

    let sex = inp.patient_sex || inp.gender || inp.sex || "";
    if (!sex && inp.patient) {
        const p = await frappe.db.get_value("Patient", inp.patient, ["sex"]);
        sex = p?.message?.sex || "";
    }
    if (sex && frm.fields_dict.gender) {
        frm.set_value("gender", sex);
    }

    const prac = inp.primary_practitioner || inp.admission_practitioner || "";
    if (prac && frm.fields_dict.custom_practitioner_name) {
        frm.set_value("custom_practitioner_name", prac);
    }

    const occs = (inp.inpatient_occupancies || []).filter(o => o.service_unit);
    if (occs.length && frm.fields_dict.room_no) {
        frm.set_value("room_no", occs[occs.length - 1].service_unit);
    }

    ensure_standard_9_items(frm, inp);
}

function ensure_standard_9_items(frm, inp) {
    const room_row = inp ? (inp.items || []).find(r =>
        (r.item_name || r.item_code || "").toLowerCase().includes("room") || r.uom === "Day"
    ) : null;

    frm.clear_table("items");

    for (const def of STANDARD_IP_ITEMS) {
        const c = frm.add_child("items");
        let qty = 1;
        let rate = flt(frm.doc[def.field] || 0);
        let amt = rate;

        if (def.field === "room_charges" && room_row) {
            qty = flt(room_row.quantity || room_row.qty || 1);
            rate = flt(room_row.rate || 0);
            amt = flt(room_row.amount || (qty * rate));
        }

        c.item = def.item;
        c.item_code = def.item;
        c.item_name = def.item;
        c.uom = def.uom;
        c.quantity = qty;
        c.qty = qty;
        c.rate = rate;
        c.amount = amt;
    }

    frm.refresh_field("items");
    recalculate_totals(frm);
}

function recalculate_totals(frm) {
    let total = 0;
    for (const row of (frm.doc.items || [])) {
        const row_amt = flt(row.amount || (flt(row.quantity || row.qty || 0) * flt(row.rate || 0)));
        total += row_amt;

        const match = STANDARD_IP_ITEMS.find(d => d.item === row.item || d.item === row.item_name || d.item === row.item_code);
        if (match && frm.fields_dict[match.field]) {
            frm.set_value(match.field, row_amt);
        }
    }

    if (frm.fields_dict.total_charges) frm.set_value("total_charges", total);
    const grand = Math.max(0, total - flt(frm.doc.discount));
    if (frm.fields_dict.grand_total) frm.set_value("grand_total", grand);
    const balance = Math.max(0, grand - flt(frm.doc.custom_advance_paid) - flt(frm.doc.amount_paid));
    if (frm.fields_dict.balance_due) frm.set_value("balance_due", balance);
}
