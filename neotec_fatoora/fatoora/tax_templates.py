"""Ready-made KSA VAT setup per company: VAT accounts, Sales and Purchase Taxes and Charges
Templates, Item Tax Templates and an export tax rule, each carrying its ZATCA tax category and
exemption reason.

plan() is pure (offline-tested). setup() applies it on a site and is safe to run again: existing
templates are kept, and only get their ZATCA fields filled when asked.
"""

import frappe
from frappe import _
from frappe.utils import cint

from .zatca.constants import VATEX

S, Z, E, O = "Standard (S)", "Zero rated (Z)", "Exempt (E)", "Out of scope (O)"
OUTPUT_NAME, INPUT_NAME = "Output VAT 15%", "Input VAT 15%"
EXPORT_TAX_CATEGORY = "KSA Export"

# title, category, exemption code, rate, VAT included in price, default, tax category
SALES = [
	("KSA VAT 15%", S, None, 15, 0, 1, None),
	("KSA VAT 15% Inclusive", S, None, 15, 1, 0, None),
	("KSA Zero Rated - Export of Goods", Z, "VATEX-SA-32", 0, 0, 0, EXPORT_TAX_CATEGORY),
	("KSA Zero Rated - Export of Services", Z, "VATEX-SA-33", 0, 0, 0, None),
	("KSA Zero Rated - International Transport of Goods", Z, "VATEX-SA-34-1", 0, 0, 0, None),
	("KSA Zero Rated - International Passenger Transport", Z, "VATEX-SA-34-2", 0, 0, 0, None),
	("KSA Zero Rated - Medicines and Medical Equipment", Z, "VATEX-SA-35", 0, 0, 0, None),
	("KSA Zero Rated - Qualifying Metals", Z, "VATEX-SA-36", 0, 0, 0, None),
	("KSA Zero Rated - Private Education to Citizens", Z, "VATEX-SA-EDU", 0, 0, 0, None),
	("KSA Zero Rated - Private Healthcare to Citizens", Z, "VATEX-SA-HEA", 0, 0, 0, None),
	("KSA Zero Rated - Qualified Military Goods", Z, "VATEX-SA-MLTRY", 0, 0, 0, None),
	("KSA Exempt - Financial Services", E, "VATEX-SA-29", 0, 0, 0, None),
	("KSA Exempt - Life Insurance", E, "VATEX-SA-29-7", 0, 0, 0, None),
	("KSA Exempt - Residential Real Estate", E, "VATEX-SA-30", 0, 0, 0, None),
	("KSA Out of Scope", O, "VATEX-SA-OOS", 0, 0, 0, None),
]

# title, category, rate, included, default, reverse charge
PURCHASE = [
	("KSA Input VAT 15%", S, 15, 0, 1, 0),
	("KSA Input VAT 15% Inclusive", S, 15, 1, 0, 0),
	("KSA Reverse Charge 15% - Imported Services", S, 15, 0, 0, 1),
	("KSA Purchase Zero Rated", Z, 0, 0, 0, 0),
	("KSA Purchase Exempt", E, 0, 0, 0, 0),
	("KSA Purchase Out of Scope", O, 0, 0, 0, 0),
]

# Item-level rates: goods or services that are always taxed this way, whoever buys them.
# title, category, exemption code, rate
ITEM = [
	("KSA VAT 15%", S, None, 15),
	("KSA Zero Rated - Medicines and Medical Equipment", Z, "VATEX-SA-35", 0),
	("KSA Zero Rated - Qualifying Metals", Z, "VATEX-SA-36", 0),
	("KSA Zero Rated - Qualified Military Goods", Z, "VATEX-SA-MLTRY", 0),
	("KSA Zero Rated - Qualifying Means of Transport", Z, "VATEX-SA-34-4", 0),
	("KSA Exempt - Financial Services", E, "VATEX-SA-29", 0),
	("KSA Exempt - Life Insurance", E, "VATEX-SA-29-7", 0),
	("KSA Exempt - Residential Real Estate", E, "VATEX-SA-30", 0),
	("KSA Out of Scope", O, "VATEX-SA-OOS", 0),
]


