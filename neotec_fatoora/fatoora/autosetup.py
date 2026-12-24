"""Ready out of the box for simple taxpayers.

Once per Saudi company: create Output VAT 15% and Input VAT 15% (unless VAT accounts are already
mapped in Fatoora Settings), map them, and create the KSA tax templates with the 15% sales template
as the company default. The accounts are ordinary accounts: rename them, move them, or replace
them in Fatoora Settings; the templates follow a replacement (see Fatoora Settings).

Runs when a company is created and after each migrate for companies not set up yet. A company that
already has invoices when this version arrives is left alone; Setup > Create KSA Tax Templates
does it on request.
"""

import frappe
from frappe import _
from frappe.utils import cint

DONE_FIELD = "fatoora_auto_setup_done"


def _enabled() -> bool:
	"""On unless switched off; a site that never saved Fatoora Settings has no stored value yet (default on)."""
	try:
		if not frappe.get_meta("Fatoora Settings").has_field("auto_setup"):
			return True
		v = frappe.db.get_single_value("Fatoora Settings", "auto_setup")
		return True if v in (None, "") else bool(cint(v))
	except Exception:
		return True


# Tax settings already defined for the company: the automatic setup leaves it alone. Invoices or a ZATCA
# device alone do not count (a company can invoice for years without tax templates), and neither do Item Tax
# Templates alone (another VAT app creates them for every new company).
EXISTING_SETUP = (
	("Fatoora VAT Account", {"parent": "Fatoora Settings"}, "VAT accounts listed in Fatoora Settings"),
	("Sales Taxes and Charges Template", {}, "sales tax templates"),
	("Purchase Taxes and Charges Template", {}, "purchase tax templates"),
	("Tax Rule", {}, "tax rules"),
)


def existing_setup(company: str) -> str | None:
	"""What the company already has (the reason to leave it alone), or None for an untouched company."""
	for doctype, extra, label in EXISTING_SETUP:
		if not frappe.db.exists("DocType", doctype):
			continue
		if frappe.db.exists(doctype, dict(extra, company=company)):
			return label
	return None


def needs_setup(company: str, force: bool = False) -> bool:
	if not frappe.get_meta("Company").has_field(DONE_FIELD):
		return False
	c = frappe.db.get_value("Company", company, ["country", DONE_FIELD], as_dict=True)
	if not c or c.country != "Saudi Arabia" or cint(c.get(DONE_FIELD)) or not (force or _enabled()):
		return False
	found = existing_setup(company)
	if found:
		# Set up already: mark it so it is never looked at again, and say why.
		frappe.db.set_value("Company", company, DONE_FIELD, 1, update_modified=False)
		frappe.get_doc("Company", company).add_comment("Info", _(
			"ZATCA automatic tax setup skipped: this company already has {0}. Nothing was changed.").format(_(found)))
		return False
	return True


def run(company: str, force: bool = False) -> dict | None:
	"""Set the company up; marked done once the accounts and the sales templates exist."""
	if not needs_setup(company, force):
		return None
	from .tax_templates import run_setup

	rep = run_setup(company, guess=0)
	made_templates = any(c.get("doctype") == "Sales Taxes and Charges Template" for c in rep["created"] + rep["kept"] + rep["updated"])
	if rep["accounts"] and made_templates:
		frappe.db.set_value("Company", company, DONE_FIELD, 1, update_modified=False)
		accounts = ", ".join(a["account"] for a in rep["accounts"])
		frappe.get_doc("Company", company).add_comment("Info", _(
			"ZATCA tax setup done automatically: VAT accounts {0}; {1} tax templates created. Rename or replace the accounts as you like "
			"(Fatoora Settings > VAT Accounts); the templates follow.").format(accounts, len(rep["created"])))
	if rep["failed"]:
		frappe.log_error(title=f"ZATCA automatic tax setup for {company}: {len(rep['failed'])} item(s) not created", message=frappe.as_json(rep["failed"], indent=1))
	return rep


def run_safe(company: str, force: bool = False):
	try:
		run(company, force)
		frappe.db.commit()
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title=f"ZATCA automatic tax setup failed for {company}")


def company_after_insert(doc, method=None):
	"""New company: its chart of accounts is created right after insert, so set up once the transaction is committed."""
	if doc.get("country") == "Saudi Arabia":
		frappe.enqueue("neotec_fatoora.fatoora.autosetup.run_safe", company=doc.name, enqueue_after_commit=True, queue="short")


