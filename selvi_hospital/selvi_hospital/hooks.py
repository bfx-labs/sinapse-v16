app_name = "selvi_hospital"
app_title = "Selvi Hospital Custom App"
app_publisher = "CubaAR"
app_description = "Customizations for Selvi Hospital"
app_email = "cubaar29@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "selvi_hospital",
# 		"logo": "/assets/selvi_hospital/logo.png",
# 		"title": "Selvi Hospital Custom App",
# 		"route": "/selvi_hospital",
# 		"has_permission": "selvi_hospital.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/selvi_hospital/css/selvi_hospital.css"
app_include_js = [
    "/assets/selvi_hospital/js/inpatient_record_lock_discharged.js",
    "/assets/selvi_hospital/js/report_clear_filters.js",
	"/assets/selvi_hospital/js/hide_timeline.js",
    "/assets/selvi_hospital/js/patient_appointment_list_columns.js",
	"/assets/selvi_hospital/js/auto_refresh_list.js",
    "/assets/selvi_hospital/js/consolidated_sales_summary_cards.js",
    "/assets/selvi_hospital/js/global_list_filter_reset.js",
	"/assets/selvi_hospital/js/idle_auto_logout.js",
    "/assets/selvi_hospital/js/accounts_payable_summary_custom.js",
    "/assets/selvi_hospital/js/ip_bill_summary.js",
    "/assets/selvi_hospital/js/stock_ledger_defaults.js",
    "/assets/selvi_hospital/js/auto_sales_invoice_print_format.js",
    "/assets/selvi_hospital/js/stock_banner_draft_only.js",
    "/assets/selvi_hospital/js/timeline_access.js",
    "/assets/selvi_hospital/js/global_form_tabs_fix.js",
    "/assets/selvi_hospital/js/sales_invoice_smooth_loader.js",
]
page_js = {"print": "public/js/auto_sales_invoice_print_format.js"}

# include js, css files in header of web template
# web_include_css = "/assets/selvi_hospital/css/selvi_hospital.css"
# web_include_js = "/assets/selvi_hospital/js/selvi_hospital.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "selvi_hospital/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
doctype_list_js = {
    "Purchase Invoice": "public/js/purchase_invoice_list.js",
}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "selvi_hospital/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "selvi_hospital.utils.jinja_methods",
# 	"filters": "selvi_hospital.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "selvi_hospital.install.before_install"
# after_install = "selvi_hospital.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "selvi_hospital.uninstall.before_uninstall"
# after_uninstall = "selvi_hospital.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "selvi_hospital.utils.before_app_install"
# after_app_install = "selvi_hospital.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "selvi_hospital.utils.before_app_uninstall"
# after_app_uninstall = "selvi_hospital.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "selvi_hospital.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "selvi_hospital.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events


# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"selvi_hospital.tasks.all"
# 	],
# 	"daily": [
# 		"selvi_hospital.tasks.daily"
# 	],
# 	"hourly": [
# 		"selvi_hospital.tasks.hourly"
# 	],
# 	"weekly": [
# 		"selvi_hospital.tasks.weekly"
# 	],
# 	"monthly": [
# 		"selvi_hospital.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "selvi_hospital.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "selvi_hospital.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "selvi_hospital.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "selvi_hospital.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["selvi_hospital.utils.before_request"]
# after_request = ["selvi_hospital.utils.after_request"]

# Job Events
# ----------
# before_job = ["selvi_hospital.utils.before_job"]
# after_job = ["selvi_hospital.utils.after_job"]


# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"selvi_hospital.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
fixtures = [
    {
        "dt": "Workspace"
    },
    {
        "dt": "Workspace Sidebar",
        "filters": [
            [
                "name",
                "in",
                [
                    "Healthcare",
                    "Outpatient",
                    "Reception",
                    "Inpatient",
                    "Users",
                    "Lab",
                    "Pharmacy",
                    "Nurse",
                    "Practitioner",
                    "Hospital Accounting",
                    "Hospital Admin",
                    "Daily Operations",
                    "Reports"
                ]
            ]
        ]
    },
    {
        "dt": "Desktop Icon",
        "filters": [
            [
                "name",
                "in",
                [
                    "Healthcare",
                    "Outpatient",
                    "Reception",
                    "Inpatient",
                    "Users",
                    "Lab",
                    "Pharmacy",
                    "Hospital Accounting",
                    "Accounts Setup",
                    "Accounting",
                    "Financial Reports",
                    "Hospital Admin",
                    "Daily Operations"
                ]
            ]
        ]
    },
]


# Recent Patient Encounter customizations