# ------------------------------------------------------------------ pure plan
def plan(abbr: str, output_account: str, input_account: str, sales=1, purchase=1, item=1, cost_center=None) -> list:
	"""Documents to create: [{doctype, name, values}] where values is a dict ready for frappe.get_doc."""
	docs = []
	if sales:
		for title, cat, code, rate, incl, default, tax_cat in SALES:
			row = {"charge_type": "On Net Total", "account_head": output_account, "rate": rate,
				"description": _("VAT {0}%").format(rate) if rate else title, "included_in_print_rate": incl}
			if cost_center:
				row["cost_center"] = cost_center
			docs.append({"doctype": "Sales Taxes and Charges Template", "name": f"{title} - {abbr}", "default": default,
				"values": {"title": title, "fatoora_tax_category": cat, "fatoora_exemption_code": code,
					"tax_category": tax_cat, "taxes": [row]}})
	if purchase:
		for title, cat, rate, incl, default, reverse in PURCHASE:
			rows = [{"category": "Total", "add_deduct_tax": "Add", "charge_type": "On Net Total", "account_head": input_account,
				"rate": rate, "description": _("Input VAT {0}%").format(rate) if rate else title, "included_in_print_rate": incl}]
			if reverse:
				# self-assessed: input VAT claimed and the same output VAT owed, net zero to the supplier
				rows.append({"category": "Total", "add_deduct_tax": "Deduct", "charge_type": "On Net Total",
					"account_head": output_account, "rate": rate, "description": _("Output VAT {0}% (reverse charge)").format(rate)})
			if cost_center:
				for r in rows:
					r["cost_center"] = cost_center
			docs.append({"doctype": "Purchase Taxes and Charges Template", "name": f"{title} - {abbr}", "default": default,
				"values": {"title": title, "fatoora_tax_category": cat, "taxes": rows}})
	if item:
		for title, cat, code, rate in ITEM:
			docs.append({"doctype": "Item Tax Template", "name": f"{title} - {abbr}", "default": 0,
				"values": {"title": title, "fatoora_tax_category": cat, "fatoora_exemption_code": code,
					"taxes": [{"tax_type": output_account, "tax_rate": rate}, {"tax_type": input_account, "tax_rate": rate}]}})
	return docs


def plan_errors(docs: list) -> list:
	"""Self-check of a plan: codes exist and belong to their category (pure)."""
	from .tax_setup import letter

	out = []
	for d in docs:
		v = d["values"]
		code, cat = v.get("fatoora_exemption_code"), letter(v.get("fatoora_tax_category"))
		if code and (code not in VATEX or VATEX[code][0] != cat):
			out.append(f"{d['name']}: {code} does not belong to {cat}")
		if cat != "S" and any((r.get("rate") or r.get("tax_rate")) for r in v["taxes"]):
			out.append(f"{d['name']}: category {cat} with a VAT rate")
	return out


OWN_SUFFIX = " (ZATCA)"


def is_foreign(accounts: set, output_account: str, input_account: str) -> bool:
	"""A template with our name that posts to other VAT accounts belongs to someone else (another
	app or an older setup). It is left alone and ours is created beside it (pure)."""
	return bool(accounts) and not (set(accounts) & {output_account, input_account})


def own_variant(d: dict, abbr: str) -> dict:
	"""The same planned document under the '(ZATCA)' name (pure)."""
	title = d["values"]["title"] + OWN_SUFFIX
	return dict(d, name=f"{title} - {abbr}", values=dict(d["values"], title=title))


# ------------------------------------------------------------------ site
def _accounts_of(dt, name) -> set:
	child = {"Item Tax Template": ("Item Tax Template Detail", "tax_type"), "Sales Taxes and Charges Template": ("Sales Taxes and Charges", "account_head"),
		"Purchase Taxes and Charges Template": ("Purchase Taxes and Charges", "account_head")}[dt]
	return set(frappe.get_all(child[0], filters={"parent": name, "parenttype": dt}, pluck=child[1]))


def _make_tax_type(account: str):
	acc = frappe.get_doc("Account", account)
	acc.account_type = "Tax"
	acc.flags.ignore_permissions = True
	acc.save()
	return True


