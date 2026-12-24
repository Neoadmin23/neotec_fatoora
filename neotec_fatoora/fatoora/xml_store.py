"""Storing signed XML safely.

Frappe cleans text fields as HTML when a document is saved, which turned stored invoices into
'&lt;Invoice ...' text that ZATCA cannot read. XML is therefore written with a direct database
update, the fields are excluded from that cleaning, and XML damaged before v1.4.1 is restored on
read: the restored invoice is accepted only if its hash equals the hash recorded when it was signed.
"""

import re

import frappe
from frappe import _

XML_FIELDS = ("signed_xml", "cleared_xml")
_PI = re.compile(r"^\s*<!--\?xml(.*?)\?-->", re.S)


def is_damaged(xml: str | None) -> bool:
	if not xml:
		return False
	head = xml.lstrip()[:400]
	return head.startswith("<!--?xml") or "&lt;Invoice" in head or head.startswith("&lt;")


def restore(xml: str) -> str:
	"""Undo the HTML clean-up: the XML declaration made a comment, and < > escaped (pure)."""
	if not is_damaged(xml):
		return xml
	fixed = _PI.sub(lambda m: "<?xml" + m.group(1).replace("&quot;", '"') + "?>", xml, count=1)
	return fixed.replace("&lt;", "<").replace("&gt;", ">")


def verified(xml: str, expected_hash: str | None) -> bool:
	"""True when the XML parses and, if a hash is known, its invoice hash matches (pure)."""
	from .zatca.signer import invoice_hash

	try:
		h, _d = invoice_hash(xml)
	except Exception:
		return False
	return not expected_hash or h == expected_hash


def save(name: str, values: dict):
	"""Write XML fields straight to the database, bypassing the HTML clean-up."""
	frappe.db.set_value("Fatoora Invoice", name, values, update_modified=False)


def signed_xml(fi) -> str:
	"""The record's signed XML, restored and saved back if it was damaged. Throws if it cannot be trusted."""
	xml = fi.signed_xml or ""
	if is_damaged(xml):
		fixed = restore(xml)
		if not verified(fixed, fi.get("invoice_hash")):
			frappe.throw(_("The stored XML of {0} was damaged and could not be restored exactly. Create a new credit note and invoice instead.").format(fi.name),
				title=_("ZATCA - stored XML damaged"))
		save(fi.name, {"signed_xml": fixed})
		fi.signed_xml = fixed
		xml = fixed
	return xml


def any_xml(fi) -> str:
	"""Cleared XML if there is one, else the signed XML, restored if needed (for PDF/A-3 and lookups)."""
	if fi.get("cleared_xml"):
		x = fi.cleared_xml
		if is_damaged(x):
			x = restore(x)
			save(fi.name, {"cleared_xml": x})
		return x
	return signed_xml(fi)


def repair_all() -> dict:
	"""Restore every damaged record. Returns counts; unrestorable records are listed."""
	out = {"checked": 0, "repaired": 0, "failed": []}
	names = frappe.get_all("Fatoora Invoice", filters={"signed_xml": ["like", "%&lt;%"]}, pluck="name")
	names += frappe.get_all("Fatoora Invoice", filters={"cleared_xml": ["like", "%&lt;%"]}, pluck="name")
	for name in sorted(set(names)):
		out["checked"] += 1
		fi = frappe.get_doc("Fatoora Invoice", name)
		vals = {}
		if is_damaged(fi.signed_xml):
			fixed = restore(fi.signed_xml)
			if verified(fixed, fi.invoice_hash):
				vals["signed_xml"] = fixed
			else:
				out["failed"].append(name)
		if is_damaged(fi.cleared_xml):
			vals["cleared_xml"] = restore(fi.cleared_xml)
		if vals:
			save(name, vals)
			out["repaired"] += 1
	return out


def xml_file_name(name: str, cleared: bool) -> str:
	return f"{name}-zatca-{'cleared' if cleared else 'reported'}.xml"


def attach_to_invoice(fatoora_invoice: str) -> str | None:
	"""Attach the e-invoice XML ZATCA accepted to the invoice: the cleared XML for standard invoices, the
	signed XML for simplified ones. Replaces an earlier copy; returns the file URL. Never raises."""
	try:
		fi = frappe.get_doc("Fatoora Invoice", fatoora_invoice)
		if not (fi.reference_doctype and fi.reference_name and fi.status in (
				"Cleared", "Cleared with Warnings", "Reported", "Reported with Warnings")):
			return None
		cleared = bool(fi.get("cleared_xml"))
		xml = any_xml(fi)
		if not xml:
			return None
		dt, dn = fi.reference_doctype, fi.reference_name
		for fname in (xml_file_name(dn, True), xml_file_name(dn, False)):
			for f in frappe.get_all("File", filters={"attached_to_doctype": dt, "attached_to_name": dn, "file_name": fname}, pluck="name"):
				frappe.delete_doc("File", f, ignore_permissions=True, force=True)
		f = frappe.get_doc({"doctype": "File", "file_name": xml_file_name(dn, cleared), "attached_to_doctype": dt, "attached_to_name": dn,
			"is_private": 1, "content": xml.encode("utf-8")})
		f.insert(ignore_permissions=True)
		return f.file_url
	except Exception:
		frappe.log_error(title=f"ZATCA XML not attached for {fatoora_invoice}")
		return None


@frappe.whitelist()
def attach_xml(doctype: str, name: str) -> str | None:
	"""Button on the invoice: attach (or re-attach) the accepted e-invoice XML."""
	frappe.has_permission(doctype, "write", name, throw=True)
	log = frappe.db.get_value(doctype, name, "fatoora_invoice")
	if not log:
		frappe.throw(_("This invoice has no ZATCA record yet."))
	url = attach_to_invoice(log)
	if not url:
		frappe.throw(_("ZATCA has not cleared or reported this invoice yet, so there is no accepted XML to attach."))
	return url


def attach_missing(limit: int = 500) -> int:
	"""One-off for invoices accepted before XML attachments: attach where none is attached yet."""
	done = 0
	rows = frappe.get_all("Fatoora Invoice", filters={"status": ["in", ["Cleared", "Cleared with Warnings", "Reported", "Reported with Warnings"]]},
		fields=["name", "reference_doctype", "reference_name"], order_by="creation desc", limit=limit)
	for r in rows:
		if not r.reference_name:
			continue
		has = frappe.db.exists("File", {"attached_to_doctype": r.reference_doctype, "attached_to_name": r.reference_name,
			"file_name": ["in", [xml_file_name(r.reference_name, True), xml_file_name(r.reference_name, False)]]})
		if not has and attach_to_invoice(r.name):
			done += 1
	return done


@frappe.whitelist()
def run_attach_missing() -> int:
	frappe.only_for(("System Manager", "Fatoora Manager"))
	return attach_missing()