fixtures.extend([
    {"dt": "Client Script"},
    {"dt": "Server Script"},
    {"dt": "Notification", "filters": [["is_standard", "=", 0]]},
    {"dt": "Print Format", "filters": [["standard", "=", "No"]]},
    {"dt": "Role Profile"},
    {"dt": "Custom DocPerm"},
])

fixtures.append({
    "dt": "Property Setter",
    "filters": [
        ["name", "in", [
 
           "Patient Encounter-title-in_list_view",
            "Patient Encounter-practitioner_name-in_list_view",
            "Patient Encounter-encounter_date-in_list_view",
            "Patient Encounter-patient_name-in_list_view",
            "Patient Encounter-main-title_field"
        ]]
    ]
})

fixtures.append({
    "dt": "Property Setter",
    "filters": [
        ["name", "in", [
            "Patient Encounter-title-in_list_view",
            "Patient Encounter-practitioner_name-in_list_view",
            "Patient Encounter-encounter_date-in_list_view",
            "Patient Encounter-patient_name-in_list_view",
            "Patient Encounter-main-title_field",
            "Patient Appointment-title-in_list_view",
            "Patient Appointment-practitioner_name-in_list_view",
            "Patient Appointment-main-title_field"
        ]]
    ]
})

fixtures.append({
    "dt": "Custom Field",
    "filters": [
        ["name", "in", [
            "Patient Appointment-custom_patient_type",
            "Patient Encounter-custom_blood_sugar",
            "Sales Invoice-custom_consolidated_payment_status",
            "Sales Invoice-custom_consolidated_paid_amount",
            "Sales Invoice-custom_consolidated_final_invoice",
            "Sales Invoice-custom_consolidated_payment_references"
        ]]
    ]
})

# Custom JavaScript for DocTypes
doctype_js = {
    'Sales Invoice': 'public/js/sales_invoice.js',
    'Inpatient Record': 'public/js/inpatient_record_ip_bill_summary.js',
    'Patient Encounter': 'public/js/patient_encounter.js',
    'Purchase Receipt': 'public/js/purchase_receipt.js',
    'Purchase Invoice': 'public/js/purchase_invoice.js',

# Custom document events
}

doc_events = {
    "*": {
    },
	"Purchase Receipt": {
        "validate": "selvi_hospital.purchase_receipt.calculate_purchase_receipt_gst",
		"before_submit": ["selvi_hospital.purchase_receipt.validate_purchase_receipt_mrp"],
	},
	"Batch": {
		"on_update": ["selvi_hospital.purchase_receipt.sync_item_available_batch_on_batch_save"],
	},
	"Healthcare Service Unit": {
		"before_save": "selvi_hospital.events.service_unit_pricing.sync_service_unit_and_type"
	},
	"Inpatient Record": {
		"validate": [["selvi_hospital.ip_drug_chart.lock_saved_chart_entries", "selvi_hospital.submit_lock.prevent_edit_after_discharge"]],
	},
    "Healthcare Service Unit Type": {
        "before_save": "selvi_hospital.service_unit_type.enforce_day_hours",
    },
    "Patient Appointment": {
        "before_validate": "selvi_hospital.patient_appointment.set_visit_case_type",
    },
    "Purchase Invoice": {
        "validate": "selvi_hospital.purchase_invoice.calculate_purchase_invoice_totals",
    },
    "Patient Appointment": {
        "after_insert": "selvi_hospital.follow_up.link_appointment_to_follow_up",
        "on_update": "selvi_hospital.follow_up.link_appointment_to_follow_up",
    },
    "Patient Encounter": {
        "before_save": "selvi_hospital.follow_up.set_follow_up_date",
        "on_update": "selvi_hospital.follow_up.sync_patient_follow_up",
    },
    'Sales Invoice': {
        'before_validate': [
            'selvi_hospital.sales_invoice.set_inpatient_practitioner',
        ],
        'validate': [
            'selvi_hospital.purchase_receipt.fetch_sales_invoice_batch_mrp_expiry',
        ],
        'before_save': [
            'selvi_hospital.sales_invoice.calculate_advance_balance',
        ],
        'after_insert': 'selvi_hospital.ip_bill_summary.link_consolidated_invoice',
        'on_submit': 'selvi_hospital.ip_bill_summary.sync_from_sales_invoice',
        'on_update_after_submit': 'selvi_hospital.ip_bill_summary.sync_from_sales_invoice',
    },
    'IP Bill Summary': {
        'validate': [
            'selvi_hospital.ip_bill_summary.calculate_total_charges',
            'selvi_hospital.ip_bill_import.validate_source_invoice_import',
        ],
        'before_submit': 'selvi_hospital.ip_bill_summary.validate_before_submit',
        'on_update': 'selvi_hospital.ip_bill_summary.sync_sales_invoice_link',
        'on_update_after_submit': 'selvi_hospital.ip_bill_summary.sync_sales_invoice_link',
    },
    'Payment Entry': {
        'before_validate': 'selvi_hospital.payment_entry.apply_cash_tendered_to_payment_entry',
        'on_submit': [
            'selvi_hospital.ip_bill_summary.sync_from_payment_entry',
            'selvi_hospital.payment_entry.sync_cash_fields_to_sales_invoice',
        ],
        'on_cancel': [
            'selvi_hospital.ip_bill_summary.sync_from_payment_entry',
            'selvi_hospital.payment_entry.sync_cash_fields_to_sales_invoice',
        ],
    },

# Purchase Receipt: save MRP and expiry in the generated Batch
}