def _tax_parent(company: str) -> str | None:
	"""The 'Duties and Taxes' group (or another tax group) under liabilities."""
	for filters in (
		{"company": company, "is_group": 1, "account_type": "Tax"},
		{"company": company, "is_group": 1, "account_name": ["like", "%Duties and Taxes%"]},
		{"company": company, "is_group": 1, "root_type": "Liability", "account_name": ["like", "%Current Liabilities%"]},
	):
		name = frappe.db.get_value("Account", filters, "name", order_by="lft")
		if name:
			return name
	return None


def find_vat_accounts(company: str, guess: int = 1) -> dict:
	"""The company's output and input VAT accounts: those mapped in Fatoora Settings, else (guess=1) a best
	guess by account name. May be None."""
	out = {"output": None, "input": None}
	listed = frappe.get_all("Fatoora VAT Account", filters={"parent": "Fatoora Settings", "company": company}, fields=["account", "vat_type"])
	outs = [r.account for r in listed if (r.vat_type or "Output") == "Output"]
	ins = [r.account for r in listed if r.vat_type == "Input"]
	if len(outs) == 1:
		out["output"] = outs[0]
	if len(ins) == 1:
		out["input"] = ins[0]
	if not cint(guess):
		return out
	leaves = frappe.get_all("Account", filters={"company": company, "is_group": 0, "account_type": "Tax", "disabled": 0},
		fields=["name", "account_name"])
	for a in leaves:
		n = (a.account_name or "").lower()
		if "vat" not in n and "ضريبة" not in n:
			continue
		if not out["output"] and ("output" in n or "payable" in n or "مخرجات" in n):
			out["output"] = a.name
		if not out["input"] and ("input" in n or "receivable" in n or "recoverable" in n or "مدخلات" in n):
			out["input"] = a.name
	return out


def _ensure_account(company: str, account_name: str) -> tuple:
	abbr = frappe.get_cached_value("Company", company, "abbr")
	name = f"{account_name} - {abbr}"
	if frappe.db.exists("Account", name):
		return name, False
	parent = _tax_parent(company)
	if not parent:
		frappe.throw(_("No 'Duties and Taxes' account group found for {0}. Choose the VAT accounts instead.").format(company))
	acc = frappe.get_doc({"doctype": "Account", "account_name": account_name, "company": company, "parent_account": parent,
		"account_type": "Tax", "tax_rate": 15, "is_group": 0})
	acc.flags.ignore_permissions = True
	acc.insert()
	return acc.name, True


def _ensure_tax_category(name: str):
	if frappe.db.exists("DocType", "Tax Category") and not frappe.db.exists("Tax Category", name):
		frappe.get_doc({"doctype": "Tax Category", "title": name}).insert(ignore_permissions=True)


def _set_fields(doctype, name, values) -> bool:
	meta = frappe.get_meta(doctype)
	upd = {k: values.get(k) for k in ("fatoora_tax_category", "fatoora_exemption_code") if meta.has_field(k) and values.get(k)}
	current = frappe.db.get_value(doctype, name, list(upd), as_dict=True) if upd else {}
	upd = {k: v for k, v in upd.items() if not (current or {}).get(k)}
	if upd:
		frappe.db.set_value(doctype, name, upd)
	return bool(upd)


@frappe.whitelist()
def suggest(company: str) -> dict:
	frappe.only_for(("System Manager", "Fatoora Manager", "Accounts Manager"))
	return find_vat_accounts(company)


def _step(report: dict, label: dict, fn):
	"""Run one creation on its own savepoint: a failure is reported and undone alone, the rest goes on."""
	log = getattr(frappe.local, "message_log", None)
	mark = len(log) if log is not None else 0
	sp = "nf_tax_setup"
	frappe.db.savepoint(sp)
	try:
		return fn()
	except Exception as exc:
		frappe.db.rollback(save_point=sp)
		import re

		text = re.sub(r"<[^>]+>", " ", str(exc) or exc.__class__.__name__)
		report["failed"].append(dict(label, error=" ".join(text.split())[:500]))
		return None
	finally:
		if log is not None:
			del log[mark:]  # errors go in the result, not as popups


