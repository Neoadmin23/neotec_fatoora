"""PDF/A-3 invoice with the ZATCA XML embedded (cleared XML for B2B, signed XML otherwise)."""

import frappe
from frappe import _

from .zatca.pdfa3 import embed_xml


DEFAULT_FORMATS = {"Sales Invoice": "Fatoora Tax Invoice", "POS Invoice": "Fatoora Tax Invoice", "Purchase Invoice": "Fatoora Self-Billed Invoice"}


def default_format(doctype: str) -> str | None:
	fmt = DEFAULT_FORMATS.get(doctype)
	if fmt and frappe.db.exists("Print Format", fmt):
		return fmt
	return frappe.get_meta(doctype).default_print_format or None


def build(doctype: str, name: str, print_format: str | None = None, letterhead: str | None = None, language: str | None = None,
		no_letterhead: int = 0) -> bytes:
	doc = frappe.get_doc(doctype, name)
	if not doc.get("fatoora_invoice"):
		frappe.throw(_("No ZATCA record for this invoice"))
	fi = frappe.get_doc("Fatoora Invoice", doc.fatoora_invoice)
	from .xml_store import any_xml

	xml = (any_xml(fi) or "").encode("utf-8")
	if not xml:
		frappe.throw(_("This invoice has no ZATCA XML yet"))
	fmt = print_format or default_format(doctype)
	if fmt and not frappe.db.exists("Print Format", fmt):
		frappe.throw(_("Print Format {0} not found").format(fmt))
	old_lang = frappe.local.lang
	try:
		if language:
			frappe.local.lang = language
		pdf = frappe.get_print(doctype, name, print_format=fmt, as_pdf=True, letterhead=letterhead or None, no_letterhead=int(no_letterhead or 0))
		title = f"{_('Tax Invoice')} {name}"
	finally:
		frappe.local.lang = old_lang
	return embed_xml(pdf, xml, f"{name}.xml", title)


def save_attachment(doctype: str, name: str, content: bytes) -> str:
	fname = f"{name}-zatca.pdf"
	for f in frappe.get_all("File", filters={"attached_to_doctype": doctype, "attached_to_name": name, "file_name": fname}, pluck="name"):
		frappe.delete_doc("File", f, ignore_permissions=True)
	f = frappe.get_doc({"doctype": "File", "file_name": fname, "attached_to_doctype": doctype, "attached_to_name": name,
		"is_private": 1, "content": content}).insert(ignore_permissions=True)
	return f.file_url


@frappe.whitelist()
def options(doctype: str, name: str) -> dict:
	"""Defaults for the Print PDF/A-3 dialog."""
	frappe.has_permission(doctype, "read", name, throw=True)
	company = frappe.db.get_value(doctype, name, "company")
	letterhead = frappe.db.get_value(doctype, name, "letter_head") if frappe.get_meta(doctype).has_field("letter_head") else None
	letterhead = letterhead or frappe.db.get_value("Letter Head", {"is_default": 1, "disabled": 0}, "name")
	if not letterhead and company:
		letterhead = frappe.db.get_value("Company", company, "default_letter_head") if frappe.get_meta("Company").has_field("default_letter_head") else None
	return {"print_format": default_format(doctype), "letterhead": letterhead, "language": frappe.local.lang or "en"}


@frappe.whitelist()
def make(doctype: str, name: str, print_format: str | None = None, letterhead: str | None = None, language: str | None = None,
		no_letterhead: int = 0, attach_file: int = 1) -> dict:
	"""Print PDF/A-3 dialog: build the PDF with the ZATCA XML embedded, attach it when asked, and return where to get it."""
	frappe.has_permission(doctype, "read", name, throw=True)
	content = build(doctype, name, print_format, letterhead, language, no_letterhead)
	if int(attach_file or 0) and frappe.has_permission(doctype, "write", name):
		return {"file_url": save_attachment(doctype, name, content)}
	key = frappe.generate_hash(length=16)
	frappe.cache().set_value(f"nf_pdfa3:{key}", content, expires_in_sec=300)
	from urllib.parse import urlencode

	return {"download": "/api/method/neotec_fatoora.fatoora.pdf.fetch?" + urlencode({"doctype": doctype, "name": name, "key": key})}


@frappe.whitelist()
def fetch(doctype: str, name: str, key: str):
	frappe.has_permission(doctype, "read", name, throw=True)
	content = frappe.cache().get_value(f"nf_pdfa3:{key}")
	if not content:
		frappe.throw(_("This download has expired. Generate the PDF/A-3 again."))
	frappe.local.response.filename = f"{name}-zatca.pdf"
	frappe.local.response.filecontent = content
	frappe.local.response.type = "download"


def attach(doctype: str, name: str):
	"""Background: save the PDF/A-3 as a private attachment on the invoice."""
	try:
		content = build(doctype, name)
		save_attachment(doctype, name, content)
	except Exception:
		frappe.log_error(title=f"PDF/A-3 generation failed for {name}")


@frappe.whitelist()
def download(doctype: str, name: str):
	frappe.has_permission(doctype, "read", name, throw=True)
	frappe.local.response.filename = f"{name}-zatca.pdf"
	frappe.local.response.filecontent = build(doctype, name)
	frappe.local.response.type = "download"