doc_events.setdefault("Purchase Receipt", {})["validate"] = (
    "selvi_hospital.purchase_receipt.fetch_batch_mrp_expiry"
)

doc_events.setdefault("Purchase Receipt", {})["on_submit"] = (
    "selvi_hospital.purchase_receipt.update_generated_batch_details"
)

# Keep Item Available Batches synchronized with Batch records
doc_events.setdefault("Batch", {}).update({
    "after_insert": "selvi_hospital.purchase_receipt.sync_item_batches_on_update",
    "on_update": "selvi_hospital.purchase_receipt.sync_item_batches_on_update",
    "after_delete": "selvi_hospital.purchase_receipt.sync_item_batches_on_update",
})
doc_events.setdefault("Stock Ledger Entry", {})["after_insert"] = (
    "selvi_hospital.purchase_receipt.sync_item_batches_from_sle"
)


# Automatic Item Group shelf-life defaults and Batch expiry calculation
doc_events.setdefault("Item", {})["before_validate"] = (
    "selvi_hospital.purchase_receipt.set_item_shelf_life_from_group"
)

doc_events.setdefault("Batch", {})["before_validate"] = (
    "selvi_hospital.purchase_receipt.set_batch_expiry_from_shelf_life"
)

# Include the Item Group shelf-life field in app fixtures
fixtures.append({
    "dt": "Custom Field",
    "filters": [
        ["name", "=", "Item Group-custom_shelf_life_in_days"]
    ]
})


# Automatically populate Item CGST and SGST from the selected tax template.
_item_before_validate = doc_events.setdefault("Item", {}).get("before_validate")

if not _item_before_validate:
    doc_events["Item"]["before_validate"] = [
        "selvi_hospital.purchase_receipt.set_item_gst_from_tax_template"
    ]
elif isinstance(_item_before_validate, str):
    doc_events["Item"]["before_validate"] = [
        _item_before_validate,
        "selvi_hospital.purchase_receipt.set_item_gst_from_tax_template"
    ]
else:
    _item_before_validate.append(
        "selvi_hospital.purchase_receipt.set_item_gst_from_tax_template"
    )



# Automatically set Item Dosage Form from Item Group.
_item_events = doc_events.setdefault("Item", {})
_before_validate = _item_events.get("before_validate")

if not _before_validate:
    _item_events["before_validate"] = [
        "selvi_hospital.purchase_receipt.set_item_dosage_form_from_group"
    ]
elif isinstance(_before_validate, str):
    _item_events["before_validate"] = [
        _before_validate,
        "selvi_hospital.purchase_receipt.set_item_dosage_form_from_group"
    ]
elif "selvi_hospital.purchase_receipt.set_item_dosage_form_from_group" not in _before_validate:
    _before_validate.append(
        "selvi_hospital.purchase_receipt.set_item_dosage_form_from_group"
    )


doctype_js["Medicine Return"] = "public/js/medicine_return.js"

app_include_css = ["/assets/selvi_hospital/css/batch_dropdown.css", "/assets/selvi_hospital/css/workspace_fix.css"]


override_doctype_class = {
    "Medicine Return": "selvi_hospital.selvi_hospital_custom_app.doctype.medicine_return.medicine_return.MedicineReturn"


# Medicine Return Custom DocType event handlers
}

doc_events.setdefault("Medicine Return", {}).update({
    "validate": "selvi_hospital.selvi_hospital_custom_app.doctype.medicine_return.medicine_return.medicine_return_validate",
    "on_submit": "selvi_hospital.selvi_hospital_custom_app.doctype.medicine_return.medicine_return.medicine_return_on_submit",
    "on_cancel": "selvi_hospital.selvi_hospital_custom_app.doctype.medicine_return.medicine_return.medicine_return_on_cancel",
})

