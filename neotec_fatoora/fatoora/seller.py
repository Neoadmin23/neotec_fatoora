"""Seller details, entered once.

The seller sent to ZATCA comes from the Company (name, Arabic name, Tax ID, CR number) and the
Company's address (street, building no, additional no, district, city, postal code). A Fatoora
Device only overrides what it fills itself, for a branch registered at another address. Nothing
is copied, so a correction on the Company reaches every device at once.
"""

import frappe
from frappe import _

PLACEHOLDERS = {"", "-", "0000", "00000", "0000000000"}

# device field -> label, where it comes from on the Company side
FIELDS = {
	"seller_name": ("Seller legal name", "Company > Company Name"),
	"seller_name_ar": ("Seller legal name (Arabic)", "Company > Company Name (Arabic)"),
	"vat_number": ("VAT number", "Company > Tax ID"),
	"crn": ("CR number", "Company > CR Number"),
	"street": ("Street", "Company address > Address Line 1"),
	"building_no": ("Building no", "Company address > Building No (ZATCA)"),
	"additional_no": ("Additional no", "Company address > Additional No (ZATCA)"),
	"district": ("District", "Company address > District (ZATCA)"),
	"city": ("City", "Company address > City"),
	"postal_code": ("Postal code", "Company address > Postal Code"),
}
REQUIRED = ("seller_name", "vat_number", "crn", "street", "building_no", "additional_no", "district", "city", "postal_code")


def _blank(v) -> bool:
	return str(v or "").strip() in PLACEHOLDERS


def company_address(company: str) -> str | None:
	"""The company's own address: marked as company address and primary first."""
	rows = frappe.db.sql(
		"""select a.name from `tabAddress` a join `tabDynamic Link` l on l.parent = a.name and l.parenttype = 'Address'
		where l.link_doctype = 'Company' and l.link_name = %s and ifnull(a.disabled, 0) = 0
		order by ifnull(a.is_your_company_address, 0) desc, ifnull(a.is_primary_address, 0) desc, a.modified desc limit 1""",
		company,
	)
	return rows[0][0] if rows else None


def from_company(company: str) -> dict:
	c = frappe.get_cached_doc("Company", company)
	out = {"seller_name": c.company_name, "seller_name_ar": c.get("company_name_ar"), "vat_number": c.get("tax_id"),
		"crn": c.get("cr_number"), "cr_expiry": c.get("cr_expiry"), "address": None}
	addr = company_address(company)
	if addr:
		a = frappe.get_cached_doc("Address", addr)
		out.update(address=addr, street=a.address_line1, building_no=a.get("fatoora_building_no"), additional_no=a.get("fatoora_additional_no"),
			district=a.get("fatoora_district") or a.address_line2, city=a.city, postal_code=a.pincode)
	return out


def resolve(device) -> dict:
	"""Device value where the device has one, else the Company's. Adds _source per field."""
	comp = from_company(device.company) if device.get("company") else {}
	out, source = {}, {}
	for f in FIELDS:
		dv = device.get(f)
		if not _blank(dv):
			out[f], source[f] = str(dv).strip(), "device"
		else:
			out[f], source[f] = (str(comp.get(f)).strip() if comp.get(f) else None), "company"
	out["crn_scheme"] = device.get("crn_scheme") or "CRN"
	out["cr_expiry"] = device.get("cr_expiry") or comp.get("cr_expiry")
	out["_source"] = source
	out["_address"] = comp.get("address")
	return out


def missing(profile: dict) -> list:
	"""[(label, where to fill it)] for required seller details that are still empty."""
	return [(_(FIELDS[f][0]), _(FIELDS[f][1])) for f in REQUIRED if _blank(profile.get(f))]


def missing_message(profile: dict) -> str | None:
	gaps = missing(profile)
	if not gaps:
		return None
	return _("Seller details missing for ZATCA: {0}").format("; ".join(f"{label} ({where})" for label, where in gaps))


@frappe.whitelist()
def preview(device: str | None = None, company: str | None = None) -> dict:
	"""What the device form shows: each seller detail, where it comes from, and what is missing."""
	if device and frappe.db.exists("Fatoora Device", device):
		d = frappe.get_doc("Fatoora Device", device)
		d.check_permission("read")
	else:
		d = frappe._dict(company=company)
	p = resolve(d) if d.get("company") else {"_source": {}}
	return {"rows": [{"field": f, "label": _(FIELDS[f][0]), "value": p.get(f), "source": p["_source"].get(f), "where": _(FIELDS[f][1])} for f in FIELDS],
		"address": p.get("_address"), "missing": [{"label": l, "where": w} for l, w in missing(p)]}


@frappe.whitelist()
def company_check(company: str) -> list:
	"""Company form: seller details ZATCA still needs, with where to fill them."""
	frappe.has_permission("Company", "read", company, throw=True)
	return [{"label": l, "where": w} for l, w in missing(resolve(frappe._dict(company=company)))]


def company_validate(doc, method=None):
	"""A connected device's certificate belongs to one VAT number: the Company's Tax ID cannot change under it."""
	if doc.is_new():
		return
	before = doc.get_doc_before_save()
	if not before or (before.get("tax_id") or "") == (doc.get("tax_id") or ""):
		return
	active = [d.name for d in frappe.get_all("Fatoora Device", filters={"company": doc.name, "status": "Active"}, fields=["name", "vat_number"])
		if _blank(d.vat_number)]
	if active:
		frappe.throw(_("Devices {0} are connected to ZATCA with this company's VAT number. Changing the Tax ID needs a new device; create it before changing the Tax ID.").format(
			", ".join(active)))
