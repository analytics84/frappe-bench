from frappe.model.document import Document


class Talent(Document):
	# begin: auto-generated types
	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		active: DF.Check
		bio: DF.Text | None
		bio_short: DF.Text | None
		headshot: DF.AttachImage | None
		sport: DF.Link | None
		talent_name: DF.Data
	# end: auto-generated types