# Automatically select Item GST template based on Is Drug.
_item_events = doc_events.setdefault("Item", {})
_item_before_validate = _item_events.get("before_validate")

_new_gst_hook = "selvi_hospital.item.custom_item.set_item_tax_template"
_existing_gst_hook = "selvi_hospital.purchase_receipt.set_item_gst_from_tax_template"

if isinstance(_item_before_validate, str):
    _item_before_validate = [_item_before_validate]
elif not _item_before_validate:
    _item_before_validate = []

if _new_gst_hook not in _item_before_validate:
    if _existing_gst_hook in _item_before_validate:
        _item_before_validate.insert(
            _item_before_validate.index(_existing_gst_hook),
            _new_gst_hook
        )
    else:
        _item_before_validate.append(_new_gst_hook)

_item_events["before_validate"] = _item_before_validate


# Automatically configure Strip UOM for Tablet Items.
_item_events = doc_events.setdefault("Item", {})
_item_before_validate = _item_events.get("before_validate")

if isinstance(_item_before_validate, str):
    _item_before_validate = [_item_before_validate]
elif not _item_before_validate:
    _item_before_validate = []

if "selvi_hospital.purchase_receipt.set_tablet_item_uom" not in _item_before_validate:
    _item_before_validate.append("selvi_hospital.purchase_receipt.set_tablet_item_uom")

_item_events["before_validate"] = _item_before_validate

# Item form customization
doctype_js["Item"] = "public/js/item.js"

# Automatically link drug Items to Medication records
def _append_item_medication_hook(event, hook):
    events = doc_events.setdefault("Item", {})
    existing = events.get(event)

    if not existing:
        events[event] = hook
    elif isinstance(existing, str):
        if existing != hook:
            events[event] = [existing, hook]
    elif hook not in existing:
        existing.append(hook)


_append_item_medication_hook(
    "after_insert",
    "selvi_hospital.item.medication.sync_item_to_medication"
)

_append_item_medication_hook(
    "on_update",
    "selvi_hospital.item.medication.sync_item_to_medication"
)


# Automatic Sales Invoice batch allocation
_sales_invoice_before_validate = doc_events.setdefault(
    "Sales Invoice", {}
).get("before_validate")

if not _sales_invoice_before_validate:
    doc_events["Sales Invoice"]["before_validate"] = ['selvi_hospital.sales_invoice_batch_allocation.allocate_sales_invoice_batches']
elif isinstance(_sales_invoice_before_validate, str):
    doc_events["Sales Invoice"]["before_validate"] = [
        _sales_invoice_before_validate,
        'selvi_hospital.sales_invoice_batch_allocation.allocate_sales_invoice_batches',
    ]
elif 'selvi_hospital.sales_invoice_batch_allocation.allocate_sales_invoice_batches' not in _sales_invoice_before_validate:
    _sales_invoice_before_validate.append('selvi_hospital.sales_invoice_batch_allocation.allocate_sales_invoice_batches')






# Automatically link existing Vital Signs to newly created Patient Encounter
_vital_hook = "selvi_hospital.vital_signs.link_vital_signs_to_encounter"
_encounter_hooks = doc_events.setdefault("Patient Encounter", {})
_after_insert = _encounter_hooks.get("after_insert")

if isinstance(_after_insert, str):
    _after_insert = [_after_insert]
elif not _after_insert:
    _after_insert = []

if _vital_hook not in _after_insert:
    _after_insert.append(_vital_hook)

_encounter_hooks["after_insert"] = _after_insert

# Create Sales Invoice batch bundles after invoice and item rows are saved.
_sales_invoice_on_update = doc_events.setdefault(
    "Sales Invoice", {}
).get("on_update")

_bundle_handler = (
    "selvi_hospital.sales_invoice_batch_allocation.create_sales_invoice_batch_bundles"
)

if not _sales_invoice_on_update:
    doc_events["Sales Invoice"]["on_update"] = [_bundle_handler]
elif isinstance(_sales_invoice_on_update, str):
    if _bundle_handler not in _sales_invoice_on_update:
        doc_events["Sales Invoice"]["on_update"] = [
            _sales_invoice_on_update,
            _bundle_handler,
        ]
elif _bundle_handler not in _sales_invoice_on_update:
    _sales_invoice_on_update.append(_bundle_handler)

doc_events.setdefault("Patient", {})["before_save"] = (
    "selvi_hospital.patient.format_patient_name"
)
doc_events.setdefault("Patient", {})["before_insert"] = (
    "selvi_hospital.patient.validate_duplicate_patient"
)
doc_events.setdefault("Patient", {})["on_update"] = (
    "selvi_hospital.patient.sync_patient_name_on_update"
)


