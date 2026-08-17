import os
from html import escape
from pathlib import Path
from urllib.parse import quote

import frappe
from frappe.utils import get_url
from frappe.utils.data import cint
from markupsafe import Markup

from asc_brochure.utils.pdf import html_to_pdf

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates", "brochures")
PDF_PAGE_LAYOUT_CSS = """
<style>
@page { size: A4; margin: 0; }
/* Fix text squishing for ALL elements */
body, p, td, th, div, span, h1, h2, h3, h4, h5, h6, strong, b, a { line-height: 1.4 !important; }
/* Use padding to bypass the PDF engine's margin collapse bug */
p, h1, h2, h3, h4, h5, h6 { 
    margin-top: 8px !important; 
    margin-bottom: 8px !important; 
    padding-bottom: 4px !important; 
}
/* Specifically target adjacent headings (like FAQ's + the question) to force separation */
h5 + h5, h1 + h2 { 
    padding-top: 12px !important; 
    margin-top: 12px !important; 
}
/* Prevent awkward page gaps and half-cut sections */
table, tr, td, img, .container { page-break-inside: avoid !important; }
.container { min-height: 297mm; }
/* Imported portal templates own their page breaks and dimensions.  Do not
   impose generic table sizing: it changes the original two-column layout. */
.container img { max-width: 100%; height: auto; }
/* Dompdf honoured the legacy colspan="5" widths; WeasyPrint needs this
   explicit rule to preserve the source template's two equal FAQ columns. */
.container > table > tbody > tr > td[colspan="5"] { width: 50% !important; box-sizing: border-box; }
/* The original PDF has a consistent 20px inner frame on the information
   pages. Dompdf honoured the portal's table padding; WeasyPrint does not,
   so apply the equivalent inset directly to those tables. This preserves
   the natural content flow and avoids an artificial blank gap above the
   footer. */
.container > table:not(:first-child) {
  /* A4 is 595.28pt wide; retain a 15pt (20 CSS px) frame per side.
     WeasyPrint does not support calc() in legacy table widths. */
  width: 565.28pt !important;
  margin-right: 15pt;
  margin-left: 15pt;
}
/* Dompdf's table algorithm assigned different intrinsic widths to the AFL
   portal layout. Keep this compatibility adjustment strictly scoped to the
   AFL source template and its supplied reference PDF. */
.brochure-template-afl .container > table:nth-of-type(2) > tbody > tr:first-child > td { height: 78pt; }
.brochure-template-afl .container > table:nth-of-type(3) > tbody > tr:first-child > td { height: 102pt; }
.brochure-template-afl .container > table:nth-of-type(4) > tbody > tr:first-child > td { height: 96pt; }
.brochure-template-afl .container > table:nth-of-type(2) > tbody > tr:nth-child(3) > td[colspan="7"] {
  width: 62% !important;
  box-sizing: border-box;
}
.brochure-template-afl .container > table:nth-of-type(2) > tbody > tr:nth-child(3) > td[colspan="3"] {
  width: 38% !important;
  box-sizing: border-box;
}
</style>
"""


def local_asset_uri(*parts):
	"""Return an on-disk asset URI that WeasyPrint can always embed in the PDF."""
	return (Path(frappe.get_app_path("asc_brochure")) / "public" / Path(*parts)).as_uri()


def template_body_class(template_file):
	"""A stable, safe class for renderer compatibility rules per legacy source."""
	return f"brochure-template-{Path(template_file).stem.replace('_', '-')}"


@frappe.whitelist()
def get_camp_details(camp_id):
	"""Called on Camp field change in the Brochure form. Returns camp + matching timetable content."""
	camp = frappe.get_doc("Camp", camp_id)

	timetable = None
	if camp.suburb and camp.sport and camp.state:
		timetable_name = frappe.db.exists(
			"Timetable Content",
			{"suburb": camp.suburb, "sport": camp.sport, "state": camp.state},
		)
		if timetable_name:
			timetable = frappe.get_doc("Timetable Content", timetable_name).as_dict()

	return {"camp": camp.as_dict(), "timetable": timetable}


@frappe.whitelist()
def get_all_camps():
	"""Return every migrated camp in the shape used by the portal selector."""
	return frappe.get_list(
		"Camp",
		fields=[
			"name",
			"camp_id",
			"camp_name",
			"sport",
			"state",
			"suburb",
			"season",
			"year",
		],
		order_by="year desc, camp_date_start desc, camp_name asc",
		limit_page_length=0,
	)


