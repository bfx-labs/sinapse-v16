frappe.query_reports["Pharmacy Sales Report"] = {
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
			fieldname: "warehouse",
			label: __("Warehouse"),
			fieldtype: "Link",
			options: "Warehouse",
			default: "Pharmacy - SH",
		},
		{
			fieldname: "group_by",
			label: __("Group By"),
			fieldtype: "Select",
			options: "Product-wise\nDate-wise\nMonthly\nBatch-wise",
			default: "Product-wise",
			reqd: 1,
		},
		{
			fieldname: "item_group",
			label: __("Item Group"),
			fieldtype: "Link",
			options: "Item Group",
		},
		{
			fieldname: "item_code",
			label: __("Item"),
			fieldtype: "Link",
			options: "Item",
		},
		{
			fieldname: "include_medicine_returns",
			label: __("Show Medicine Returns Note"),
			fieldtype: "Check",
			default: 0,
		},
	],

	render_kpi_cards(report) {
		const curPath = decodeURIComponent(window.location.pathname || "");
		if (!curPath.endsWith("/query-report/Pharmacy Sales Report")) {
			$(".selvi-psr-kpi-wrap").remove();
			return;
		}
		if (!report || !report.page) return;
		const $main = $(report.page.main || report.page.wrapper);
		$main.find(".selvi-psr-kpi-wrap").remove();

		const el = document.getElementById("selvi-psr-kpi-data");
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

		const mrSub =
			s.include_mr && s.mr_count > 0
				? `After MR refunds (${fmtINR(s.mr_refund)}): <strong>${fmtINR(s.net_after_mr)}</strong>`
				: `${frappe.utils.escape_html(s.warehouse || "All Warehouses")} (GST incl. MRP)`;

		const html = `
			<div class="selvi-psr-kpi-wrap" data-selvi-report="Pharmacy Sales Report" style="margin: 12px 15px 10px; font-variant-numeric: tabular-nums;">
				<div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;">
					<div style="background:#fff;border:1px solid #e5e7eb;border-left:4px solid #2563eb;border-radius:8px;padding:12px 14px;">
						<div style="font-size:11px;color:#6b7280;font-weight:600;text-transform:uppercase;letter-spacing:0.03em;">Gross MRP Sales</div>
						<div style="font-size:20px;font-weight:700;color:#111827;margin:4px 0 2px;">${fmtINR(s.total_mrp)}</div>
						<div style="font-size:11.5px;color:#6b7280;">${frappe.utils.escape_html(s.warehouse || "All Warehouses")}</div>
					</div>
					<div style="background:#fffbeb;border:1px solid #fde68a;border-left:4px solid #d97706;border-radius:8px;padding:12px 14px;">
						<div style="font-size:11px;color:#b45309;font-weight:600;text-transform:uppercase;letter-spacing:0.03em;">Total Discount</div>
						<div style="font-size:20px;font-weight:700;color:#b45309;margin:4px 0 2px;">${fmtINR(s.total_discount)}</div>
						<div style="font-size:11.5px;color:#92400e;">Avg ${flt(s.avg_disc_pct, 2)}% of MRP</div>
					</div>
					<div style="background:#ecfdf5;border:1px solid #a7f3d0;border-left:4px solid #059669;border-radius:8px;padding:12px 14px;">
						<div style="font-size:11px;color:#047857;font-weight:600;text-transform:uppercase;letter-spacing:0.03em;">Net Pharmacy Sales</div>
						<div style="font-size:20px;font-weight:700;color:#065f46;margin:4px 0 2px;">${fmtINR(s.total_net_sales)}</div>
						<div style="font-size:11.5px;color:#047857;">${mrSub}</div>
					</div>
					<div style="background:#fff;border:1px solid #e5e7eb;border-left:4px solid #7c3aed;border-radius:8px;padding:12px 14px;">
						<div style="font-size:11px;color:#6b7280;font-weight:600;text-transform:uppercase;letter-spacing:0.03em;">Net Qty & Bills</div>
						<div style="font-size:20px;font-weight:700;color:#111827;margin:4px 0 2px;">${Number(s.net_qty || 0).toLocaleString("en-IN")} units</div>
						<div style="font-size:11.5px;color:#6b7280;">${Number(s.sales_bills || 0).toLocaleString("en-IN")} sales / ${Number(s.return_bills || 0).toLocaleString("en-IN")} returns</div>
					</div>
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
		if (column.fieldname === "discount_amount" && flt(data.discount_amount) > 0) {
			return `<span style="color:#b45309;font-weight:600;">${value}</span>`;
		}
		if (column.fieldname === "return_qty" && flt(data.return_qty) > 0) {
			return `<span style="color:#dc2626;font-weight:600;">${value}</span>`;
		}
		return value;
	},

	after_datatable_render() {
		if (frappe.query_report && frappe.query_report.report_name === "Pharmacy Sales Report") {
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