# Patient Appointment consultation day and charge customization
doctype_js["Patient Appointment"] = (
    "public/js/patient_appointment_consultation.js"
)

_consultation_invoice_hook = (
    "selvi_hospital.consultation_charge.apply_appointment_consultation_charge"
)
_si_events = doc_events.setdefault("Sales Invoice", {})
_si_before_validate = _si_events.get("before_validate")

if isinstance(_si_before_validate, str):
    _si_before_validate = [_si_before_validate]
elif not _si_before_validate:
    _si_before_validate = []

if _consultation_invoice_hook not in _si_before_validate:
    _si_before_validate.append(_consultation_invoice_hook)

_si_events["before_validate"] = _si_before_validate

fixtures.append({
    "dt": "Custom Field",
    "filters": [
        ["name", "in", [
            "Patient Appointment-custom_consultation_day",
            "Patient Appointment-custom_consultation_charge"
        ]]
    ]
})

# Healthcare Practitioner dynamic naming
doc_events.setdefault("Healthcare Practitioner", {})["autoname"] = (
    "selvi_hospital.healthcare_practitioner.autoname_practitioner"
)

# Consultation day -> billing item mapping
doctype_js = doctype_js or {}
doctype_js["Patient Appointment"] = "public/js/patient_appointment_consultation.js"

doc_events = doc_events or {}
_pa_events = doc_events.setdefault("Patient Appointment", {})
_pa_before_validate = _pa_events.get("before_validate", [])
if isinstance(_pa_before_validate, str):
    _pa_before_validate = [_pa_before_validate]

_consultation_handler = "selvi_hospital.consultation_charge.set_consultation_billing_item"
if _consultation_handler not in _pa_before_validate:
    _pa_before_validate.append(_consultation_handler)

_pa_events["before_validate"] = _pa_before_validate

# Use consultation-day Item Price in the Patient Appointment payment dialog
globals().setdefault("override_whitelisted_methods", {})[
    "healthcare.healthcare.utils.get_appointment_billing_item_and_rate"
] = "selvi_hospital.consultation_charge.get_appointment_billing_item_and_rate"




# BEGIN DOCTOR ONLY APPOINTMENT DASHBOARD
_doctype_list_js = globals().get("doctype_list_js", {})
_doctype_list_js["Patient Appointment"] = "public/js/doctor_appointment_queue.js"
doctype_list_js = _doctype_list_js
# END DOCTOR ONLY APPOINTMENT DASHBOARD


# Set Sales Invoice payable totals after standard validation calculations.
_si_events = doc_events.setdefault("Sales Invoice", {})

_si_validate = _si_events.get("validate", [])
if isinstance(_si_validate, str):
    _si_validate = [_si_validate]

_si_handler = "selvi_hospital.sales_invoice.update_overall_discount"

if _si_handler not in _si_validate:
    _si_validate.append(_si_handler)

_si_events["validate"] = _si_validate

# Remove only our duplicate before_save handler, if present.
_si_before_save = _si_events.get("before_save", [])
if isinstance(_si_before_save, str):
    _si_before_save = [_si_before_save]

_si_before_save = [
    handler for handler in _si_before_save
    if handler != _si_handler
]

if _si_before_save:
    _si_events["before_save"] = _si_before_save
else:
    _si_events.pop("before_save", None)

# Disable automatic advance balance calculation for Sales Invoice.
_si_events = doc_events.setdefault("Sales Invoice", {})
_si_before_save = _si_events.get("before_save", [])

if isinstance(_si_before_save, str):
    _si_before_save = [_si_before_save]

_si_events["before_save"] = [
    handler for handler in _si_before_save
    if handler != "selvi_hospital.sales_invoice.calculate_advance_balance"
]

if not _si_events["before_save"]:
    _si_events.pop("before_save", None)


# FINAL SALES INVOICE HOOK CONFIGURATION
_si_events = doc_events.setdefault("Sales Invoice", {})

_si_handler = "selvi_hospital.sales_invoice.update_overall_discount"
_validate = _si_events.get("validate", [])
_validate = [_validate] if isinstance(_validate, str) else list(_validate or [])
if _si_handler not in _validate:
    _validate.append(_si_handler)
_si_events["validate"] = _validate

_before_save = _si_events.get("before_save", [])
_before_save = [_before_save] if isinstance(_before_save, str) else list(_before_save or [])
_before_save = [
    h for h in _before_save
    if h not in (
        "selvi_hospital.sales_invoice.calculate_advance_balance",
        _si_handler,
    )
]
if _before_save:
    _si_events["before_save"] = _before_save