@frappe.whitelist()
def get_all_talents(sport=None):
	"""Return talent records, optionally limited to one Sport document."""
	filters = {"sport": sport} if sport else None
	return frappe.get_list(
		"Talent",
		filters=filters,
		fields=["name", "talent_name", "sport", "active", "headshot", "bio", "bio_short", "creation", "modified"],
		order_by="talent_name asc",
		limit_page_length=0,
	)


@frappe.whitelist()
def get_all_timetable(suburb=None, sport=None):
	"""Return timetable content with the portal's suburb and sport filters."""
	filters = {}
	if suburb:
		filters["suburb"] = ["like", f"%{suburb.strip()}%"]
	if sport:
		filters["sport"] = sport

	return frappe.get_list(
		"Timetable Content",
		filters=filters,
		fields=[
			"name",
			"suburb",
			"sport",
			"state",
			"sample_day",
			"time_data",
			"camp_abilities",
			"camp_overview",
			"creation",
			"modified",
		],
		order_by="suburb asc, sport asc",
		limit_page_length=0,
	)


@frappe.whitelist()
def save_brochure_and_get_preview(
	camp,
	is_partner=0,
	talent_1=None,
	talent_2=None,
	show_timetable=1,
	show_talents=1,
	show_venue_map=1,
	brochure_name=None,
):
	"""Persist the generator choices and return a stable inline-PDF URL."""
	if not camp:
		frappe.throw(frappe._("Select a Camp before creating a brochure."))

	camp_doc = frappe.get_doc("Camp", camp)
	actual_partner_status = cint(camp_doc.is_partner)
	requested_partner_status = cint(is_partner)
	if actual_partner_status != requested_partner_status:
		instruction = (
			"This is a partner camp. Tick Is Partner to generate its brochure preview."
			if actual_partner_status
			else "This is not a partner camp. Untick Is Partner to generate its brochure preview."
		)
		return {"valid": False, "preview_url": None, "message": instruction}

	sport = frappe.get_doc("Sport", camp_doc.sport) if camp_doc.sport else None
	resolve_template(sport, bool(requested_partner_status))

	if brochure_name:
		doc = frappe.get_doc("Brochure", brochure_name)
		if doc.owner != frappe.session.user and not frappe.has_permission("Brochure", "write", doc):
			frappe.throw(frappe._("You do not have permission to update this brochure."), frappe.PermissionError)
	else:
		existing_name = frappe.db.get_value(
			"Brochure",
			{"camp": camp, "owner": frappe.session.user, "brochure_status": ["in", ["Draft", "Preview"]]},
			"name",
			order_by="modified desc",
		)
		doc = frappe.get_doc("Brochure", existing_name) if existing_name else frappe.new_doc("Brochure")

	doc.update(
		{
			"camp": camp,
			"is_partner": cint(is_partner),
			"talent_1": talent_1 or None,
			"talent_2": talent_2 or None,
			"show_timetable": cint(show_timetable),
			"show_talents": cint(show_talents),
			"show_venue_map": cint(show_venue_map),
			"brochure_status": "Preview",
		}
	)
	if doc.is_new():
		doc.insert()
	else:
		doc.save()

	preview_url = (
		"/api/method/asc_brochure.brochure.api.generate_brochure_pdf"
		f"?brochure_name={quote(doc.name)}&output=preview"
	)
	return {"brochure_name": doc.name, "preview_url": preview_url}


def resolve_template(sport_doc, is_partner):
	"""Resolve only an original portal template; never substitute another design."""
	slug = sport_doc.template_slug if sport_doc else None
	filename = f"partner_{slug}.html" if is_partner and slug else f"{slug}.html" if slug else ""
	if filename and os.path.isfile(os.path.join(TEMPLATE_DIR, filename)):
		return filename

	frappe.throw(
		frappe._(
			"No original ASC {0} brochure template is available for {1}."
		).format("partner" if is_partner else "standard", sport_doc.sport_name if sport_doc else "this camp")
	)


def format_camp_dates(start, end):
	"""Render the legacy portal's ordinal date style as safe HTML."""
	if not start:
		return Markup("")

	def ordinal(day):
		if 10 < day % 100 < 14:
			suffix = "th"
		else:
			suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
		return f"{day}<sup style=\"font-size: 12pt;\">{suffix}</sup>"

	if not end or end == start:
		return Markup(f"{start.strftime('%B')} {ordinal(start.day)}")
	if start.month == end.month and start.year == end.year:
		days = [ordinal(day) for day in range(start.day, end.day + 1)]
		if len(days) == 2:
			joined = " &amp; ".join(days)
		else:
			joined = ", ".join(days[:-1]) + " &amp; " + days[-1]
		return Markup(f"{start.strftime('%B')} {joined}")
	if start.year == end.year:
		return Markup(f"{ordinal(start.day)} {start.strftime('%B')} &amp; {ordinal(end.day)} {end.strftime('%B')}")
	return Markup(
		f"{ordinal(start.day)} {start.strftime('%B')} {start.year} &amp; "
		f"{ordinal(end.day)} {end.strftime('%B')} {end.year}"
	)


