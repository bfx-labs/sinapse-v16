frappe.query_reports["Pharmacy Purchase Report"] = {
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
			fieldname: "group_by",
			label: __("Group By"),
			fieldtype: "Select",
			options: "Product-wise\nSupplier-wise\nMonthly\nVoucher-wise",
			default: "Product-wise",
			reqd: 1,
		},
		{
			fieldname: "supplier",
			label: __("Supplier"),
			fieldtype: "Link",
			options: "Supplier",
		},
		{
			fieldname: "warehouse",
			label: __("Warehouse"),
			fieldtype: "Link",
			options: "Warehouse",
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
			fieldname: "voucher_no",
			label: __("Voucher No"),
			fieldtype: "Data",
		},
		{
			fieldname: "include_returns",
			label: __("Include Supplier Returns"),
			fieldtype: "Check",
			default: 1,
		},
	],

	render_kpi_cards(report) {
		const curPath = decodeURIComponent(window.location.pathname || "");
		if (!curPath.endsWith("/query-report/Pharmacy Purchase Report")) {
			$(".selvi-ppr-kpi-wrap").remove();
			return;
		}
		if (!report || !report.page) return;
		const $main = $(report.page.main || report.page.wrapper);
		$main.find(".selvi-ppr-kpi-wrap").remove();

		const el = document.getElementById("selvi-ppr-kpi-data");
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

		const html = `
			<div class="selvi-ppr-kpi-wrap" data-selvi-report="Pharmacy Purchase Report" style="margin: 12px 15px 10px; font-variant-numeric: tabular-nums;">
				<div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;">
					<div style="background:#f0fdfa;border:1px solid #99f6e4;border-left:4px solid #0f766e;border-radius:8px;padding:12px 14px;">
						<div style="font-size:11px;color:#0f766e;font-weight:600;text-transform:uppercase;letter-spacing:0.03em;">Net Purchase (Ex-GST)</div>
						<div style="font-size:20px;font-weight:700;color:#115e59;margin:4px 0 2px;">${fmtINR(s.net_purchase)}</div>
						<div style="font-size:11.5px;color:#0f766e;">${Number(s.bills_count || 0)} bills / ${Number(s.return_bills || 0)} returns (${frappe.utils.escape_html(s.warehouse || "All Warehouses")})</div>
					</div>
					<div style="background:#fffbeb;border:1px solid #fde68a;border-left:4px solid #d97706;border-radius:8px;padding:12px 14px;">
						<div style="font-size:11px;color:#b45309;font-weight:600;text-transform:uppercase;letter-spacing:0.03em;">Purchase Discounts</div>
						<div style="font-size:20px;font-weight:700;color:#b45309;margin:4px 0 2px;">${fmtINR(s.discount_amount)}</div>
						<div style="font-size:11.5px;color:#92400e;">Avg ${flt(s.discount_pct, 2)}% of Gross (${fmtINR(s.gross_amount)})</div>
					</div>
					<div style="background:#eff6ff;border:1px solid #bfdbfe;border-left:4px solid #2563eb;border-radius:8px;padding:12px 14px;">
						<div style="font-size:11px;color:#1d4ed8;font-weight:600;text-transform:uppercase;letter-spacing:0.03em;">Paid + Free Qty (Stock)</div>
						<div style="font-size:20px;font-weight:700;color:#1e40af;margin:4px 0 2px;">${Number(s.total_qty || 0).toLocaleString("en-IN")} units</div>
						<div style="font-size:11.5px;color:#1d4ed8;">Paid: ${Number(s.paid_qty || 0).toLocaleString("en-IN")} | Free: ${Number(s.free_qty || 0).toLocaleString("en-IN")}</div>
					</div>
					<div style="background:#f8fafc;border:1px solid #cbd5e1;border-left:4px solid #64748b;border-radius:8px;padding:12px 14px;">
						<div style="font-size:11px;color:#475569;font-weight:600;text-transform:uppercase;letter-spacing:0.03em;">Input GST / Incl. Total (Ref)</div>
						<div style="font-size:20px;font-weight:700;color:#1e293b;margin:4px 0 2px;">${fmtINR(s.input_gst_ref)}</div>
						<div style="font-size:11.5px;color:#475569;">Incl. GST Ref: <strong>${fmtINR(s.incl_gst_ref)}</strong></div>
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
		if (column.fieldname === "effective_cost" && data.effective_cost !== undefined) {
			const num = Number(data.effective_cost || 0);
			return `<span style="font-weight:600;color:#0f766e;">\u20b9 ${num.toFixed(3)}</span>`;
		}
		if (column.fieldname === "free_qty" && flt(data.free_qty) > 0) {
			return `<span style="color:#2563eb;font-weight:600;">${value}</span>`;
		}
		if (column.fieldname === "discount_amount" && flt(data.discount_amount) > 0) {
			return `<span style="color:#b45309;font-weight:600;">${value}</span>`;
		}
		if (column.fieldname === "return_qty" && flt(data.return_qty) > 0) {
			return `<span style="color:#dc2626;font-weight:600;">${value}</span>`;
		}
		if (column.fieldname === "is_return_label" && data.is_return_label === "Return") {
			return `<span style="color:#dc2626;font-weight:700;">Return</span>`;
		}
		return value;
	},

	after_datatable_render() {
		if (frappe.query_report && frappe.query_report.report_name === "Pharmacy Purchase Report") {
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