else:
    _si_events.pop("before_save", None)

# Use transaction-level GST only for Purchase Receipt and Purchase Invoice
for doctype in ("Purchase Receipt", "Purchase Invoice"):
    events = doc_events.setdefault(doctype, {})
    handler = (
        "selvi_hospital.purchase_receipt."
        "clear_item_tax_template_for_purchase_docs"
    )
    existing = events.get("before_validate")

    if not existing:
        events["before_validate"] = handler
    elif isinstance(existing, list):
        if handler not in existing:
            existing.append(handler)
    elif existing != handler:
        events["before_validate"] = [existing, handler]


# Remove duplicate Output GST rows immediately before saving purchase documents
for _doctype in ("Purchase Receipt", "Purchase Invoice"):
    _events = doc_events.setdefault(_doctype, {})
    _handler = (
        "selvi_hospital.purchase_receipt."
        "remove_duplicate_purchase_output_taxes"
    )
    _existing = _events.get("before_save")

    if not _existing:
        _events["before_save"] = _handler
    elif isinstance(_existing, list):
        if _handler not in _existing:
            _existing.append(_handler)
    elif _existing != _handler:
        _events["before_save"] = [_existing, _handler]


# Prevent GST from being applied to Sales Invoices
doc_events.setdefault("Sales Invoice", {}).setdefault("before_validate", []).append(
    "selvi_hospital.sales_invoice_gst_block.block_sales_invoice_gst"
)

doc_events.setdefault('Sales Invoice', {}).setdefault('validate', []).append('selvi_hospital.sales_invoice_gst_block.block_sales_invoice_gst')

doc_events.setdefault('Sales Invoice', {}).setdefault('before_submit', []).append('selvi_hospital.sales_invoice_gst_block.block_sales_invoice_gst')

# Enforce GST removal after invoice calculations and immediately before submission
for _event in ("validate", "before_submit"):
    _handlers = doc_events.setdefault("Sales Invoice", {}).setdefault(_event, [])
    _handler = "selvi_hospital.sales_invoice_gst_block.block_sales_invoice_gst"
    if _handler not in _handlers:
        _handlers.append(_handler)



boot_session = ["selvi_hospital.sidebar_boot.filter_staff_sidebars"]

doc_events.setdefault("Purchase Invoice", {})["on_submit"] = (
    "selvi_hospital.purchase_receipt.check_purchase_invoice_mrp_spike"
)

# Notify Super Admin & Administrator when Purchase Receipt / Purchase Invoice MRP increases > 20%
for _mrp_dt in ("Purchase Receipt", "Purchase Invoice"):
    _mrp_events = doc_events.setdefault(_mrp_dt, {})
    _mrp_handler = "selvi_hospital.purchase_receipt.check_mrp_spike_on_purchase_save"
    for _ev in ("after_insert", "on_update"):
        _existing = _mrp_events.get(_ev)
        if not _existing:
            _mrp_events[_ev] = _mrp_handler
        elif isinstance(_existing, list) and _mrp_handler not in _existing:
            _existing.append(_mrp_handler)
        elif _existing != _mrp_handler:
            _mrp_events[_ev] = [_existing, _mrp_handler]

# Dynamic Mode of Payment required fields on Payment Entry
doctype_js.setdefault("Payment Entry", "public/js/payment_entry.js")
doc_events.setdefault("Payment Entry", {}).setdefault("validate", []).append(
    "selvi_hospital.payment_entry.validate_payment_mode_requirements"
)

# Daily reminder to Super Admin & Administrator for upcoming/overdue Purchase Invoices
scheduler_events = globals().setdefault("scheduler_events", {})
scheduler_events.setdefault("daily", []).append(
    "selvi_hospital.purchase_receipt.send_purchase_due_date_alerts"
)


doc_events.setdefault("Sales Invoice", {}).setdefault("before_submit", []).insert(
    0, "selvi_hospital.sales_invoice_batch_allocation.prepare_sales_invoice_before_submit"
)

# Prevent previous user's last route or redirect-to from hijacking next login in same tab
web_include_js = list(set((globals().get("web_include_js") or []) + [
    "/assets/selvi_hospital/js/clear_stale_redirect.js",
    "/assets/selvi_hospital/js/timeline_access.js",
]))

def clear_stale_redirect_on_session_creation(login_manager=None):
    import frappe
    if hasattr(frappe.local, "response") and isinstance(frappe.local.response, dict):
        frappe.local.response.pop("redirect_to", None)
        user = getattr(frappe.session, "user", None)
        if user and user not in ("Administrator", "Guest"):
            roles = set(frappe.get_roles(user))
            if "Doctor" in roles and "System Manager" not in roles:
                frappe.local.response["home_page"] = "/desk/patient-appointment"

