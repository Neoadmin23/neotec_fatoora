"""Living alongside a Phase 1 VAT app (QR only, nothing sent to ZATCA).

Such an app is harmless to the e-invoice but has two side effects on Sales Invoices:
  1. it refuses to save a new invoice when its own Arabic company name field is empty;
  2. it attaches its own Phase 1 QR image to the invoice's `qr_code` field, which its print
     formats show. A Phase 1 QR is not valid once the company is on Phase 2.

So, when such an app is installed:
  - our Arabic company name is copied into its field when that field is empty;
  - once ZATCA has the invoice, our Phase 2 QR replaces its image in `qr_code`, so whichever
    print format is used shows the valid QR.
Nothing of the other app is changed beyond those two fields, and nothing happens when it is
not installed.
"""

import base64

import frappe
from frappe.utils import cint

PHASE1_APPS = ("ksa_vat",)
OTHER_AR_NAME = "company_name_in_arabic"
OTHER_QR_FIELD = "qr_code"
QR_FILE_PREFIX = "zatca-qr-"


def phase1_app_installed() -> bool:
	return bool(set(PHASE1_APPS) & set(frappe.get_installed_apps()))


def copy_arabic_name(company: str) -> bool:
	"""Fill the other app's Arabic company name from ours when it is empty."""
	meta = frappe.get_meta("Company")
	if not (meta.has_field(OTHER_AR_NAME) and meta.has_field("company_name_ar")):
		return False
	other, ours = frappe.db.get_value("Company", company, [OTHER_AR_NAME, "company_name_ar"]) or (None, None)
	if other or not ours:
		return False
	frappe.db.set_value("Company", company, OTHER_AR_NAME, ours, update_modified=False)
	if hasattr(frappe, "clear_document_cache"):
		frappe.clear_document_cache("Company", company)
	return True


def before_insert(doc, method=None):
	"""Sales Invoice: make sure the other app will not refuse the new invoice."""
	if doc.get("company") and phase1_app_installed():
		copy_arabic_name(doc.company)


def company_validate(doc, method=None):
	if doc.get("company_name_ar") and doc.meta.has_field(OTHER_AR_NAME) and not doc.get(OTHER_AR_NAME):
		doc.set(OTHER_AR_NAME, doc.company_name_ar)


def qr_png(qr_b64: str) -> bytes | None:
	from .utils import qr_image

	uri = qr_image(qr_b64)
	return base64.b64decode(uri.split(",", 1)[1]) if uri else None


def put_qr(doctype: str, name: str, qr_b64: str | None) -> bool:
	"""Show our QR in the other app's QR field: attach it as an image and point the field at it.
	The other app's own Phase 1 image on that invoice is removed."""
	if not qr_b64 or doctype != "Sales Invoice" or not phase1_app_installed():
		return False
	field = frappe.get_meta(doctype).get_field(OTHER_QR_FIELD)
	if not field or field.fieldtype not in ("Attach Image", "Attach"):
		return False
	png = qr_png(qr_b64)
	if not png:
		return False
	old = frappe.db.get_value(doctype, name, OTHER_QR_FIELD)
	f = frappe.get_doc({"doctype": "File", "file_name": f"{QR_FILE_PREFIX}{name}.png", "content": png, "is_private": 0,
		"attached_to_doctype": doctype, "attached_to_name": name, "attached_to_field": OTHER_QR_FIELD})
	f.flags.ignore_permissions = True
	f.insert()
	frappe.db.set_value(doctype, name, OTHER_QR_FIELD, f.file_url, update_modified=False)
	if old and old != f.file_url:
		for fname in frappe.get_all("File", filters={"file_url": old, "attached_to_doctype": doctype, "attached_to_name": name}, pluck="name"):
			frappe.delete_doc("File", fname, ignore_permissions=True, force=True)
	return True


def safe_put_qr(doctype, name, qr_b64):
	"""Never let the QR copy disturb the ZATCA result."""
	try:
		return put_qr(doctype, name, qr_b64)
	except Exception:
		frappe.log_error(title=f"ZATCA QR not copied to {doctype} {name}")
		return False


def sync_all(limit: int = 500) -> dict:
	"""One-off: Arabic names for every company, and our QR on accepted invoices that still show
	the other app's image."""
	out = {"companies": 0, "invoices": 0}
	if not phase1_app_installed():
		return out
	for c in frappe.get_all("Company", pluck="name"):
		out["companies"] += int(copy_arabic_name(c))
	if frappe.get_meta("Sales Invoice").has_field(OTHER_QR_FIELD):
		rows = frappe.get_all("Sales Invoice", filters={"docstatus": 1, "fatoora_qr": ["is", "set"]},
			fields=["name", "fatoora_qr", OTHER_QR_FIELD], order_by="posting_date desc", limit=cint(limit))
		for r in rows:
			if QR_FILE_PREFIX not in (r.get(OTHER_QR_FIELD) or ""):
				out["invoices"] += int(safe_put_qr("Sales Invoice", r.name, r.fatoora_qr))
	return out


@frappe.whitelist()
def run_sync() -> dict:
	frappe.only_for(("System Manager", "Fatoora Manager"))
	return sync_all()
