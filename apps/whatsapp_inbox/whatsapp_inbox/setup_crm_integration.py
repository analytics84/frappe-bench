import frappe


LEAD_SCRIPT_NAME = "Optiblack WhatsApp Lead"
DEAL_SCRIPT_NAME = "Optiblack WhatsApp Deal"


def make_script(doctype):
    class_name = doctype.replace(" ", "")

    return f'''
class {class_name} {{
    async onLoad() {{
        let unreadCount = 0;

        try {{
            const status = await this.call(
                "whatsapp_inbox.api.webhook.get_crm_whatsapp_status",
                {{
                    doctype: "{doctype}",
                    docname: this.doc.name
                }}
            ) || {{}};

            unreadCount = Number(status.unread_count || 0);
        }} catch (error) {{
            unreadCount = 0;
        }}

        this.actions = [
            {{
                label:
                    unreadCount > 0
                        ? `WhatsApp (${{unreadCount}})`
                        : "WhatsApp",

                icon: "message-circle",

                onClick: async () => {{
                    try {{
                        const result = await this.call(
                            "whatsapp_inbox.api.webhook.find_or_create_crm_conversation",
                            {{
                                doctype: "{doctype}",
                                docname: this.doc.name
                            }}
                        ) || {{}};

                        if (!result.conversation) {{
                            this.toast.error(
                                "Unable to open WhatsApp conversation"
                            );
                            return;
                        }}

                        this.toast.success(
                            result.created
                                ? "WhatsApp conversation created"
                                : "WhatsApp conversation opened"
                        );

                        window.location.assign(
                            "/app/wa-inbox?conversation=" +
                            encodeURIComponent(result.conversation)
                        );
                    }} catch (error) {{
                        this.toast.error(
                            error?.message ||
                            "Unable to open WhatsApp"
                        );
                    }}
                }}
            }}
        ];
    }}
}}
'''


def upsert_script(name, doctype):
    values = {
        "dt": doctype,
        "view": "Form",
        "enabled": 1,
        "is_standard": 0,
        "script": make_script(doctype),
    }

    if frappe.db.exists("CRM Form Script", name):
        doc = frappe.get_doc("CRM Form Script", name)
        doc.update(values)
        doc.save(ignore_permissions=True)
        print("Updated:", name)
        return name

    doc = frappe.get_doc(
        {
            "doctype": "CRM Form Script",
            "name": name,
            "__newname": name,
            **values,
        }
    )

    doc.insert(
        ignore_permissions=True,
        set_name=name,
    )

    print("Created:", name)
    return doc.name


def install():
    lead = upsert_script(
        LEAD_SCRIPT_NAME,
        "CRM Lead",
    )

    deal = upsert_script(
        DEAL_SCRIPT_NAME,
        "CRM Deal",
    )

    frappe.db.commit()
    frappe.clear_cache()

    print("CRM WhatsApp integration installed")
    print("Lead:", lead)
    print("Deal:", deal)

    return {
        "lead": lead,
        "deal": deal,
    }