on_session_creation = "selvi_hospital.hooks.clear_stale_redirect_on_session_creation"

def get_user_home_page(user=None):
    import frappe
    user = user or getattr(frappe.session, "user", None)
    if user and user not in ("Administrator", "Guest"):
        roles = set(frappe.get_roles(user))
        if "Doctor" in roles and "System Manager" not in roles:
            return "/desk/patient-appointment"
    return None

get_home_page = "selvi_hospital.hooks.get_user_home_page"

# Auto-refresh list views across all DocTypes on insert/update/submit/cancel/trash
doc_events = globals().get("doc_events") or {}
_wildcard_events = doc_events.setdefault("*", {})
for _ev in ("after_insert", "on_update", "on_submit", "on_cancel", "on_trash"):
    _existing = _wildcard_events.get(_ev)
    _handler = "selvi_hospital.realtime_list.publish_global_list_update"
    if not _existing:
        _wildcard_events[_ev] = _handler
    elif isinstance(_existing, list) and _handler not in _existing:
        _existing.append(_handler)
    elif isinstance(_existing, str) and _existing != _handler:
        _wildcard_events[_ev] = [_existing, _handler]

_pe_bv = doc_events.setdefault("Payment Entry", {}).get("before_validate")
if isinstance(_pe_bv, str):
    doc_events["Payment Entry"]["before_validate"] = ["selvi_hospital.payment_entry.bypass_receive_transaction_reference", _pe_bv]
elif isinstance(_pe_bv, list):
    if "selvi_hospital.payment_entry.bypass_receive_transaction_reference" not in _pe_bv:
        _pe_bv.insert(0, "selvi_hospital.payment_entry.bypass_receive_transaction_reference")
else:
    doc_events["Payment Entry"]["before_validate"] = ["selvi_hospital.payment_entry.bypass_receive_transaction_reference"]


# Delete Notification Log entries once marked as read
doc_events = doc_events or {}
_nl_events = doc_events.setdefault("Notification Log", {})
_nl_on_update = _nl_events.get("on_update", [])
if isinstance(_nl_on_update, str):
    _nl_on_update = [_nl_on_update]
_nl_handler = "selvi_hospital.notification_cleanup.delete_read_notification_log"
if _nl_handler not in _nl_on_update:
    _nl_on_update.append(_nl_handler)
_nl_events["on_update"] = _nl_on_update
# Notification Log List View Clear All button
doctype_list_js = globals().setdefault("doctype_list_js", {})
doctype_list_js["Notification Log"] = "public/js/notification_log_list.js"

def _patch_send_registration_sms():
    import frappe
    from healthcare.healthcare.doctype.healthcare_settings import healthcare_settings

    if getattr(healthcare_settings, "_selvi_guarded", False):
        return

    _orig_send_reg_sms = healthcare_settings.send_registration_sms

    def _safe_send_registration_sms(patient):
        gateway_url = (frappe.db.get_single_value("SMS Settings", "sms_gateway_url") or "").strip()
        if not gateway_url:
            return
        return _orig_send_reg_sms(patient)

    _safe_send_registration_sms._selvi_guarded = True
    healthcare_settings.send_registration_sms = _safe_send_registration_sms

_patch_send_registration_sms()

# Permanent batch stock guard: validate against true warehouse/ledger batch stock across all receipts
from selvi_hospital.batch_stock_guard import apply_batch_stock_guard as _apply_batch_stock_guard
_apply_batch_stock_guard()


# Map Patient Encounter -> Sales Invoice (custom_perscription) -> Payment Entry (custom_patient_encounter)
_si_bv = doc_events.setdefault("Sales Invoice", {}).setdefault("before_validate", [])
for _h in reversed([
    "selvi_hospital.sales_invoice.populate_encounter_from_items",
    "selvi_hospital.sales_invoice.set_allow_zero_valuation_rate",
]):
    if _h not in _si_bv:
        _si_bv.insert(0, _h)
doc_events.setdefault("Payment Entry", {}).setdefault("before_validate", []).insert(
    0, "selvi_hospital.payment_entry.populate_encounter_from_sales_invoice"
)


# Permanent Medication & Patient Encounter Drug Code guards
doc_events.setdefault("Medication", {})["validate"] = "selvi_hospital.medication_guard.sync_medication_linked_items"
doc_events.setdefault("Patient Encounter", {})["before_validate"] = "selvi_hospital.medication_guard.normalize_encounter_drug_codes"


