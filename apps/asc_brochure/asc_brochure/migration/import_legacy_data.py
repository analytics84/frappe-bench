"""One-time import from the legacy ASC portal's MySQL dump.

Run with:
    bench execute asc_brochure.migration.import_legacy_data.run

Reads directly from the mysqldump .sql file (see sql_dump_reader.py) rather
than restoring into a scratch MariaDB database, since only the Frappe site's
own scoped DB user is available in this environment, not MariaDB root.

Imports (in dependency order): Sport (seeded + on-the-fly), Talent,
Timetable Content, Camp. Camps are filtered to `min_year` and later by
default per the agreed migration scope (recent seasons, not full history
back to 2018) - pass a lower min_year to backfill more later.
"""

import json
import os

import frappe

from asc_brochure.migration.sql_dump_reader import read_tables

DEFAULT_DUMP_PATH = "/Users/himanshujoshi/Downloads/both-databases-sql-backup/asc_datastudio_reportingnew.sql"
LEGACY_TALENT_IMAGES_DIR = "/Users/himanshujoshi/Downloads/backup/portal/images/talents"
TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates", "brochures")
DEFAULT_MIN_YEAR = 2024
STATES = {"ACT", "NSW", "QLD", "SA", "VIC", "WA", "TAS"}

BROCHURE_TALENTS_COLS = [
	"rec_id",
	"talent_name",
	"talent_sports",
	"talent_image",
	"talent_description",
	"talent_description_short",
	"created_at",
	"modified_at",
]
IS_PARTNER_SAMPLE_DATA_COLS = [
	"id",
	"suburb",
	"sports",
	"state",
	"sample_day",
	"time_data",
	"camps_abilities",
	"asc_overview",
]
ZOHO_CAMPS_COLS = [
	"rec_id",
	"camp_id",
	"venue_booked_id",
	"partner_booked_id",
	"camp_name",
	"camp_group",
	"camp_sku",
	"season",
	"year",
	"sports",
	"business_arm",
	"camp_start_date",
	"camp_end_date",
	"booking_start_date",
	"booking_end_date",
	"earlybird_start_date",
	"earlybird_end_date",
	"is_partner",
	"partner_name",
	"capacity",
	"camp_suburb",
	"camp_city",
	"camp_state",
	"camp_country",
	"camp_postcode",
	"flag_complete",
	"raw_data",
	"created_at",
	"modified_at",
]
ZOHO_VENUES_BOOKED_COLS = [
	"rec_id",
	"venues_booked_id",
	"venue_id",
	"venues_booked_name",
	"venue_name",
	"season",
	"year",
	"commencement_date",
	"end_date",
	"milestone",
	"status",
	"business_arm",
	"is_partner",
	"no_of_camps",
	"cost_type",
	"total_cost_ex_gst",
	"total_cost_inc_gst",
	"venue_suburb",
	"venue_state",
	"venue_city",
	"venue_postcode",
	"flag_complete",
	"raw_data",
	"created_at",
	"modified_at",
]

# key -> display name, from the legacy include/common.php getSports() array
LEGACY_SPORTS = {
	"AFL": "AFL Football",
	"Athletics": "Athletics",
	"AFLW": "AFLW Football",
	"Soccer": "Soccer",
	"Hockey": "Hockey",
	"Cricket": "Cricket",
	"Golf": "Golf",
	"Tennis": "Tennis",
	"Pickleball": "Pickleball",
	"Rugby Union": "Rugby Union",
	"Netball": "Netball",
	"Bike & Kayak": "Bike & Kayak",
	"Partner Soccer": "Partner Soccer",
	"Parkour": "Parkour",
	"Basketball": "Basketball",
	"Baseball": "Baseball",
	"Rock Climbing": "Rock Climbing",
	"Horse Riding": "Horse Riding",
	"Futsal": "Futsal",
	"Dance": "Dance",
	"Badminton": "Badminton",
	"Ice Skating": "Ice Skating",
	"Rowing": "Rowing",
	"Speed & Agility": "Speed & Agility",
	"Gymnastics & Trampolining": "Gymnastics & Trampolining",
	"Table Tennis": "Table Tennis",
	"Sailing": "Sailing",
	"Ten Pin Bowling": "Ten Pin Bowling",
	"Volleyball": "Volleyball",
	"Karate": "Karate",
	"Esports": "Esports",
	"Rugby League": "Rugby League",
	"Rock Climbing & Indoor Surfing": "Rock Climbing & Indoor Surfing",
	"Lawn Bowls": "Lawn Bowls",
	"Touch Football": "Touch Football",
}


