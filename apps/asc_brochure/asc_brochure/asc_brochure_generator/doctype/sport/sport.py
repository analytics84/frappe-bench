from frappe.model.document import Document


class Sport(Document):
	# begin: auto-generated types
	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		color_hex: DF.Data | None
		has_partner_template: DF.Check
		has_standard_template: DF.Check
		icon: DF.Data | None
		sport_key: DF.Data | None
		sport_name: DF.Data
		template_slug: DF.Data
	# end: auto-generated types

	def validate(self):
		if not self.template_slug:
			self.template_slug = self.sport_name.strip().lower().replace(" ", "_")