# Map custom_bill_no, rates, and GST % when creating Purchase Invoice from Purchase Receipt
override_whitelisted_methods = globals().get("override_whitelisted_methods", {})
override_whitelisted_methods["erpnext.stock.doctype.purchase_receipt.purchase_receipt.make_purchase_invoice"] = (
    "selvi_hospital.purchase_invoice_mapper.make_purchase_invoice"
)

permission_query_conditions = {
    "Healthcare Practitioner": "selvi_hospital.permissions.healthcare_practitioner_query",
    "Patient Appointment": "selvi_hospital.permissions.patient_appointment_query",
    "Patient Encounter": "selvi_hospital.permissions.patient_encounter_query",
}


# Delete Visit Entry + linked Fee Validity
doctype_js = globals().get("doctype_js", {})
doctype_js["Patient Appointment"] = "public/js/patient_appointment_delete.js"
doctype_list_js = globals().get("doctype_list_js", {})
doctype_list_js["Patient Appointment"] = "public/js/patient_appointment_delete.js"

fixtures.append({
    "dt": "Report",
    "filters": [
        ["name", "in", ["Patient Visit Entry"]]
    ]
})


# === FULL DB FIXTURES OVERRIDE ===
# Replace narrow per-field fixture filters so all DB customizations export cleanly
fixtures = [
    f for f in fixtures
    if f.get("dt") not in ("Report", "Custom Field", "Property Setter")
]
fixtures.extend([
    {"dt": "Report", "filters": [["is_standard", "=", "No"]]},
    {"dt": "Custom Field"},
    {"dt": "Property Setter"},
])

# Ensure Emergency Drug warehouse exists on every environment after migrate
if "after_migrate" in globals():
    if isinstance(after_migrate, list):
        after_migrate.append("selvi_hospital.setup.warehouses.ensure_emergency_drug_warehouse")
    else:
        after_migrate = [after_migrate, "selvi_hospital.setup.warehouses.ensure_emergency_drug_warehouse"]
else:
    after_migrate = ["selvi_hospital.setup.warehouses.ensure_emergency_drug_warehouse"]

after_migrate.append("selvi_hospital.setup.emergency_drugs.ensure_emergency_drug_schema")
after_migrate.append("selvi_hospital.setup.purchase_columns.ensure_purchase_warehouse_columns")
after_migrate.append("selvi_hospital.setup.hospital_setup.setup_hospital_infrastructure")

# Hospital Store / Consumables / Medical Equipment item rules
if "doc_events" in globals() and isinstance(doc_events, dict):
    item_events = doc_events.setdefault("Item", {})
    existing_validate = item_events.get("validate")
    if isinstance(existing_validate, list):
        existing_validate.append("selvi_hospital.setup.item_rules.enforce_hospital_item_defaults")
    elif existing_validate:
        item_events["validate"] = [existing_validate, "selvi_hospital.setup.item_rules.enforce_hospital_item_defaults"]
    else:
        item_events["validate"] = "selvi_hospital.setup.item_rules.enforce_hospital_item_defaults"
else:
    doc_events = {
        "Item": {
            "validate": "selvi_hospital.setup.item_rules.enforce_hospital_item_defaults"
        }
    }

# Always open Item Group in List view instead of Tree view
if "doctype_tree_js" in globals() and isinstance(doctype_tree_js, dict):
    doctype_tree_js["Item Group"] = "public/js/item_group_tree.js"
else:
    doctype_tree_js = {"Item Group": "public/js/item_group_tree.js"}

# Force Item Group to always open in List view across Desk
if "app_include_js" in globals():
    if isinstance(app_include_js, list):
        app_include_js.append("/assets/selvi_hospital/js/item_group_list_redirect.js")
    elif isinstance(app_include_js, str):
        app_include_js = [app_include_js, "/assets/selvi_hospital/js/item_group_list_redirect.js"]
else:
    app_include_js = ["/assets/selvi_hospital/js/item_group_list_redirect.js"]

# Global Title Case normalization for name and address fields
_norm_wildcard = doc_events.setdefault("*", {})
_norm_handler = "selvi_hospital.utils.normalize.normalize_doc_names"
_norm_existing = _norm_wildcard.get("before_save")
if not _norm_existing:
    _norm_wildcard["before_save"] = _norm_handler
elif isinstance(_norm_existing, list) and _norm_handler not in _norm_existing:
    _norm_existing.append(_norm_handler)
elif isinstance(_norm_existing, str) and _norm_existing != _norm_handler:
    _norm_wildcard["before_save"] = [_norm_existing, _norm_handler]
