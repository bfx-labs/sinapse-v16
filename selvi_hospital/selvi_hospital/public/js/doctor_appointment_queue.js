(function () {
    const doctype = "Patient Appointment";
    const prototype = frappe.views?.ListView?.prototype;

    if (!prototype || prototype.__doctorOnlyDashboardPatched) return;

    prototype.__doctorOnlyDashboardPatched = true;

    function isDoctorUser() {
        return (
            frappe.session.user !== "Administrator" &&
            frappe.user.has_role("Doctor")
        );
    }

    function resetPersistedListFilters(dt) {
        try {
            // 1. Strip any stale filter query params from the browser URL
            if (window.location.search) {
                window.history.replaceState({}, document.title, window.location.pathname);
            }
            // 2. Clear Frappe's saved per-user ListView filters in _user_settings
            if (frappe.model?.user_settings?.save) {
                frappe.model.user_settings.save(dt, "Filters", []);
            }
            if (frappe.user_settings?.[dt]) {
                frappe.user_settings[dt].Filters = [];
            }
        } catch (e) {
            console.warn("Unable to clear saved list filters:", e);
        }
    }

    // Intercept before ListView reads saved filters on initial load / refresh
    const originalGetFiltersFromUrl = prototype.get_filters_from_url;
    if (typeof originalGetFiltersFromUrl === "function") {
        prototype.get_filters_from_url = function () {
            if (this.doctype === doctype && isDoctorUser()) {
                resetPersistedListFilters(doctype);
                return [];
            }
            return originalGetFiltersFromUrl.apply(this, arguments);
        };
    }

    const originalSetupView = prototype.setup_view;

    prototype.setup_view = function () {
        if (this.doctype === doctype && isDoctorUser()) {
            resetPersistedListFilters(doctype);
        }

        const result = originalSetupView.apply(this, arguments);

        if (this.doctype !== doctype || this.__doctorDashboardStarted) {
            return result;
        }

        this.__doctorDashboardStarted = true;

        if (!isDoctorUser()) {
            return result;
        }

        const listview = this;
        let practitioner = null;
        let summaryData = null;
        let selectedDate = frappe.datetime.get_today();
        let diagnosisNote = "";
        let diagnosisDebounceTimer = null;
        let applyingFilters = false;
        let currentCardType = "total";

        const cardTheme = {
            total: {
                selector: ".doctor-card-total",
                border: "#2563eb",
                shadow: "0 4px 12px rgba(37, 99, 235, 0.18)",
                badgeBg: "#dbeafe",
                badgeColor: "#1d4ed8"
            },
            upcoming: {
                selector: ".doctor-card-upcoming",
                border: "#b7791f",
                shadow: "0 4px 12px rgba(183, 121, 31, 0.22)",
                badgeBg: "#fef3c7",
                badgeColor: "#92400e"
            },
            completed: {
                selector: ".doctor-card-completed",
                border: "#15803d",
                shadow: "0 4px 12px rgba(21, 128, 61, 0.18)",
                badgeBg: "#dcfce7",
                badgeColor: "#166534"
            }
        };

        function updateActiveCardUI(type) {
            const $summary = $(listview.page.wrapper).find(".doctor-appointment-summary");
            if (!$summary.length) return;

            const activeType = cardTheme[type] ? type : "total";
            const theme = cardTheme[activeType];

            $summary.find(".doctor-summary-card").css({
                border: "2px solid transparent",
                "box-shadow": "none",
                opacity: "0.72",
                transition: "all 0.15s ease"
            });
            $summary.find(".doctor-card-active-badge").hide();

            const $activeCard = $summary.find(theme.selector);
            $activeCard.css({
                border: `2px solid ${theme.border}`,
                "box-shadow": theme.shadow,
                opacity: "1"
            });
            $activeCard.find(".doctor-card-active-badge").css({
                display: "inline-block",
                background: theme.badgeBg,
                color: theme.badgeColor
            });
        }

        async function applyCardFilter(type) {
            if (!practitioner || !summaryData || applyingFilters) return;
            currentCardType = type || currentCardType;
            updateActiveCardUI(currentCardType);

            applyingFilters = true;
            const hasDiagnosisSearch = Boolean((diagnosisNote || "").trim());

            const filters = [
                [doctype, "practitioner", "=", practitioner]
            ];

            if (!hasDiagnosisSearch && selectedDate) {
                filters.push([doctype, "appointment_date", "=", selectedDate]);
            }

            if (currentCardType === "upcoming" || currentCardType === "completed") {
                const names = currentCardType === "upcoming"
                    ? (summaryData.upcoming_names || [])
                    : (summaryData.completed_names || []);

                filters.push([
                    doctype,
                    "name",
                    "in",
                    names.length ? names : ["__no_matching_appointments__"]
                ]);
            } else if (hasDiagnosisSearch) {
                const names = summaryData.matching_names || [];
                filters.push([
                    doctype,
                    "name",
                    "in",
                    names.length ? names : ["__no_matching_appointments__"]
                ]);
            }

            try {
                await listview.filter_area.clear(false);
                await listview.filter_area.set(filters);

                // Keep URL clean so hard refresh never replays ad-hoc search filters
                if (window.location.search) {
                    window.history.replaceState({}, document.title, window.location.pathname);
                }

                listview.start = 0;
                listview.refresh();

            } catch (error) {
                console.error("Doctor appointment filter error:", error);
                frappe.msgprint(__("Unable to apply appointment filters."));
            } finally {
                applyingFilters = false;
            }
        }

        function attachStandardFilterBarControls() {
            const $filterBar = $(listview.page.wrapper).find(".standard-filter-section");
            if (!$filterBar.length || $filterBar.find(".doctor-std-diagnosis-wrap").length) return;

            const $dateInput = $filterBar.find('[data-fieldname="appointment_date"] input');
            if ($dateInput.length) {
                $dateInput.off("change.doctorQueue").on("change.doctorQueue", function () {
                    const val = listview.filter_area.standard_filters_wrapper
                        ?.find('[data-fieldname="appointment_date"]')
                        ?.data("field")?.get_value();
                    if (val && val !== selectedDate) {
                        selectedDate = val;
                        diagnosisNote = "";
                        $filterBar.find(".doctor-std-diagnosis-input").val("");
                        currentCardType = "total";
                        loadSummary(true);
                    }
                });
            }

            const $diagWrap = $(`
                <div class="form-group frappe-control input-max-width col-md-2 doctor-std-diagnosis-wrap"
                     data-fieldname="custom_diagnosis_search">
                    <input type="text"
                           class="form-control input-xs doctor-std-diagnosis-input"
                           placeholder="Diagnosis (all dates)"
                           title="Filter appointments by Diagnosis across all dates">
                </div>
            `);

            $filterBar.append($diagWrap);

            $diagWrap.on("input", ".doctor-std-diagnosis-input", function () {
                diagnosisNote = this.value || "";
                if (diagnosisNote.trim()) {
                    currentCardType = "total";
                }
                clearTimeout(diagnosisDebounceTimer);
                diagnosisDebounceTimer = setTimeout(function () {
                    loadSummary(true);
                }, 350);
            });
        }

        function renderDashboard(data) {
            summaryData = data;

            const $main = $(listview.page.wrapper)
                .find(".layout-main-section")
                .first();

            if (!$main.length) return;

            if (!$main.find(".doctor-appointment-summary").length) {
                $main.prepend(`
                    <div class="doctor-appointment-summary"
                         style="margin:15px 0 20px;">
                        <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:15px;">

                            <div class="doctor-summary-card doctor-card-total"
                                 style="cursor:pointer;background:#eaf2ff;border:2px solid transparent;border-radius:10px;padding:18px;">
                                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                                    <span>Total Appointments</span>
                                    <span class="doctor-card-active-badge"
                                          style="display:none;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;">
                                        Active
                                    </span>
                                </div>
                                <div class="doctor-summary-total"
                                     style="font-size:28px;font-weight:700;color:#2563eb;">0</div>
                                <small>Click to view all appointments</small>
                            </div>

                            <div class="doctor-summary-card doctor-card-upcoming"
                                 style="cursor:pointer;background:#fff7df;border:2px solid transparent;border-radius:10px;padding:18px;">
                                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                                    <span>Upcoming Appointments</span>
                                    <span class="doctor-card-active-badge"
                                          style="display:none;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;">
                                        Active
                                    </span>
                                </div>
                                <div class="doctor-summary-upcoming"
                                     style="font-size:28px;font-weight:700;color:#b7791f;">0</div>
                                <small>Click to view upcoming appointments</small>
                            </div>

                            <div class="doctor-summary-card doctor-card-completed"
                                 style="cursor:pointer;background:#e8f7ee;border:2px solid transparent;border-radius:10px;padding:18px;">
                                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                                    <span>Completed Appointments</span>
                                    <span class="doctor-card-active-badge"
                                          style="display:none;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;">
                                        Active
                                    </span>
                                </div>
                                <div class="doctor-summary-completed"
                                     style="font-size:28px;font-weight:700;color:#15803d;">0</div>
                                <small>Click to view completed appointments</small>
                            </div>

                        </div>
                    </div>
                `);

                const $summary = $main.find(".doctor-appointment-summary");

                $summary.on("click", ".doctor-card-total", function () {
                    applyCardFilter("total");
                });

                $summary.on("click", ".doctor-card-upcoming", function () {
                    applyCardFilter("upcoming");
                });

                $summary.on("click", ".doctor-card-completed", function () {
                    applyCardFilter("completed");
                });
            }

            attachStandardFilterBarControls();

            const $summary = $main.find(".doctor-appointment-summary");
            $summary.find(".doctor-summary-total").text(data.total);
            $summary.find(".doctor-summary-upcoming").text(data.upcoming);
            $summary.find(".doctor-summary-completed").text(data.completed);
            updateActiveCardUI(currentCardType);
        }

        function loadSummary(refreshList = false) {
            frappe.call({
                method: "selvi_hospital.events.doctor_appointment_queue.get_doctor_appointment_summary",
                args: {
                    selected_date: selectedDate,
                    diagnosis_note: diagnosisNote
                },
                callback: function (response) {
                    renderDashboard(response.message || {
                        total: 0,
                        upcoming: 0,
                        completed: 0,
                        matching_names: [],
                        upcoming_names: [],
                        completed_names: []
                    });

                    if (refreshList) {
                        applyCardFilter(currentCardType);
                    }
                },
                error: function (error) {
                    console.error("Doctor appointment summary error:", error);
                    frappe.msgprint(__("Unable to load appointment statistics."));
                }
            });
        }

        frappe.call({
            method: "selvi_hospital.events.doctor_appointment_queue.get_logged_in_doctor_practitioner",

            callback: function (r) {
                practitioner = r.message;

                if (!practitioner) return;

                loadSummary(true);

                if (!listview.__doctorAutoRefreshTimer) {
                    listview.__doctorAutoRefreshTimer = setInterval(function () {
                        if (
                            document.hidden ||
                            !cur_list ||
                            cur_list.doctype !== doctype
                        ) {
                            return;
                        }
                        loadSummary(true);
                    }, 15000);
                }
            }
        });

        return result;
    };
})();
