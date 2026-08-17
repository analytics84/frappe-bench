import frappe
from frappe.model.document import Document


class Brochure(Document):
	# begin: auto-generated types
	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		brochure_status: DF.Literal["Draft", "Preview", "Generated"]
		camp: DF.Link
		camp_date_end: DF.Date | None
		camp_date_start: DF.Date | None
		camp_type: DF.Data | None
		generated_pdf: DF.Attach | None
		is_partner: DF.Check
		season: DF.Data | None
		show_talents: DF.Check
		show_timetable: DF.Check
		show_venue_map: DF.Check
		sport: DF.Link | None
		state: DF.Data | None
		suburb: DF.Data | None
		talent_1: DF.Link | None
		talent_2: DF.Link | None
		venue_address: DF.SmallText | None
		venue_name: DF.Data | None
		year: DF.Int | None
	# end: auto-generated types

	def validate(self):
		if self.camp:
			self.sync_camp_fields()

	def sync_camp_fields(self):
		camp = frappe.get_doc("Camp", self.camp)
		self.state = camp.state
		self.suburb = camp.suburb
		self.sport = camp.sport
		self.venue_name = camp.venue_name
		self.venue_address = camp.venue_address
		self.camp_date_start = camp.camp_date_start
		self.camp_date_end = camp.camp_date_end
		self.season = camp.season
		self.year = camp.year
		self.camp_type = camp.camp_type
		if self.is_new():
			self.is_partner = camp.is_partner