def image_url(attach_value):
	if not attach_value:
		return ""
	if attach_value.startswith("http"):
		return attach_value
	if attach_value.startswith("/files/"):
		file_path = Path(frappe.get_site_path("public", attach_value.lstrip("/"))).resolve()
		if file_path.is_file():
			return file_path.as_uri()
	return get_url(attach_value)


def bio_lines(text):
	if not text:
		return []
	return [line.strip() for line in text.replace("\r\n", "\n").split("\n") if line.strip()]


def legacy_sample_day_html(text):
	"""Use the exact line structure and type scale from brochure_preview.php."""
	items = []
	for line in bio_lines(text):
		items.append(
			'<li style="margin-left:15px;"><p style="text-align: justify; font-size: 11pt; '
			f'line-height: 12px;margin-top:5px;margin-bottom:5px;">{escape(line)}</p></li>'
		)
	return Markup("".join(items))


def legacy_time_html(text):
	"""Use the original timetable paragraphs instead of a generic camp-time sentence."""
	lines = bio_lines(text)
	if not lines:
		return Markup("")
	return Markup(
		"".join(
			'<p style="text-align: justify; font-size: 11pt; margin-bottom: 20px; '
			f'line-height: 15px;">{escape(line)}</p>'
			for line in lines
		)
	)


def legacy_talent_history_html(text):
	return Markup(
		"".join(
			'<li><p style="line-height: 14px; font-family: Montserrat-Regular; '
			f'font-size: 10.99pt;">{escape(line)}</p></li>'
			for line in bio_lines(text)
		)
	)


def legacy_previous_talents_html(talent_1, talent_2, is_partner):
	"""Render the portal's one/two-column talent partial without redesigning it."""
	if not talent_1:
		return Markup("")
	columns = "2" if talent_2 else "1"
	partner_suffix = "_partner" if is_partner else ""
	part_path = os.path.join(TEMPLATE_DIR, "parts", f"previous_talent_{columns}_col{partner_suffix}.html")
	with open(part_path, encoding="utf-8") as part_file:
		html = part_file.read()

	def replace_talent(position, talent, short_bio):
		if not talent:
			return
		html_values[f"{{previous_talent_{position}_name}}"] = escape(talent.talent_name or "")
		html_values[f"{{previous_talent_{position}_image}}"] = image_url(talent.headshot)
		html_values[f"{{previous_talent_{position}_history}}"] = str(legacy_talent_history_html(short_bio))

	html_values = {}
	replace_talent("1", talent_1, talent_1.bio_short if talent_2 else talent_1.bio)
	if talent_2:
		replace_talent("2", talent_2, talent_2.bio_short)
	for token, value in html_values.items():
		html = html.replace(token, value)
	return Markup(html)