def run_all():
	"""after_migrate: companies not set up yet."""
	for company in frappe.get_all("Company", filters={"country": "Saudi Arabia"}, pluck="name"):
		if needs_setup(company):
			run_safe(company)


def repair_skipped():
	"""v1.5.2: companies the earlier, broader rule skipped (for invoices or a device) but that have no tax
	settings at all are set up on this migrate."""
	if not frappe.get_meta("Company").has_field(DONE_FIELD):
		return
	for company in frappe.get_all("Company", filters={"country": "Saudi Arabia", DONE_FIELD: 1}, pluck="name"):
		if not existing_setup(company):
			frappe.db.set_value("Company", company, DONE_FIELD, 0, update_modified=False)


def status() -> list:
	"""Per Saudi company: what the automatic setup did, for Fatoora Settings."""
	out = []
	for c in frappe.get_all("Company", fields=["name", "country", DONE_FIELD], order_by="name"):
		accounts = frappe.get_all("Fatoora VAT Account", filters={"parent": "Fatoora Settings", "company": c.name}, pluck="account")
		templates = frappe.db.count("Sales Taxes and Charges Template", {"company": c.name})
		if c.country != "Saudi Arabia":
			state, note = "not-saudi", _("Not a Saudi company")
		elif accounts and templates:
			state, note = "ready", _("VAT accounts {0}; {1} sales tax template(s)").format(", ".join(accounts), templates)
		elif existing_setup(c.name):
			state, note = "own", _("Has its own tax settings ({0}); left as it is").format(_(existing_setup(c.name)))
		else:
			state, note = "pending", _("Not set up yet")
		failed = frappe.db.get_value("Error Log", {"method": ["like", f"%ZATCA automatic tax setup%{c.name}%"]}, "name", order_by="creation desc") \
			if state == "pending" else None
		out.append({"company": c.name, "state": state, "note": note, "error_log": failed})
	return out


@frappe.whitelist()
def get_status() -> list:
	frappe.only_for(("System Manager", "Fatoora Manager", "Accounts Manager"))
	return status()


@frappe.whitelist()
def run_now() -> list:
	"""Set up every Saudi company that has no tax settings yet, now."""
	frappe.only_for(("System Manager", "Fatoora Manager", "Accounts Manager"))
	repair_skipped()
	for company in frappe.get_all("Company", filters={"country": "Saudi Arabia"}, pluck="name"):
		if needs_setup(company, force=True):
			run_safe(company, force=True)
	return status()


def mark_existing_companies():
	"""Patch: every company that has any tax setup, device or invoice keeps its own setup untouched."""
	if not frappe.get_meta("Company").has_field(DONE_FIELD):
		return
	for company in frappe.get_all("Company", pluck="name"):
		if existing_setup(company):
			frappe.db.set_value("Company", company, DONE_FIELD, 1, update_modified=False)


def boot(bootinfo):
	"""Which optional invoice features the site uses, for the invoice form."""
	try:
		s = frappe.get_cached_doc("Fatoora Settings")
		bootinfo.fatoora = {"use_advance_invoices": cint(s.get("use_advance_invoices")), "use_retention": cint(s.get("use_retention"))}
	except Exception:
		bootinfo.fatoora = {}


def enable_used_features():
	"""Patch: a site already working with ZATCA keeps every field it had on its invoices; only new sites start simple."""
	s = frappe.get_single("Fatoora Settings")
	changed = False
	in_use = frappe.db.exists("Fatoora Device", {}) or frappe.db.exists("Fatoora Invoice", {})
	for field, used in (
		("use_advance_invoices", frappe.db.exists("Sales Invoice", {"fatoora_is_prepayment": 1}) if frappe.get_meta("Sales Invoice").has_field("fatoora_is_prepayment") else False),
		("use_retention", frappe.db.exists("Sales Invoice", {"fatoora_retention_amount": [">", 0]}) if frappe.get_meta("Sales Invoice").has_field("fatoora_retention_amount") else False),
	):
		if (used or in_use) and s.meta.has_field(field) and not cint(s.get(field)):
			s.set(field, 1)
			changed = True
	if changed:
		s.flags.ignore_validate = True
		s.save(ignore_permissions=True)
