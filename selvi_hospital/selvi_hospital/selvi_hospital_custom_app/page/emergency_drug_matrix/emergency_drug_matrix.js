frappe.pages["emergency-drug-matrix"].on_page_load = function (wrapper) {
    if (frappe.ui.sidebar && frappe.ui.sidebar.set_workspace_sidebar) {
        frappe.ui.sidebar.set_workspace_sidebar("Outpatient");
    }

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Emergency Drug Register"),
        single_column: true,
    });

    const now = new Date();
    const curr_month = String(now.getMonth() + 1).padStart(2, "0");
    const curr_year = now.getFullYear();
    const state = { items: [], ticks: {} };
    const queue = [];
    let in_flight = false;

    function set_status(status) {
        if (status === "saving") page.set_indicator(__("Not Saved"), "orange");
        else if (status === "error") page.set_indicator(__("Not Saved"), "red");
        else page.set_indicator(__("Saved"), "green");
    }

    function process_queue() {
        if (in_flight || queue.length === 0) {
            if (!in_flight && queue.length === 0) set_status("saved");
            return;
        }
        in_flight = true;
        set_status("saving");
        const job = queue.shift();

        frappe.call({
            method: "emergency_drug_matrix_tick",
            args: { keys: JSON.stringify(job.keys), val: job.val },
            callback(r) {
                const entry = r.message && r.message.entry;
                job.$els.each(function () {
                    const k = $(this).data("key");
                    if (job.val && entry) {
                        state.ticks[k] = entry;
                        $(this).closest("td").attr("title", `Checked by ${entry.by} at ${entry.at}`);
                    } else {
                        delete state.ticks[k];
                        $(this).closest("td").attr("title", "");
                    }
                });
                in_flight = false;
                process_queue();
            },
            error() {
                job.$els.prop("checked", !job.val);
                in_flight = false;
                set_status("error");
                queue.length = 0;
            },
        });
    }

    function enqueue(keys, val, $els) {
        if (!keys.length) return;
        queue.push({ keys, val, $els });
        process_queue();
    }

    function sync_day_header(d) {
        const $all = $(page.main).find(`.edr-tick[data-day="${d}"]`);
        const all_checked = $all.length > 0 && $all.filter(":checked").length === $all.length;
        $(page.main).find(`.edr-day-all[data-day="${d}"]`).prop("checked", all_checked);
    }
    const month_field = page.add_field({
        label: __("Month"), fieldtype: "Select", fieldname: "month",
        options: "01\n02\n03\n04\n05\n06\n07\n08\n09\n10\n11\n12",
        default: curr_month, change() { render(); },
    });

    const year_field = page.add_field({
        label: __("Year"), fieldtype: "Int", fieldname: "year",
        default: curr_year, change() { render(); },
    });

    page.set_primary_action(__("Tick Today"), () => {
        const y = parseInt(year_field.get_value() || curr_year, 10);
        const m = parseInt(month_field.get_value() || curr_month, 10);
        if (now.getFullYear() !== y || (now.getMonth() + 1) !== m) {
            frappe.msgprint(__("Switch Month & Year to the current month to tick today."));
            return;
        }
        const d = now.getDate();
        const $unchecked = $(page.main).find(`.edr-tick[data-day="${d}"]:not(:checked):not(:disabled)`);
        if (!$unchecked.length) return;
        const keys = [];
        $unchecked.each(function () {
            this.checked = true;
            keys.push($(this).data("key"));
        });
        sync_day_header(d);
        enqueue(keys, 1, $unchecked);
    });

    const $body = $(`<div style="padding:12px;"></div>`).appendTo(page.main);

    function render() {
        const year = parseInt(year_field.get_value() || curr_year, 10);
        const month = parseInt(month_field.get_value() || curr_month, 10);
        const ym = `${year}-${String(month).padStart(2, "0")}`;
        const days = new Date(year, month, 0).getDate();
        const is_curr = now.getFullYear() === year && (now.getMonth() + 1) === month;
        const today_d = now.getDate();
        const user_roles = frappe.user_roles || [];
        const is_admin = (frappe.session.user === "Administrator")
            || user_roles.includes("Super Admin")
            || (frappe.session.user || "").toLowerCase().includes("superadmin");

        const sticky_css = `<style>
            .edr-table th, .edr-table td { vertical-align: middle; }
            .edr-sticky-1 { position: sticky; left: 0; z-index: 2; background: #fff; min-width: 48px; text-align: center; }
            .edr-sticky-2 { position: sticky; left: 48px; z-index: 2; background: #fff; min-width: 170px; box-shadow: 2px 0 4px rgba(0,0,0,0.06); }
            .edr-table thead .edr-sticky-1, .edr-table thead .edr-sticky-2 { background: #f5f7fa; z-index: 3; }
        </style>`;

        let html = `${sticky_css}<div style="overflow-x:auto;border:1px solid #d1d8dd;border-radius:6px;background:#fff;">
            <table class="table table-bordered table-sm edr-table" style="margin:0;font-size:12px;white-space:nowrap;">
            <thead style="background:#f5f7fa;"><tr>
                <th class="edr-sticky-1">S.No</th><th class="edr-sticky-2">Name of Item</th>
                <th>Batch</th><th>Expiry</th><th>Qty</th><th>Added Date</th>`;

        for (let d = 1; d <= days; d++) {
            const hl = (is_curr && d === today_d) ? "background:#e6f4ff;color:#0d6efd;" : "";
            html += `<th style="text-align:center;min-width:28px;${hl}">
                <div>${d}</div>
                <input type="checkbox" class="edr-day-all" data-day="${d}" title="Select all for day ${d}" style="cursor:pointer;margin-top:2px;">
            </th>`;
        }
        html += `</tr></thead><tbody>`;
        state.items.forEach((item, idx) => {
            const safe_name = frappe.utils.escape_html(item.item_name);
            const exp_val = item.expiry_date || item.expiry || "";
            const batch_val = item.batch_no || "";
            // Convert dd/mm/yyyy -> yyyy-mm-dd for safe date comparison
            const added_iso = (item.added_date && item.added_date.includes("/"))
                ? item.added_date.split("/").reverse().join("-")
                : (item.added_date || "");
            const is_zero_stock = Number(item.qty || 0) <= 0;
            const display_qty = is_zero_stock ? 0 : item.qty;
            html += `<tr><td class="edr-sticky-1">${item.s_no || idx + 1}</td>
                <td class="edr-sticky-2"><b>${safe_name}</b></td>
                <td>${batch_val}</td>
                <td>${exp_val}</td><td style="text-align:center;">${display_qty}</td>
                <td>${item.added_date || ""}</td>`;
            for (let d = 1; d <= days; d++) {
                const cell_date = `${ym}-${String(d).padStart(2, "0")}`;
                const is_today_cell = is_curr && d === today_d;
                const can_edit_day = is_admin || is_today_cell;
                const enabled = !is_zero_stock && (added_iso ? (cell_date >= added_iso) : true);
                const key = `${ym}|${item.item_name}|${d}`;
                const legacy = `${item.item_name}|${d}`;
                const val = state.ticks[key] || state.ticks[legacy];
                const checked = val ? "checked" : "";
                const tip = (val && typeof val === "object" && val.by)
                    ? `Checked by ${val.by} at ${val.at}` : (val ? "Checked" : "");
                const hl = (is_curr && d === today_d) ? "background:#f0f7ff;" : "";
                html += !enabled
                    ? `<td style="background:#f0f2f5;text-align:center;">—</td>`
                    : `<td style="text-align:center;${hl}" title="${frappe.utils.escape_html(tip)}"><input type="checkbox" class="edr-tick" data-day="${d}" data-key="${frappe.utils.escape_html(key)}" ${checked} ${can_edit_day ? 'style="cursor:pointer;"' : 'disabled style="cursor:not-allowed;opacity:0.5;"'}></td>`;
            }
            html += `</tr>`;
        });

        html += `</tbody></table></div>`;
        $body.html(html);

        for (let d = 1; d <= days; d++) {
            const $all = $body.find(`.edr-tick[data-day="${d}"]`);
            const $hdr = $body.find(`.edr-day-all[data-day="${d}"]`);
            if (!$all.length || (!is_admin && !(is_curr && d === today_d))) $hdr.hide(); else sync_day_header(d);
        }

        $body.find(".edr-day-all").on("change", function () {
            const d = $(this).data("day");
            const val = this.checked ? 1 : 0;
            const $targets = $body.find(`.edr-tick[data-day="${d}"]:not(:disabled)`).filter(function () {
                return (this.checked ? 1 : 0) !== val;
            });
            if (!$targets.length) return;
            const keys = [];
            $targets.each(function () { this.checked = !!val; keys.push($(this).data("key")); });
            enqueue(keys, val, $targets);
        });

        $body.find(".edr-tick").on("change", function () {
            const $cb = $(this);
            sync_day_header($cb.data("day"));
            enqueue([$cb.data("key")], this.checked ? 1 : 0, $cb);
        });
    }

    frappe.call({
        method: "emergency_drug_matrix_get",
        callback(r) {
            if (r.message) {
                state.items = r.message.items || [];
                state.ticks = r.message.ticks || {};
                render();
                set_status("saved");
            }
        },
    });
};


frappe.pages['emergency-drug-matrix'].on_page_show = function() {
    setTimeout(() => {
        if (frappe.ui.sidebar && frappe.ui.sidebar.set_workspace_sidebar) {
            frappe.ui.sidebar.set_workspace_sidebar("Outpatient");
        }
    }, 50);
};