def build_context(doc):
	camp = frappe.get_doc("Camp", doc.camp)
	sport = frappe.get_doc("Sport", camp.sport) if camp.sport else None
	talent_1 = frappe.get_doc("Talent", doc.talent_1) if doc.talent_1 and doc.show_talents else None
	talent_2 = frappe.get_doc("Talent", doc.talent_2) if doc.talent_2 and doc.show_talents else None
	is_partner = bool(doc.is_partner)

	timetable = None
	if doc.show_timetable and camp.suburb and camp.sport and camp.state:
		timetable_name = frappe.db.exists(
			"Timetable Content",
			{"suburb": camp.suburb, "sport": camp.sport, "state": camp.state},
		)
		if timetable_name:
			timetable = frappe.get_doc("Timetable Content", timetable_name)

	# --- Sport content from timetable (Frappe DB) ---
	sport_overview = (timetable.camp_overview if timetable and timetable.camp_overview else "") or ""
	sport_abilities = (timetable.camp_abilities if timetable and timetable.camp_abilities else "") or ""
	sport_name = (sport.sport_key if sport and sport.sport_key else camp.sport) or "Sport"
	sport_inspired = (
		f"At each camp (subject to availability) we invite an elite {sport_name} "
		f"player or coach to inspire your kids, share important milestones from their "
		f"sporting journey, answer questions and, if time permits, run light drills. "
		f"This is a unique opportunity for your child to meet and spend up close and "
		f"personal time with their sporting heroes."
	)

	# --- Images: use sport images from Sport DocType if available, else defaults ---
	cover_img = image_url(sport.banner_image) if sport and getattr(sport, "banner_image", None) else \
		local_asset_uri("images", "brochures", "banner-1.jpg")
	group_img = image_url(sport.campus_image) if sport and getattr(sport, "campus_image", None) else \
		local_asset_uri("images", "brochures", "campus-banner.jpg")
	action_img = image_url(sport.about_image) if sport and getattr(sport, "about_image", None) else \
		local_asset_uri("images", "brochures", "about-banner.png")

	context = {
		"camp": camp,
		"sport": sport,
		"talent_1": talent_1,
		"talent_2": talent_2,
		"timetable": timetable,
		"doc": doc,
		"is_partner": is_partner,
		"show_talents": bool(doc.show_talents) and bool(talent_1 or talent_2),
		"show_timetable": bool(doc.show_timetable) and bool(timetable),
		"show_venue_map": bool(doc.show_venue_map) and bool(camp.venue_address),
		"site_url": get_url(),
		"brochure_images_dir": local_asset_uri("images", "brochures"),
		"brochure_fonts_dir": local_asset_uri("fonts", "montserrat"),
		# The legacy templates contain this optional placeholder on a few variants.
		# Keeping it empty is faithful to the PHP renderer, which never populated it.
		"information_image_url": "",
		"camp_dates_formatted": format_camp_dates(camp.camp_date_start, camp.camp_date_end),
		"camp_dates_html": format_camp_dates(camp.camp_date_start, camp.camp_date_end),
		"sport_display_name": sport_name,
		"venue_address_html": Markup("<br>".join(escape(line) for line in bio_lines(camp.venue_address))),
		"sample_day_lines": bio_lines(timetable.sample_day) if timetable else [],
		"time_data_lines": bio_lines(timetable.time_data) if timetable else [],
		"sample_day_html": legacy_sample_day_html(timetable.sample_day) if timetable else Markup(""),
		"time_html": legacy_time_html(timetable.time_data) if timetable else Markup(""),
		# New context variables for master templates
		"sport_overview": sport_overview,
		"sport_abilities": sport_abilities,
		"sport_inspired": sport_inspired,
		"cover_image_url": cover_img,
		"group_image_url": group_img,
		"action_image_url": action_img,
		# Reviews — empty by default, filled from timetable if available
		"review_1_name": "",
		"review_1_text": "",
		"review_2_name": "",
		"review_2_text": "",
		"review_3_name": "",
		"review_3_text": "",
	}

	context["previous_talents_html"] = legacy_previous_talents_html(talent_1, talent_2, is_partner)

	return context


@frappe.whitelist()
def generate_brochure_pdf(brochure_name, output="preview"):
	"""Renders the master template and streams a PDF (preview inline or download)."""
	doc = frappe.get_doc("Brochure", brochure_name)
	if not doc.camp:
		frappe.throw(frappe._("Select a Camp before generating a brochure."))

	camp = frappe.get_doc("Camp", doc.camp)
	sport = frappe.get_doc("Sport", camp.sport) if camp.sport else None

	template_file = resolve_template(sport, bool(doc.is_partner))
	context = build_context(doc)

	html = frappe.get_template(f"asc_brochure/templates/brochures/{template_file}").render(context)
	html = html.replace("<body", f'<body class="{template_body_class(template_file)}"', 1)
	html = html.replace("</head>", f"{PDF_PAGE_LAYOUT_CSS}</head>", 1)

	pdf = html_to_pdf(html, base_url=get_url())

	status = "Generated" if output == "download" else "Preview"
	updates = {"brochure_status": status}
	if output == "download":
		file_doc = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"brochure_{camp.suburb}_{camp.sport}.pdf",
				"attached_to_doctype": "Brochure",
				"attached_to_name": doc.name,
				"content": pdf,
				"is_private": 0,
			}
		)
		file_doc.insert(ignore_permissions=True)
		updates["generated_pdf"] = file_doc.file_url

	frappe.db.commit()
	try:
		frappe.db.set_value("Brochure", doc.name, updates, update_modified=False)
		frappe.db.commit()
	except frappe.QueryDeadlockError:
		frappe.db.rollback()

	frappe.response.filename = f"brochure_{camp.suburb}_{camp.sport}.pdf"
	frappe.response.filecontent = pdf
	frappe.response.type = "download" if output == "download" else "pdf"
