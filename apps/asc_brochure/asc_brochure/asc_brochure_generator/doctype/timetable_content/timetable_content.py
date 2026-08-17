from frappe.model.document import Document


class TimetableContent(Document):
	# begin: auto-generated types
	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		camp_abilities: DF.Text | None
		camp_overview: DF.Text | None
		sample_day: DF.Text | None
		sport: DF.Link
		state: DF.Literal["ACT", "NSW", "QLD", "SA", "VIC", "WA", "TAS"]
		suburb: DF.Data
		time_data: DF.Text | None
	# end: auto-generated types
