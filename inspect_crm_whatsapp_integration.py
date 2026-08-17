import json
from pathlib import Path

import frappe


def field_info(doctype):
    meta = frappe.get_meta(doctype)

    return {
        "exists": bool(frappe.db.exists("DocType", doctype)),
        "fields": [
            {
                "fieldname": field.fieldname,
                "label": field.label,
                "fieldtype": field.fieldtype,
                "options": field.options,
            }
            for field in meta.fields
            if field.fieldname
        ],
    }


print("\n=== INSTALLED APPS ===")
print(json.dumps(frappe.get_installed_apps(), indent=2))

print("\n=== APP VERSIONS ===")
for app in frappe.get_installed_apps():
    try:
        module = frappe.get_module(app)
        print(app, getattr(module, "__version__", "unknown"))
    except Exception as error:
        print(app, "error:", error)

print("\n=== CRM LEAD ===")
print(json.dumps(field_info("CRM Lead"), indent=2, default=str))

print("\n=== CRM DEAL ===")
print(json.dumps(field_info("CRM Deal"), indent=2, default=str))

print("\n=== RELATED PRODUCTIVITY DOCTYPES ===")
for doctype in [
    "CRM Task",
    "CRM Note",
    "CRM Contact",
    "CRM Organization",
    "CRM Status Change Log",
    "ToDo",
    "Note",
]:
    print(
        doctype,
        "exists:",
        bool(frappe.db.exists("DocType", doctype)),
    )

print("\n=== WHATSAPP DOCTYPES ===")
for doctype in ["WA Conversation", "WA Message"]:
    print(json.dumps(field_info(doctype), indent=2, default=str))

print("\n=== CUSTOM ACTION DOCTYPES ===")
for doctype in [
    "CRM Custom Action",
    "CRM Action",
    "Custom HTML Block",
    "Client Script",
]:
    print(
        doctype,
        "exists:",
        bool(frappe.db.exists("DocType", doctype)),
    )

print("\n=== WA PAGE ===")
print(
    frappe.db.get_value(
        "Page",
        "wa-inbox",
        ["name", "title", "module"],
        as_dict=True,
    )
)

print("\n=== SAMPLE LEAD ===")
print(
    frappe.db.get_value(
        "CRM Lead",
        {},
        ["name", "lead_name", "mobile_no", "status"],
        as_dict=True,
    )
)

print("\n=== SAMPLE DEAL ===")
deal_meta = frappe.get_meta("CRM Deal")
deal_fields = ["name", "organization", "status"]

for possible_field in [
    "mobile_no",
    "contact_mobile",
    "contact",
    "contacts",
]:
    if deal_meta.has_field(possible_field):
        deal_fields.append(possible_field)

print(
    frappe.db.get_value(
        "CRM Deal",
        {},
        deal_fields,
        as_dict=True,
    )
)

exit()
