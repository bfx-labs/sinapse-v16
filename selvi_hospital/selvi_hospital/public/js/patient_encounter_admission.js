(() => {
    const TARGET_METHOD =
        "healthcare.healthcare.doctype.inpatient_record.inpatient_record.schedule_inpatient";

    if (window._selvi_schedule_inpatient_hooked) return;
    window._selvi_schedule_inpatient_hooked = true;

    const original_frappe_call = frappe.call.bind(frappe);

    function redirect_to_ip_record(encounter_name) {
        if (!encounter_name) return;
        frappe.db
            .get_value(
                "Inpatient Record",
                { admission_encounter: encounter_name },
                "name"
            )
            .then((r) => {
                const ip_name = r?.message?.name;
                if (ip_name) {
                    frappe.set_route("Form", "Inpatient Record", ip_name);
                }
            });
    }

    frappe.call = function (opts) {
        if (opts && opts.method === TARGET_METHOD) {
            const encounter_name =
                opts.args?.admission_order?.admission_encounter ||
                (cur_frm?.doc?.doctype === "Patient Encounter" ? cur_frm.doc.name : null);

            const original_callback = opts.callback;
            opts.callback = function (data) {
                if (typeof original_callback === "function") {
                    original_callback.apply(this, arguments);
                }
                if (data && !data.exc) {
                    const returned_ip =
                        typeof data.message === "string"
                            ? data.message
                            : data.message?.name;
                    if (returned_ip) {
                        frappe.set_route("Form", "Inpatient Record", returned_ip);
                    } else {
                        redirect_to_ip_record(encounter_name);
                    }
                }
            };
        }
        return original_frappe_call.apply(this, arguments);
    };
})();
