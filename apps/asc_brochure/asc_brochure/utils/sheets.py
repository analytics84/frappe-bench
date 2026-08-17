"""Google Sheets read-only connector, scaffolded but not live-tested.

No Google service-account credentials were available while building this
app. Set one up (see README.md for the tab-to-DocType mapping this expects),
drop the JSON key at sites/<site>/private/files/gcp_service_account.json,
and share the target sheet with the service account's email before use.
"""

import frappe
import gspread
from google.oauth2.service_account import Credentials

SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
CREDENTIALS_FILENAME = "gcp_service_account.json"


def _get_client():
	credentials_path = frappe.get_site_path("private", "files", CREDENTIALS_FILENAME)
	creds = Credentials.from_service_account_file(credentials_path, scopes=SCOPES)
	return gspread.authorize(creds)


def get_sheet_data(sheet_url, tab_name):
	"""Returns a list of dicts, one per row, keyed by the sheet's header row."""
	client = _get_client()
	worksheet = client.open_by_url(sheet_url).worksheet(tab_name)
	return worksheet.get_all_records()


@frappe.whitelist()
def sync_talent_bios(sheet_url, tab_name="Talents"):
	"""Update existing Talent bios from a manually-maintained sheet.

	Expects columns: talent_name, bio, bio_short - matched against Talent.talent_name.
	Only updates talents that already exist; it does not create new ones.
	"""
	updated, skipped = 0, 0
	for row in get_sheet_data(sheet_url, tab_name):
		talent_name = (row.get("talent_name") or "").strip()
		talent = frappe.db.exists("Talent", {"talent_name": talent_name}) if talent_name else None
		if not talent:
			skipped += 1
			continue

		if row.get("bio"):
			frappe.db.set_value("Talent", talent, "bio", row["bio"])
		if row.get("bio_short"):
			frappe.db.set_value("Talent", talent, "bio_short", row["bio_short"])
		updated += 1

	frappe.db.commit()
	return {"updated": updated, "skipped": skipped}
