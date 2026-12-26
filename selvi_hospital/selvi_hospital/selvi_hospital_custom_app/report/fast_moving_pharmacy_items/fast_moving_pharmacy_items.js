function render_fmpi_bottom_dashboard(report) {
    setTimeout(() => {
        const dataEl = document.getElementById("fmpi-bottom-dashboard-data");
        if (!dataEl) return;

        let payload;
        try {
            payload = JSON.parse(dataEl.textContent || "{}");
        } catch (e) {
            return;
        }

        const pageWrapper = report && report.page ? report.page.main : $(document);
        const targetHost = pageWrapper.find(".report-wrapper").length
            ? pageWrapper.find(".report-wrapper")
            : pageWrapper.find(".layout-main-section");

        if (!targetHost.length) return;

        targetHost.find("#fmpi-bottom-charts-grid").remove();

        const gridHtml = `
            <div id="fmpi-bottom-charts-grid" style="margin-top:20px;padding:14px;background:#f8fafc;border-top:1px solid #e2e8f0;">
                <h4 style="margin:0 0 12px 0;font-size:15px;font-weight:700;color:#0f172a;">Pharmacy Fast-Moving Analytics</h4>
                <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(440px,1fr));gap:16px;">
                    <div style="background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:14px;">
                        <div style="font-size:13px;font-weight:700;color:#1e293b;margin-bottom:6px;">Top 10 Fast Moving Medicines (Sold Qty vs Stock Left)</div>
                        <div id="fmpi-c1"></div>
                    </div>
                    <div style="background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:14px;">
                        <div style="font-size:13px;font-weight:700;color:#1e293b;margin-bottom:6px;">Fast Moving by Medicine Category (Item Group)</div>
                        <div id="fmpi-c2"></div>
                    </div>
                    <div style="background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:14px;">
                        <div style="font-size:13px;font-weight:700;color:#1e293b;margin-bottom:6px;">Top 10 Medicines by Sales Revenue</div>
                        <div id="fmpi-c3"></div>
                    </div>
                    <div style="background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:14px;">
                        <div style="font-size:13px;font-weight:700;color:#1e293b;margin-bottom:6px;">Top 10 Most Prescribed Medicines (By Bills)</div>
                        <div id="fmpi-c4"></div>
                    </div>
                </div>
            </div>
        `;

        targetHost.append(gridHtml);

        if (payload.qty_vs_stock && payload.qty_vs_stock.labels.length) {
            new frappe.Chart("#fmpi-c1", {
                data: {
                    labels: payload.qty_vs_stock.labels,
                    datasets: [
                        { name: "Sold Qty", values: payload.qty_vs_stock.sold },
                        { name: "Stock Left", values: payload.qty_vs_stock.stock }
                    ]
                },
                type: "bar",
                height: 250,
                colors: ["#2490EF", "#29CD42"],
                axisOptions: { xAxisMode: "tick", xIsSeries: 0 }
            });
        }

        if (payload.by_group && payload.by_group.labels.length) {
            new frappe.Chart("#fmpi-c2", {
                data: {
                    labels: payload.by_group.labels,
                    datasets: [
                        { name: "Sold Qty", values: payload.by_group.sold },
                        { name: "Stock Left", values: payload.by_group.stock }
                    ]
                },
                type: "bar",
                height: 250,
                colors: ["#2490EF", "#29CD42"],
                axisOptions: { xAxisMode: "tick", xIsSeries: 0 }
            });
        }

        if (payload.by_revenue && payload.by_revenue.labels.length) {
            new frappe.Chart("#fmpi-c3", {
                data: {
                    labels: payload.by_revenue.labels,
                    datasets: [
                        { name: "Sales Amount", values: payload.by_revenue.values }
                    ]
                },
                type: "bar",
                height: 250,
                colors: ["#29CD42"],
                axisOptions: { xAxisMode: "tick", xIsSeries: 0 }
            });
        }

        if (payload.by_bills && payload.by_bills.labels.length) {
            new frappe.Chart("#fmpi-c4", {
                data: {
                    labels: payload.by_bills.labels,
                    datasets: [
                        { name: "Patient Bills", values: payload.by_bills.values }
                    ]
                },
                type: "bar",
                height: 250,
                colors: ["#743EE2"],
                axisOptions: { xAxisMode: "tick", xIsSeries: 0 }
            });
        }
    }, 150);
}