def run(dump_path=DEFAULT_DUMP_PATH, min_year=DEFAULT_MIN_YEAR):
	if not os.path.isfile(dump_path):
		frappe.throw(f"Legacy dump not found at {dump_path}")

	rows = {
		"brochure_talents": [],
		"is_partner_sample_data": [],
		"zoho_camps": [],
		"zoho_venues_booked": [],
	}
	for table, fields in read_tables(dump_path, rows.keys()):
		rows[table].append(fields)

	stats = {}
	seed_sports()
	stats["talents"] = import_talents(rows["brochure_talents"])
	stats["timetable_content"] = import_timetable_content(rows["is_partner_sample_data"])
	venues_by_id = index_venues(rows["zoho_venues_booked"])
	stats["camps"] = import_camps(rows["zoho_camps"], venues_by_id, min_year)

	frappe.db.commit()
	print("ASC Brochure legacy import complete:", stats)


def slugify_sport_key(key):
	slug = key.strip().lower().replace(" ", "_")
	return "afl" if slug == "aflw" else slug


def template_exists(filename):
	return os.path.isfile(os.path.join(TEMPLATES_DIR, filename))


def get_or_create_sport(display_name, key=None):
	if not display_name:
		return None
	display_name = display_name.strip()
	if not display_name:
		return None

	existing = frappe.db.exists("Sport", {"sport_name": display_name})
	if existing:
		return existing

	key = key or display_name
	slug = slugify_sport_key(key)
	doc = frappe.get_doc(
		{
			"doctype": "Sport",
			"sport_name": display_name,
			"sport_key": key,
			"template_slug": slug,
			"has_standard_template": 1 if template_exists(f"{slug}.html") else 0,
			"has_partner_template": 1 if template_exists(f"partner_{slug}.html") else 0,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def resolve_sport(raw_sports_text):
	if not raw_sports_text:
		return None
	text = raw_sports_text.strip()
	if not text:
		return None
	if "AFL" in text.upper():
		return get_or_create_sport(LEGACY_SPORTS["AFL"], "AFL")
	return get_or_create_sport(text)


def seed_sports():
	for key, display_name in LEGACY_SPORTS.items():
		get_or_create_sport(display_name, key)


def import_talents(talent_rows):
	created = 0
	for fields in talent_rows:
		row = dict(zip(BROCHURE_TALENTS_COLS, fields))
		talent_name = (row.get("talent_name") or "").strip()
		if not talent_name:
			continue
		if frappe.db.exists("Talent", {"talent_name": talent_name}):
			continue

		doc = frappe.get_doc(
			{
				"doctype": "Talent",
				"talent_name": talent_name,
				"sport": resolve_sport(row.get("talent_sports")),
				"bio": row.get("talent_description") or "",
				"bio_short": row.get("talent_description_short") or "",
				"active": 1,
			}
		)
		doc.insert(ignore_permissions=True)
		attach_headshot(doc, row.get("talent_image"))
		created += 1
	return created


def attach_headshot(doc, filename):
	if not filename:
		return
	path = os.path.join(LEGACY_TALENT_IMAGES_DIR, filename)
	if not os.path.isfile(path):
		return
	with open(path, "rb") as f:
		content = f.read()
	file_doc = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": filename,
			"attached_to_doctype": "Talent",
			"attached_to_name": doc.name,
			"content": content,
			"is_private": 0,
		}
	)
	file_doc.insert(ignore_permissions=True)
	frappe.db.set_value("Talent", doc.name, "headshot", file_doc.file_url)


