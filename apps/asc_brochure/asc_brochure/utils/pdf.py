from weasyprint import HTML


def html_to_pdf(html: str, base_url: str | None = None) -> bytes:
	"""Render HTML to PDF bytes using WeasyPrint.

	Frappe's built-in frappe.utils.pdf.get_pdf() shells out to wkhtmltopdf,
	which is no longer available via Homebrew. WeasyPrint is a pure-Python
	(with Cairo/Pango) alternative that needs no external binary.
	"""
	return HTML(string=html, base_url=base_url).write_pdf()
