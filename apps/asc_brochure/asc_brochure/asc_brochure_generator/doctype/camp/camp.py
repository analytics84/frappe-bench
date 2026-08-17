from frappe.model.document import Document
from frappe.model.naming import append_number_if_name_exists


class Camp(Document):
	# begin: auto-generated types
	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		camp_date_end: DF.Date | None
		camp_date_start: DF.Date | None
		camp_group: DF.Data | None
		camp_id: DF.Data
		camp_name: DF.Data
		camp_type: DF.Literal["asc", "partner"]
		is_partner: DF.Check
		season: DF.Literal["Autumn", "Winter", "Spring", "Summer"]
		sport: DF.Link | None
		state: DF.Literal["ACT", "NSW", "QLD", "SA", "VIC", "WA", "TAS"]
		suburb: DF.Data | None
		venue_address: DF.SmallText | None
		venue_name: DF.Data | None
		year: DF.Int
		zoho_camp_id: DF.Data | None
	# end: auto-generated types

	def autoname(self):
		# camp_name isn't unique on its own (~1,956 imported camps include
		# plenty of exact duplicates - same program name, different week) -
		# append_number_if_name_exists disambiguates with a "-1", "-2" suffix
		# only when needed, instead of falling back to the raw camp_id.
		self.name = append_number_if_name_exists("Camp", self.camp_name)

	def validate(self):
		self.camp_type = "partner" if self.is_partner else "asc"
