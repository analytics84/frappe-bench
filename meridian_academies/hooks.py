app_name = "meridian_academies"
app_title = "Meridian Academies"
app_publisher = "Optiblack"
app_description = "CRM for Academies built on Frappe CRM"
app_email = "analytics@optiblack.com"
app_license = "mit"

# Fixtures - custom fields added to CRM DocTypes
fixtures = [
    {
        "doctype": "Custom Field",
        "filters": [
            ["module", "=", "Meridian Academies"]
        ]
    }
]

# Doc Events - trigger logic when CRM records change
doc_events = {
    "CRM Leads": {
        "after_insert": "meridian_academies.events.on_lead_created"
    }
}
