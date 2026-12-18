(() => {
    let watching = false;

    function get_latest_ip_for_encounter(encounter_name) {
        return new Promise((resolve) => {
            frappe.call({
                method: "frappe.client.get_list",
                args: {
                    doctype: "Inpatient Record",
                    filters: [["admission_encounter", "=", encounter_name]],
                    fields: ["name"],
                    order_by: "creation desc",
                    limit_page_length: 1
                },
                callback: (r) => resolve(r?.message?.[0]?.name || null),
                error: () => resolve(null)
            });
        });
    }

    async function wait_and_redirect(frm) {
        if (!frm || !frm.doc || !frm.doc.name || watching) return;
        watching = true;

        const encounter_name = frm.doc.name;
        const before_name = await get_latest_ip_for_encounter(encounter_name);

        let attempts = 0;
        const max_attempts = 40; // ~20 seconds to cover filling the dialog

        const poll = async () => {
            attempts += 1;
            const latest_name = await get_latest_ip_for_encounter(encounter_name);
            if (latest_name && latest_name !== before_name) {
                watching = false;
                frappe.set_route("Form", "Inpatient Record", latest_name);
                return;
            }
            if (attempts < max_attempts) {
                setTimeout(poll, 500);
            } else {
                watching = false;
            }
        };

        setTimeout(poll, 500);
    }

    function bind_admission_redirect() {
        if (window._selvi_admission_redirect_bound) return;
        window._selvi_admission_redirect_bound = true;

        $(document).on("click.selviAdmissionNav", "button, .btn", function () {
            if (!cur_frm || cur_frm.doc.doctype !== "Patient Encounter") return;
            const label = ($(this).text() || "").trim();
            if (/schedule\s*admission|order\s*admission/i.test(label)) {
                wait_and_redirect(cur_frm);
            }
        });
    }

    frappe.ui.form.on("Patient Encounter", {
        onload() { bind_admission_redirect(); },
        refresh() { bind_admission_redirect(); }
    });
})();
