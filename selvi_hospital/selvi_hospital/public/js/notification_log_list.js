frappe.listview_settings["Notification Log"] = {
    onload(listview) {
        listview.page.add_inner_button(__("Clear All"), () => {
            frappe.confirm(
                __("Clear all your notifications from Notification Log?"),
                () => {
                    frappe.call({
                        method: "selvi_hospital.notification_cleanup.clear_my_notifications",
                        args: { only_read: 0 },
                        freeze: true,
                        freeze_message: __("Clearing notifications..."),
                        callback(r) {
                            const deleted = (r && r.message && r.message.deleted) || 0;
                            frappe.show_alert({
                                message: __("Cleared {0} notification(s)", [deleted]),
                                indicator: "green"
                            });
                            listview.refresh();
                        }
                    });
                }
            );
        });
    }
};
