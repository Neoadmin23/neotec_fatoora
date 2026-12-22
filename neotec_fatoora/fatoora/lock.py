"""Invoices are locked once they are part of ZATCA's record.

Once an invoice has been signed (Phase 2) or given its ZATCA QR (Phase 1), it is an issued tax
invoice: it cannot be cancelled, amended or deleted, and nothing that appears in the e-invoice can
change after submit. Corrections are made with a credit note (return) or a debit note, which stay
allowed. Other fields stay editable after submit: remarks and custom text fields, and ledger-only
changes such as income account, cost center or project (ERPNext's Repost Accounting Ledger).

The one exception is a standard (B2B) invoice that ZATCA rejected at clearance: it was never a
valid tax invoice, so it may be cancelled and issued again.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

# fields that end up in the e-invoice, or decide what goes in it
HEADER = ("company", "customer", "customer_name", "tax_id", "supplier", "supplier_name", "posting_date", "posting_time", "currency",
	"conversion_rate", "is_return", "return_against", "is_debit_note", "customer_address", "address_display", "supplier_address",
	"po_no", "total", "net_total", "grand_total", "rounded_total", "rounding_adjustment", "disable_rounded_total",
	"total_taxes_and_charges", "discount_amount", "additional_discount_percentage", "apply_discount_on", "taxes_and_charges",
	"pos_profile", "is_pos")
ITEM_FIELDS = ("item_code", "item_name", "qty", "uom", "stock_uom", "conversion_factor", "rate", "price_list_rate", "discount_percentage",
	"discount_amount", "amount", "net_rate", "net_amount", "item_tax_template", "item_tax_rate")
TAX_FIELDS = ("account_head", "charge_type", "rate", "tax_amount", "included_in_print_rate", "row_id", "add_deduct_tax", "category")
ZATCA_TABLES = ("fatoora_billing_references", "fatoora_prepayments")
# written by the app itself while sending; never typed by users
SYSTEM_FIELDS = ("fatoora_status", "fatoora_uuid", "fatoora_qr", "fatoora_invoice", "fatoora_message", "fatoora_retention_entry")
ACCEPTED = ("Cleared", "Cleared with Warnings", "Reported", "Reported with Warnings")


# ------------------------------------------------------------------ pure
def cancel_block_reason(status: str | None, kind: str | None) -> str | None:
	"""Why an invoice with this ZATCA record cannot be cancelled, or None when it can (pure)."""
	if not status:
		return None
	if status == "Rejected" and kind == "Standard":
		return None  # clearance refused: never a valid tax invoice
	fix = _("Issue a Credit Note (Return) to correct it, or a Debit Note to add to it.")
	if status in ACCEPTED:
		return _("ZATCA has accepted this invoice ({0}), so it cannot be cancelled or amended.").format(_(status)) + " " + fix
	if status == "Phase 1":
		return _("This invoice was issued with its ZATCA QR code, so it cannot be cancelled or amended.") + " " + fix
	if status == "Rejected":
		return _("ZATCA rejected this simplified invoice after it was issued to the customer. It cannot be cancelled.") + " " + fix
	return _("This invoice is signed and in the device's invoice chain ({0}); it is being sent to ZATCA and cannot be cancelled or amended.").format(_(status)) + " " + fix


def _same(a, b) -> bool:
	if isinstance(a, (int, float)) or isinstance(b, (int, float)):
		return abs(flt(a) - flt(b)) < 0.005
	return (str(a) if a is not None else "") == (str(b) if b is not None else "")


def _plain(v) -> bool:
	"""Field values only: internal attributes of a document row (flags, caches) are not compared."""
	return not isinstance(v, (dict, list, set, tuple)) and not hasattr(v, "__dict__")


def changed_fields(before, after, meta_label=lambda f: f) -> list:
	"""Labels of the e-invoice fields that differ between two versions of a submitted invoice (pure).
	before/after expose .get(field) and child tables as lists of rows with .get()."""
	out = []
	keys = set(HEADER)
	for k in list(getattr(after, "__dict__", {}).keys()) + list(getattr(before, "__dict__", {}).keys()):
		if k.startswith("fatoora_") and k not in SYSTEM_FIELDS and k not in ZATCA_TABLES:
			keys.add(k)
	for f in sorted(keys):
		if not _same(before.get(f), after.get(f)):
			out.append(meta_label(f))
	for table, fields in (("items", ITEM_FIELDS), ("taxes", TAX_FIELDS)) + tuple((t, None) for t in ZATCA_TABLES):
		old, new = before.get(table) or [], after.get(table) or []
		if len(old) != len(new):
			out.append(_("{0}: rows added or removed").format(meta_label(table)))
			continue
		old_by = {r.get("name"): r for r in old}
		for r in new:
			o = old_by.get(r.get("name"))
			if o is None:
				out.append(_("{0}: rows replaced").format(meta_label(table)))
				break
			cols = fields or [k for k in set(getattr(r, "__dict__", {}).keys()) | set(getattr(o, "__dict__", {}).keys())
				if not k.startswith("_") and k not in ("modified", "modified_by", "creation", "owner", "idx", "parent", "parentfield", "parenttype", "doctype", "name", "docstatus")]
			diff = [c for c in cols if _plain(o.get(c)) and _plain(r.get(c)) and not _same(o.get(c), r.get(c))]
			if diff:
				out.append(_("{0} row {1}: {2}").format(meta_label(table), r.get("idx"), ", ".join(diff)))
	return out


# ------------------------------------------------------------------ site
def enabled() -> bool:
	from .monitor import settings

	v = settings().get("lock_after_zatca")
	return True if v in (None, "") else bool(cint(v))


def _record(doc):
	if not doc.get("fatoora_invoice"):
		return None
	return frappe.db.get_value("Fatoora Invoice", doc.fatoora_invoice, ["name", "status", "invoice_kind"], as_dict=True)


def before_cancel(doc, method=None):
	fi = _record(doc)
	if not fi:
		return
	if not enabled():
		if fi.status in ACCEPTED:  # the minimum ZATCA requires, even with the lock off
			frappe.throw(cancel_block_reason(fi.status, fi.invoice_kind), title=_("ZATCA - invoice locked"))
		return
	reason = cancel_block_reason(fi.status, fi.invoice_kind)
	if reason:
		frappe.throw(reason, title=_("ZATCA - invoice locked"))


def before_update_after_submit(doc, method=None):
	"""Changes after submit: allowed for remarks, custom text fields and ledger-only fields; refused for
	anything that is in the e-invoice."""
	if not doc.get("fatoora_invoice") or not enabled():
		return
	before = doc.get_doc_before_save()
	if not before:
		return
	meta = frappe.get_meta(doc.doctype)
	changed = changed_fields(before, doc, lambda f: _(meta.get_label(f)) if meta.get_field(f) else f)
	if changed:
		frappe.throw(_("This invoice is in ZATCA's record, so these cannot change after submit: {0}. Issue a credit or debit note instead.").format(
			"; ".join(changed)), title=_("ZATCA - invoice locked"))


def on_trash(doc, method=None):
	if doc.get("fatoora_invoice") and enabled() and not frappe.flags.in_test:
		fi = _record(doc)
		if fi and cancel_block_reason(fi.status, fi.invoice_kind):
			frappe.throw(_("{0} is in ZATCA's record and cannot be deleted.").format(doc.name), title=_("ZATCA - invoice locked"))


def protect_record(doc, method=None):
	"""Fatoora Invoice records are the audit trail: never deleted while their invoice is locked."""
	if frappe.flags.in_test or frappe.flags.fatoora_allow_record_delete:
		return
	if doc.status != "Rejected" or doc.invoice_kind != "Standard":
		frappe.throw(_("ZATCA records are kept as the audit trail and cannot be deleted."), title=_("ZATCA"))


@frappe.whitelist()
def lock_state(doctype: str, name: str) -> dict:
	"""For the form: whether Cancel is allowed, and why not."""
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	fi = _record(doc)
	if not fi:
		return {"locked": False}
	reason = cancel_block_reason(fi.status, fi.invoice_kind) if enabled() else (
		cancel_block_reason(fi.status, fi.invoice_kind) if fi.status in ACCEPTED else None)
	return {"locked": bool(reason), "reason": reason, "status": fi.status}
