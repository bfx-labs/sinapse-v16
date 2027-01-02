frappe.query_reports["Expiry and Stock Adjustment Report"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1,
		},
		{
			fieldname: "view_mode",
			label: __("View Mode"),
			fieldtype: "Select",
			options: "Item / Voucher Detail\nBucket Summary",
			default: "Item / Voucher Detail",
			reqd: 1,
		},
		{
			fieldname: "bucket",
			label: __("Bucket"),
			fieldtype: "Select",
			options: "\nExpired\nDamaged\nPatient Returned\nSupplier Returned\nAdjusted / Other",
		},
		{
			fieldname: "warehouse",
			label: __("Warehouse"),
			fieldtype: "Link",
			options: "Warehouse",
		},
		{
			fieldname: "item_code",
			label: __("Item"),
			fieldtype: "Link",
			options: "Item",
		},
	],

	render_kpi_cards(report) {
		const curPath = decodeURIComponent(window.location.pathname || "");
		if (!curPath.endsWith("/query-report/Expiry and Stock Adjustment Report")) {
			$(".selvi-esar-kpi-wrap").remove();
			return;
		}
		if (!report || !report.page) return;
		const $main = $(report.page.main || report.page.wrapper);
		$main.find(".selvi-esar-kpi-wrap").remove();

		const el = document.getElementById("selvi-esar-kpi-data");
		if (!el) return;
		let s = {};
		try {
			s = JSON.parse(el.textContent || "{}");
		} catch (e) {
			return;
		}

		$main.find(".report-summary").hide();

		const fmtINR = (val) =>
			"\u20b9 " +
			Number(val || 0).toLocaleString("en-IN", {
				minimumFractionDigits: 2,
				maximumFractionDigits: 2,
			});

		const styles = {
			Expired: { bg: "#fef2f2", bd: "#fecaca", left: "#dc2626", text: "#991b1b" },
			Damaged: { bg: "#fff7ed", bd: "#fed7aa", left: "#ea580c", text: "#9a3412" },
			"Patient Returned": { bg: "#eff6ff", bd: "#bfdbfe", left: "#2563eb", text: "#1e40af" },
			"Supplier Returned": { bg: "#faf5ff", bd: "#e9d5ff", left: "#7c3aed", text: "#5b21b6" },
			"Adjusted / Other": { bg: "#f8fafc", bd: "#cbd5e1", left: "#64748b", text: "#334155" },
		};

		const buckets = Array.isArray(s.buckets) ? s.buckets : [];
		const cards = buckets
			.map((b) => {
				const st = styles[b.bucket] || styles["Adjusted / Other"];
				return `
					<div style="background:${st.bg};border:1px solid ${st.bd};border-left:4px solid ${st.left};border-radius:8px;padding:10px 12px;">
						<div style="font-size:10.5px;color:${st.text};font-weight:700;text-transform:uppercase;letter-spacing:0.03em;">${frappe.utils.escape_html(b.bucket)}</div>
						<div style="font-size:18px;font-weight:700;color:${st.text};margin:4px 0 2px;">${fmtINR(b.cost_value)}</div>
						<div style="font-size:11px;color:${st.text};opacity:0.9;">${Number(b.total_qty || 0).toLocaleString("en-IN")} units &bull; ${Number(b.voucher_count || 0)} doc(s)</div>
					</div>
				`;
			})
			.join("");

		const html = `
			<div class="selvi-esar-kpi-wrap" data-selvi-report="Expiry and Stock Adjustment Report" style="margin: 12px 15px 10px; font-variant-numeric: tabular-nums;">
				<div style="display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;">
					${cards}
				</div>
				<div style="font-size:11px;color:#6b7280;margin-top:6px;">
					5 separated buckets (${frappe.utils.escape_html(s.from_date || "")} to ${frappe.utils.escape_html(s.to_date || "")}, ${frappe.utils.escape_html(s.warehouse || "All Warehouses")}). Internal warehouse transfers excluded. Patient Returns deduplicated against linked Stock Entries.
				</div>
			</div>
		`;

		const $filterSection = $main.find(".page-form").first();
		if ($filterSection.length) {
			$filterSection.after(html);
		} else {
			$main.prepend(html);
		}
	},

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "bucket" && data.bucket) {
			const colors = {
				Expired: "#dc2626",
				Damaged: "#ea580c",
				"Patient Returned": "#2563eb",
				"Supplier Returned": "#7c3aed",
				"Adjusted / Other": "#475569",
			};
			const c = colors[data.bucket] || "#475569";
			return `<span style="color:${c};font-weight:700;">${frappe.utils.escape_html(data.bucket)}</span>`;
		}
		if (column.fieldname === "direction" && data.direction) {
			const c = data.direction.startsWith("In") ? "#059669" : "#dc2626";
			return `<span style="color:${c};font-weight:600;">${frappe.utils.escape_html(data.direction)}</span>`;
		}
		return value;
	},

	after_datatable_render() {
		if (frappe.query_report && frappe.query_report.report_name === "Expiry and Stock Adjustment Report") {
			this.render_kpi_cards(frappe.query_report);
		}
	},

	onload(report) {
		const addPreset = (label, fn) => {
			report.page.add_inner_button(__(label), async () => {
				const [fd, td] = fn();
				await report.set_filter_value("from_date", fd);
				await report.set_filter_value("to_date", td);
				report.refresh();
			}, __("Quick Range"));
		};

		addPreset("Today", () => {
			const t = frappe.datetime.get_today();
			return [t, t];
		});
		addPreset("This Month", () => [frappe.datetime.month_start(), frappe.datetime.get_today()]);
		addPreset("Last Month", () => {
			const prev = frappe.datetime.add_months(frappe.datetime.month_start(), -1);
			return [prev, frappe.datetime.month_end(prev)];
		});

		if (!window._selvi_url_banner_observer) {
			window._selvi_url_banner_observer = new MutationObserver(() => {
				const path = decodeURIComponent(window.location.pathname || "");
				document.querySelectorAll("[data-selvi-report]").forEach((el) => {
					const owner = el.getAttribute("data-selvi-report");
					if (!path.endsWith("/query-report/" + owner)) {
						el.remove();
					}
				});
			});
			window._selvi_url_banner_observer.observe(document.body, { childList: true, subtree: true });
		}
	},
};
