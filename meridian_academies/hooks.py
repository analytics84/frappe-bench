app_name = "meridian_academies"
app_title = "Meridian Academies"
app_publisher = "Optiblack"
app_description = "CRM for Academies built on Frappe CRM"
app_email = "analytics@optiblack.com"
app_license = "mit"

fixtures = [
    {
        "doctype": "Custom Field",
        "filters": [["module", "=", "Meridian Academies"]]
    }
]

doc_events = {
    "CRM Lead": {
        "after_insert": "meridian_academies.events.on_lead_created"
    },
    "CRM Deal": {
        "on_update": "meridian_academies.events.on_deal_won"
    }
}