def import_timetable_content(sample_data_rows):
	created = 0
	for fields in sample_data_rows:
		row = dict(zip(IS_PARTNER_SAMPLE_DATA_COLS, fields))
		suburb = (row.get("suburb") or "").strip()
		state = (row.get("state") or "").strip().upper()
		sports_text = (row.get("sports") or "").strip()
		if not suburb or not sports_text or state not in STATES:
			continue

		sport = resolve_sport(sports_text)
		if not sport:
			continue

		name = f"{suburb}-{sport}-{state}"
		if frappe.db.exists("Timetable Content", name):
			continue

		doc = frappe.get_doc(
			{
				"doctype": "Timetable Content",
				"suburb": suburb,
				"state": state,
				"sport": sport,
				"camp_overview": row.get("asc_overview") or "",
				"camp_abilities": row.get("camps_abilities") or "",
				"sample_day": row.get("sample_day") or "",
				"time_data": row.get("time_data") or "",
			}
		)
		doc.insert(ignore_permissions=True)
		created += 1
	return created


def index_venues(venue_rows):
	venues = {}
	for fields in venue_rows:
		row = dict(zip(ZOHO_VENUES_BOOKED_COLS, fields))
		venues_booked_id = row.get("venues_booked_id")
		if venues_booked_id:
			venues[venues_booked_id] = row
	return venues


def build_venue_address(venue_row):
	if not venue_row:
		return ""
	raw_data = venue_row.get("raw_data")
	address_lines = []
	if raw_data:
		try:
			data = json.loads(raw_data)
		except (TypeError, ValueError):
			data = {}
		street = (data.get("Street_P_O_Box") or "").strip()
		street2 = (data.get("D_Street_2_A") or "").strip()
		address_lines = [line for line in (street, street2) if line]
	suburb = (venue_row.get("venue_suburb") or "").strip()
	if suburb:
		address_lines.append(suburb)
	return "\n".join(address_lines)


def import_camps(camp_rows, venues_by_id, min_year):
	created = 0
	for fields in camp_rows:
		row = dict(zip(ZOHO_CAMPS_COLS, fields))

		try:
			year = int(row.get("year") or 0)
		except ValueError:
			continue
		if year < min_year:
			continue

		camp_id = (row.get("camp_id") or "").strip()
		if not camp_id or frappe.db.exists("Camp", {"camp_id": camp_id}):
			continue

		suburb = (row.get("camp_suburb") or "").split(",")[0].strip()
		state = (row.get("camp_state") or "").strip().upper()
		if state not in STATES:
			state = ""
		season = (row.get("season") or "").strip()
		if season not in {"Autumn", "Winter", "Spring", "Summer"}:
			season = ""

		venue_row = venues_by_id.get(row.get("venue_booked_id"))
		venue_name = venue_row.get("venue_name") if venue_row else ""
		venue_address = build_venue_address(venue_row)

		doc = frappe.get_doc(
			{
				"doctype": "Camp",
				"camp_id": camp_id,
				"camp_name": row.get("camp_name") or camp_id,
				"camp_group": row.get("camp_group") or "",
				"sport": resolve_sport(row.get("sports")),
				"state": state,
				"suburb": suburb,
				"season": season,
				"year": year,
				"camp_date_start": row.get("camp_start_date") or None,
				"camp_date_end": row.get("camp_end_date") or None,
				"is_partner": 1 if row.get("is_partner") in ("1", 1, True) else 0,
				"venue_name": venue_name,
				"venue_address": venue_address,
				"zoho_camp_id": camp_id,
			}
		)
		doc.insert(ignore_permissions=True)
		created += 1
	return created
