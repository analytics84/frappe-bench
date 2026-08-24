app_name = "meridian_academies"
app_title = "Meridian Academies"
app_publisher = "Optiblack"
app_description = "CRM for Academies built on Frappe CRM"
app_email = "analytics@optiblack.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "meridian_academies",
# 		"logo": "/assets/meridian_academies/logo.png",
# 		"title": "Meridian Academies",
# 		"route": "/meridian_academies",
# 		"has_permission": "meridian_academies.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/meridian_academies/css/meridian_academies.css"
# app_include_js = "/assets/meridian_academies/js/meridian_academies.js"

# include js, css files in header of web template
# web_include_css = "/assets/meridian_academies/css/meridian_academies.css"
# web_include_js = "/assets/meridian_academies/js/meridian_academies.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "meridian_academies/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "meridian_academies/public/icons.svg"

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

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "meridian_academies.utils.jinja_methods",
# 	"filters": "meridian_academies.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "meridian_academies.install.before_install"
# after_install = "meridian_academies.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "meridian_academies.uninstall.before_uninstall"
# after_uninstall = "meridian_academies.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "meridian_academies.utils.before_app_install"
# after_app_install = "meridian_academies.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "meridian_academies.utils.before_app_uninstall"
# after_app_uninstall = "meridian_academies.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "meridian_academies.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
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
# 		"meridian_academies.tasks.all"
# 	],
# 	"daily": [
# 		"meridian_academies.tasks.daily"
# 	],
# 	"hourly": [
# 		"meridian_academies.tasks.hourly"
# 	],
# 	"weekly": [
# 		"meridian_academies.tasks.weekly"
# 	],
# 	"monthly": [
# 		"meridian_academies.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "meridian_academies.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "meridian_academies.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "meridian_academies.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["meridian_academies.utils.before_request"]
# after_request = ["meridian_academies.utils.after_request"]

# Job Events
# ----------
# before_job = ["meridian_academies.utils.before_job"]
# after_job = ["meridian_academies.utils.after_job"]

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
# 	"meridian_academies.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

