app_name = "sinapse_demo"
app_title = "Sinapse Demo"
app_publisher = "Blue Fire Experts"
app_description = "Cross-border patient referral demo customizations and branding"
app_email = "dev@bluefireexperts.com"
app_license = "MIT"

fixtures = [
    {"dt": "Module Def", "filters": [["name", "=", "MedBridge"]]},
    {"dt": "DocType", "filters": [["name", "in", ["Partner Hospital", "MedBridge Referral"]]]},
    {"dt": "Client Script", "filters": [["dt", "in", ["Partner Hospital", "MedBridge Referral"]]]},
    {"dt": "Number Card", "filters": [["document_type", "in", ["Partner Hospital", "MedBridge Referral"]]]},
    {"dt": "Dashboard Chart", "filters": [["document_type", "in", ["Partner Hospital", "MedBridge Referral"]]]},
    {"dt": "Workspace", "filters": [["name", "=", "MedBridge"]]},
    {"dt": "Workspace Sidebar", "filters": [["name", "=", "MedBridge"]]},
    {"dt": "Desktop Icon", "filters": [["label", "=", "MedBridge"]]},
]