def _existing_note(dt, name, output_account) -> str | None:
	"""Why an existing template may not suit: other VAT accounts, or no ZATCA category."""
	child = {"Item Tax Template": ("Item Tax Template Detail", "tax_type"), "Sales Taxes and Charges Template": ("Sales Taxes and Charges", "account_head"),
		"Purchase Taxes and Charges Template": ("Purchase Taxes and Charges", "account_head")}[dt]
	accs = set(frappe.get_all(child[0], filters={"parent": name, "parenttype": dt}, pluck=child[1]))
	notes = []
	if dt != "Purchase Taxes and Charges Template" and output_account and accs and output_account not in accs:
		notes.append(_("uses {0}, not {1}").format(", ".join(sorted(accs)), output_account))
	if frappe.get_meta(dt).has_field("fatoora_tax_category") and not frappe.db.get_value(dt, name, "fatoora_tax_category"):
		notes.append(_("no ZATCA category"))
	return "; ".join(notes) or None


@frappe.whitelist()
def setup(company: str, output_account: str | None = None, input_account: str | None = None, sales: int = 1, purchase: int = 1,
		item: int = 1, export_rule: int = 1, fill_existing: int = 1, dry_run: int = 0) -> dict:
	"""Create the KSA tax setup for a company. Each account, template and rule is created on its own:
	one that ERPNext refuses is listed with the reason and the others are still created.
	dry_run=1 only says what would be created and what already exists."""
	frappe.only_for(("System Manager", "Fatoora Manager", "Accounts Manager"))
	return run_setup(company, output_account, input_account, sales, purchase, item, export_rule, fill_existing, dry_run)


