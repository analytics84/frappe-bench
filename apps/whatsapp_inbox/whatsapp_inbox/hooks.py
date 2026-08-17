app_name = "whatsapp_inbox"
app_title = "Optiblack WhatsApp Inbox"
app_publisher = "Optiblack"
app_description = "Unified WhatsApp Inbox for Frappe CRM"
app_email = "Analytics@optiblack.com"
app_license = "mit"
required_apps = ["crm"]

after_install = "whatsapp_inbox.setup_crm_integration.install"
after_migrate = ["whatsapp_inbox.setup_crm_integration.install"]

app_icon = "octicon octicon-comment-discussion"
app_color = "#25D366"
app_logo_url = "/assets/whatsapp_inbox/images/logo.png"


# Apps screen
# -----------

add_to_apps_screen = [
    {
        "name": "whatsapp_inbox",
        "logo": "/assets/whatsapp_inbox/images/logo.png",
        "title": "WhatsApp Inbox",
        "route": "/wa-open",
    }
]


# Native route into the existing Frappe Page
# ------------------------------------------

website_redirects = [
    {
        "source": "/wa-open",
        "target": "/app/wa-inbox",
        "redirect_http_status": 302,
    }
]


# Desk assets
# -----------

app_include_css = [
    "/assets/whatsapp_inbox/css/whatsapp_inbox.css",
    "/assets/whatsapp_inbox/css/crm_whatsapp_button.css",
]

app_include_js = [
    "/assets/whatsapp_inbox/js/crm_whatsapp_buttons.js",
]


# Branding
# --------

website_context = {
    "favicon": "/assets/whatsapp_inbox/images/favicon.png",
    "splash_image": "/assets/whatsapp_inbox/images/logo.png",
}
