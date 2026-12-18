frappe.listview_settings["Patient Appointment"] = frappe.listview_settings["Patient Appointment"] || {};

(function () {
	const prev_onload = frappe.listview_settings["Patient Appointment"].onload;
	const prev_refresh = frappe.listview_settings["Patient Appointment"].refresh;

	function is_admin_or_super() {
		const roles = frappe.user_roles || [];
		return frappe.session.user === "Administrator" || roles.includes("Super Admin") || roles.includes("System Manager");
	}

	function get_linked_practitioner(cb) {
		if (is_admin_or_super()) return cb(null);
		frappe.call({
			method: "frappe.client.get_value",
			args: {
				doctype: "Healthcare Practitioner",
				filters: { user_id: frappe.session.user },
				fieldname: "name"
			},
			callback: function (r) {
				cb((r && r.message && r.message.name) || "__NONE__");
			}
		});
	}

	function render_stats(listview) {
		if (!listview || listview.doctype !== "Patient Appointment") return;
		const roles = frappe.user_roles || [];
		if (!is_admin_or_super() && !roles.includes("Doctor")) return;

		const today = frappe.datetime.get_today();
		const $parent = $(listview.page.main || listview.page.wrapper);

		get_linked_practitioner(function (prac) {
			const filters = [["appointment_date", "=", today]];
			if (!is_admin_or_super()) {
				filters.push(["practitioner", "=", prac || "__NONE__"]);
			}

			frappe.call({
				method: "frappe.client.get_list",
				args: {
					doctype: "Patient Appointment",
					fields: ["name", "status", "appointment_type"],
					filters: filters,
					limit_page_length: 0
				},
				callback: function (r) {
					$parent.find(".selvi-pa-stats-wrap").remove();
					const rows = (r && r.message) || [];
					let total = rows.length;
					let open_cnt = 0;
					let closed_cnt = 0;
					let consult_cnt = 0;

					for (let i = 0; i < rows.length; i++) {
						const row = rows[i] || {};
						if (row.status === "Open") open_cnt += 1;
						if (row.status === "Closed") closed_cnt += 1;
						if (row.appointment_type === "General Consultation") consult_cnt += 1;
					}

					const scope_txt = is_admin_or_super() ? "All Doctors" : "My Visits";
					const cards = [
						{ label: "Today's Visits", val: total, border: "#2563eb" },
						{ label: "Open", val: open_cnt, border: "#dc2626" },
						{ label: "Closed", val: closed_cnt, border: "#16a34a" },
						{ label: "Consultations", val: consult_cnt, border: "#0d9488" }
					];

					let html_cards = "";
					for (let j = 0; j < cards.length; j++) {
						const c = cards[j];
						html_cards += `
							<div style="background:#fff;border:1px solid #e5e7eb;border-left:3px solid ${c.border};border-radius:8px;padding:10px 14px;">
								<div style="font-size:11px;color:#6b7280;font-weight:600;text-transform:uppercase;">${c.label}</div>
								<div style="font-size:19px;font-weight:700;color:#111827;margin-top:2px;">${c.val}</div>
							</div>
						`;
					}

					const wrap = `
						<div class="selvi-pa-stats-wrap" style="margin:10px 15px 6px;font-variant-numeric:tabular-nums;">
							<div style="font-size:11.5px;color:#6b7280;margin-bottom:6px;">
								Today (${frappe.utils.escape_html(today)}) — <strong>${frappe.utils.escape_html(scope_txt)}</strong>
							</div>
							<div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;">
								${html_cards}
							</div>
						</div>
					`;

					const $target = $parent.find(".page-form").first();
					if ($target.length) {
						$target.after(wrap);
					} else {
						$parent.prepend(wrap);
					}
				}
			});
		});
	}

	frappe.listview_settings["Patient Appointment"].onload = function (listview) {
		if (typeof prev_onload === "function") prev_onload.call(this, listview);
		render_stats(listview);
	};

	frappe.listview_settings["Patient Appointment"].refresh = function (listview) {
		if (typeof prev_refresh === "function") prev_refresh.call(this, listview);
		render_stats(listview);
	};
})();