def run_setup(company: str, output_account: str | None = None, input_account: str | None = None, sales: int = 1, purchase: int = 1,
		item: int = 1, export_rule: int = 1, fill_existing: int = 1, dry_run: int = 0, guess: int = 1) -> dict:
	if not frappe.db.exists("Company", company):
		frappe.throw(_("Company {0} not found").format(company))
	co = frappe.get_cached_doc("Company", company)
	dry = cint(dry_run)
	report = {"accounts": [], "created": [], "kept": [], "updated": [], "failed": [], "rules": [], "notes": [], "dry_run": dry}

	found = find_vat_accounts(company, guess)
	for key, given, default_name in (("output", output_account, OUTPUT_NAME), ("input", input_account, INPUT_NAME)):
		acc = given or found[key]
		if acc:
			if frappe.db.get_value("Account", acc, "company") != company:
				frappe.throw(_("Account {0} does not belong to {1}").format(acc, company))
			report["accounts"].append({"account": acc, "role": key, "created": 0})
		elif dry:
			acc = f"{default_name} - {co.abbr}"
			report["accounts"].append({"account": acc, "role": key, "created": 1})
		else:
			res = _step(report, {"doctype": "Account", "name": f"{default_name} - {co.abbr}"}, lambda n=default_name: _ensure_account(company, n))
			if not res:
				return report  # without both VAT accounts no template can be made; the reason is in 'failed'
			acc, made = res
			report["accounts"].append({"account": acc, "role": key, "created": int(made)})
		if key == "output":
			output_account = acc
		else:
			input_account = acc
	if output_account == input_account:
		frappe.throw(_("Output and input VAT need separate accounts so the VAT return can tell them apart"))
	for a in report["accounts"]:
		if a["created"]:
			continue
		at = frappe.db.get_value("Account", a["account"], "account_type")
		if at in ("Tax", "Chargeable"):
			continue
		if dry:
			report["notes"].append(_("{0} has account type '{1}'; it will be set to Tax, which ERPNext needs for item tax templates.").format(
				a["account"], at or _("empty")))
		elif _step(report, {"doctype": "Account", "name": a["account"]}, lambda acc=a["account"]: _make_tax_type(acc)):
			report["notes"].append(_("{0}: Account Type set to Tax (was '{1}'), as ERPNext needs for item tax templates.").format(
				a["account"], at or _("empty")))

	if not dry:
		def save_settings():
			s = frappe.get_single("Fatoora Settings")
			changed = False
			for acc, kind in ((output_account, "Output"), (input_account, "Input")):
				if not any(r.company == company and r.account == acc for r in s.vat_accounts):
					s.append("vat_accounts", {"company": company, "account": acc, "vat_type": kind})
					report["notes"].append(_("{0} added to the VAT accounts in Fatoora Settings").format(acc))
					changed = True
			if changed:
				s.flags.ignore_permissions = True
				s.flags.ignore_mandatory = True
				s.save()
			frappe.local.fatoora_vat_cache = {}
			return True

		_step(report, {"doctype": "Fatoora Settings", "name": _("VAT accounts")}, save_settings)
		if cint(sales):
			_step(report, {"doctype": "Tax Category", "name": EXPORT_TAX_CATEGORY}, lambda: _ensure_tax_category(EXPORT_TAX_CATEGORY) or True)

	docs = plan(co.abbr, output_account, input_account, cint(sales), cint(purchase), cint(item), co.cost_center)
	for d in docs:
		dt = d["doctype"]
		if not frappe.db.exists("DocType", dt):
			continue
		meta = frappe.get_meta(dt)
		if frappe.db.exists(dt, d["name"]) and is_foreign(_accounts_of(dt, d["name"]), output_account, input_account):
			report["notes"].append(_("{0} already exists with other VAT accounts (another app's); left unchanged, created as {1}").format(
				d["name"], own_variant(d, co.abbr)["name"]))
			d = own_variant(d, co.abbr)
		if frappe.db.exists(dt, d["name"]):
			note = _existing_note(dt, d["name"], output_account)
			if not dry and cint(fill_existing) and _step(report, {"doctype": dt, "name": d["name"]}, lambda d=d, dt=dt: _set_fields(dt, d["name"], d["values"])):
				report["updated"].append({"doctype": dt, "name": d["name"], "note": _existing_note(dt, d["name"], output_account)})
			else:
				report["kept"].append({"doctype": dt, "name": d["name"], "note": note})
			continue
		if dry:
			report["created"].append({"doctype": dt, "name": d["name"]})
			continue
		values = {k: v for k, v in d["values"].items() if k in ("title", "taxes") or meta.has_field(k)}
		if not values.get("tax_category"):
			values.pop("tax_category", None)
		values.update(doctype=dt, company=company)
		if d["default"] and meta.has_field("is_default") and not frappe.db.exists(dt, {"company": company, "is_default": 1}):
			values["is_default"] = 1

		def make(values=values):
			doc = frappe.get_doc(values)
			doc.flags.ignore_permissions = True
			doc.insert()
			return doc.name

		name = _step(report, {"doctype": dt, "name": d["name"]}, make)
		if name:
			report["created"].append({"doctype": dt, "name": name})

	if cint(sales) and cint(export_rule) and frappe.db.exists("DocType", "Tax Rule") and not dry:
		tpl = f"KSA Zero Rated - Export of Goods - {co.abbr}"
		alt = f"KSA Zero Rated - Export of Goods{OWN_SUFFIX} - {co.abbr}"
		if frappe.db.exists("Sales Taxes and Charges Template", alt):
			tpl = alt
		if frappe.db.exists("Sales Taxes and Charges Template", tpl):
			if frappe.db.exists("Tax Rule", {"company": company, "tax_type": "Sales", "tax_category": EXPORT_TAX_CATEGORY}):
				report["rules"].append({"name": tpl, "created": 0})
			else:
				def make_rule():
					rule = frappe.get_doc({"doctype": "Tax Rule", "tax_type": "Sales", "company": company, "tax_category": EXPORT_TAX_CATEGORY,
						"sales_tax_template": tpl, "priority": 1})
					rule.flags.ignore_permissions = True
					rule.insert()
					return rule.name

				name = _step(report, {"doctype": "Tax Rule", "name": _("Export tax rule")}, make_rule)
				if name:
					report["rules"].append({"name": name, "created": 1})
					report["notes"].append(_("Customers with Tax Category '{0}' now get the export template automatically").format(EXPORT_TAX_CATEGORY))
	if not dry and report["failed"]:
		frappe.log_error(title=f"KSA tax templates: {len(report['failed'])} not created for {company}", message=frappe.as_json(report["failed"], indent=1))
	return report