frappe.query_reports["Fast Moving Pharmacy Items"] = {
    filters: [
        { fieldname: "warehouse", label: __("Warehouse"), fieldtype: "Link", options: "Warehouse", default: "Pharmacy - SH" },
        { fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_days(frappe.datetime.get_today(), -30), reqd: 1 },
        { fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 }
    ],
    after_datatable_render() {
        render_fmpi_bottom_dashboard(frappe.query_report);
    },
    onload(report) {
        render_fmpi_bottom_dashboard(report);
    }
};

// --- SELVI PER ITEM GROUP CHARTS ---
(function () {
	let active_report = null;

	function short_label(text, max_len) {
		const s = String(text || "").trim();
		if (s.length <= max_len) return s;
		return s.slice(0, max_len - 1) + "…";
	}

	function inject_styles() {
		if (document.getElementById("selvi-ig-chart-styles")) return;
		const style = document.createElement("style");
		style.id = "selvi-ig-chart-styles";
		style.textContent = `
			.selvi-ig-analytics {
				margin-top: 24px;
				padding-top: 4px;
			}
			.selvi-ig-header {
				display: flex;
				align-items: center;
				justify-content: space-between;
				margin-bottom: 14px;
			}
			.selvi-ig-header h4 {
				margin: 0;
				font-size: 15px;
				font-weight: 600;
				color: #1f2937;
				letter-spacing: -0.01em;
			}
			.selvi-ig-subtitle {
				font-size: 12px;
				color: #6b7280;
			}
			.selvi-ig-analytics-grid {
				display: grid;
				grid-template-columns: repeat(2, minmax(0, 1fr));
				gap: 16px;
			}
			@media (max-width: 992px) {
				.selvi-ig-analytics-grid {
					grid-template-columns: 1fr;
				}
			}
			.selvi-ig-card {
				background: #ffffff;
				border: 1px solid #e5e7eb;
				border-radius: 12px;
				padding: 16px 18px 12px 18px;
				box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
				transition: border-color 0.15s ease, box-shadow 0.15s ease;
			}
			.selvi-ig-card:hover {
				border-color: #d1d5db;
				box-shadow: 0 4px 12px rgba(16, 24, 40, 0.06);
			}
			.selvi-ig-card-top {
				display: flex;
				align-items: center;
				justify-content: space-between;
				gap: 8px;
				margin-bottom: 8px;
			}
			.selvi-ig-card-title {
				font-size: 13.5px;
				font-weight: 600;
				color: #111827;
				white-space: nowrap;
				overflow: hidden;
				text-overflow: ellipsis;
			}
			.selvi-ig-card-badge {
				font-size: 11px;
				font-weight: 600;
				padding: 2px 8px;
				border-radius: 999px;
				white-space: nowrap;
			}
			.selvi-ig-card .graph-svg-tip {
				z-index: 50;
			}
			.selvi-ig-card .x.axis text {
				font-size: 10.5px;
				fill: #4b5563;
			}
			.selvi-ig-card .y.axis text {
				font-size: 10.5px;
				fill: #6b7280;
			}
		`;
		document.head.appendChild(style);
	}

	function draw_group_charts(rep, grouped) {
		const $wrapper = $((rep.page && (rep.page.main || rep.page.wrapper)) || ".layout-main-section");
		if (!$wrapper.length) return;

		inject_styles();
		$(".selvi-ig-analytics").remove();

		const groups = Object.keys(grouped || {});
		if (!groups.length) return;

		const fvals = (rep.get_filter_values && rep.get_filter_values()) || {};
		const range_label = (fvals.from_date && fvals.to_date)
			? `${fvals.from_date} to ${fvals.to_date}`
			: "Selected Period";

		const $section = $(`
			<div class="selvi-ig-analytics">
				<div class="selvi-ig-header">
					<h4>Stock Item Groups &mdash; Top 5 Moving Batches</h4>
					<span class="selvi-ig-subtitle">${frappe.utils.escape_html(range_label)}</span>
				</div>
				<div class="selvi-ig-analytics-grid"></div>
			</div>
		`);

		const $grid = $section.find(".selvi-ig-analytics-grid");
		const $dt = $wrapper.find(".dt-instance, .datatable").first();
		if ($dt.length) $dt.after($section);
		else $wrapper.append($section);

		const palette = [
			{ bar: "#2563eb", bg: "#eff6ff", text: "#1d4ed8" },
			{ bar: "#059669", bg: "#ecfdf5", text: "#047857" },
			{ bar: "#7c3aed", bg: "#f5f3ff", text: "#6d28d9" },
			{ bar: "#d97706", bg: "#fffbeb", text: "#b45309" },
			{ bar: "#0891b2", bg: "#ecfeff", text: "#0e7490" },
			{ bar: "#e11d48", bg: "#fff1f2", text: "#be123c" }
		];

		for (let g = 0; g < groups.length; g++) {
			const grp_name = groups[g];
			const top5 = (grouped[grp_name] || []).slice(0, 5);
			const total_qty = top5.reduce(function (sum, x) { return sum + (Number(x.value) || 0); }, 0);
			const theme = palette[g % palette.length];
			const target_id = "selvi-ig-chart-" + g;

			const $card = $(`
				<div class="selvi-ig-card">
					<div class="selvi-ig-card-top">
						<div class="selvi-ig-card-title" title="${frappe.utils.escape_html(grp_name)}">${frappe.utils.escape_html(grp_name)}</div>
						<div class="selvi-ig-card-badge" style="background:${theme.bg};color:${theme.text};">
							Top ${top5.length} &middot; ${total_qty.toLocaleString("en-IN", { maximumFractionDigits: 0 })} qty
						</div>
					</div>
					<div id="${target_id}"></div>
				</div>
			`);
			$grid.append($card);

			new frappe.Chart("#" + target_id, {
				type: "bar",
				height: 225,
				colors: [theme.bar],
				barOptions: {
					spaceRatio: 0.42
				},
				axisOptions: {
					xAxisMode: "tick",
					yAxisMode: "span",
					xIsSeries: 0
				},
				tooltipOptions: {
					formatTooltipX: function (d, i) {
						return (top5[i] && top5[i].label) ? top5[i].label : d;
					},
					formatTooltipY: function (d) {
						return Number(d || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 }) + " qty";
					}
				},
				data: {
					labels: top5.map(function (x) { return short_label(x.label, 14); }),
					datasets: [{
						name: "Sold Qty",
						values: top5.map(function (x) { return x.value; })
					}]
				}
			});
		}
	}

	function load_and_render(report) {
		const rep = report || active_report || frappe.query_report;
		if (!rep) return;
		active_report = rep;

		const fvals = (rep.get_filter_values && rep.get_filter_values()) || {};
		frappe.call({
			method: "selvi_hospital.selvi_hospital_custom_app.report.fast_moving_pharmacy_items.fast_moving_pharmacy_items.get_top5_by_item_group",
			args: {
				from_date: fvals.from_date || fvals.start_date || "2026-11-16",
				to_date: fvals.to_date || fvals.end_date || "2026-12-16"
			},
			callback: function (r) {
				draw_group_charts(rep, (r && r.message) || {});
			}
		});
	}

	window.selviRenderGroupCharts = load_and_render;

	const entry = frappe.query_reports["Fast Moving Pharmacy Items"] || {};
	const orig_onload = entry.onload;
	const orig_refresh = entry.refresh;

	entry.onload = function (report) {
		if (typeof orig_onload === "function") orig_onload.call(this, report);
		setTimeout(function () { load_and_render(report); }, 300);
	};
	entry.refresh = function (report) {
		if (typeof orig_refresh === "function") orig_refresh.call(this, report);
		setTimeout(function () { load_and_render(report); }, 300);
	};
	frappe.query_reports["Fast Moving Pharmacy Items"] = entry;
})();
