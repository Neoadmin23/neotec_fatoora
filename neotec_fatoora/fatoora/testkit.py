"""Test run on ZATCA's Simulation or Sandbox environment, before going to Production.

One click on a Simulation or Sandbox device sends a full set of test invoices, one per scenario
the app supports, signed with the device's real certificate through the real sending path, and
records ZATCA's answer for each: accepted, accepted with warnings, or rejected with ZATCA's codes.
The invoices are test documents built from the device's seller data and sample buyers; no ERPNext
invoice is created. They use and advance the device's own invoice counter and hash chain, exactly
as real invoices would. Production devices are refused.
"""

import base64
import datetime
import json
import uuid as uuidlib

import frappe
from frappe import _
from frappe.utils import cint, now_datetime

ACCEPTED = ("Cleared", "Cleared with Warnings", "Reported", "Reported with Warnings")
FOREIGN_BUYER = {"name": "Test Export Customer GmbH", "street": "Hauptstrasse 1", "city": "Berlin", "postal_code": "10115", "country": "DE"}
TEST_SUPPLIER = {"name": "مورد اختبار الفوترة الذاتية", "vat": "300000000000003", "crn": "1010101010", "crn_scheme": "CRN", "street": "Olaya",
	"building_no": "1111", "additional_no": "5555", "district": "Al Olaya", "city": "Riyadh", "postal_code": "12222", "country": "SA"}


# ------------------------------------------------------------------ pure
def build_scenarios(seller: dict, invoice_types: str = "1100", now: datetime.datetime | None = None, prefix: str = "NF-TEST") -> list:
	"""Test invoices in sending order: [{key, label, optional, skip, doc}] (pure).
	invoice_types: ZATCA's 4-digit flag ('1100' both, '1000' standard only, '0100' simplified only)."""
	now = now or datetime.datetime.now()
	date, time = now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S")
	std_ok, simp_ok = invoice_types[:1] == "1", invoice_types[1:2] == "1"
	buyer_std = {"name": "شركة العميل التجريبية", "vat": "399999999800003", "street": "Prince Sultan", "building_no": "2322", "additional_no": "8711",
		"district": "Al-Murabba", "city": "Riyadh", "postal_code": "23333", "country": "SA"}
	n = [0]

	def line(name, qty, price, cat="S", pct=15, code=None, **k):
		ln = {"name": name, "qty": qty, "unit_price": price, "tax_category": cat, "tax_percent": pct if cat == "S" else 0}
		if code:
			from .zatca.constants import VATEX

			ln.update(exemption_code=code, exemption_reason=VATEX[code][1])
		ln.update(k)
		return ln

	def doc(kind, sub="invoice", lines=None, **k):
		n[0] += 1
		d = {"id": f"{prefix}-{n[0]:03d}", "uuid": str(uuidlib.uuid4()), "issue_date": date, "issue_time": time, "type": kind, "subtype": sub,
			"currency": "SAR", "conversion_rate": 1, "payment_means_code": "10", "supply_date": date, "seller": seller,
			"buyer": buyer_std if kind == "standard" else {"name": "Walk-in Customer"},
			"lines": lines or [line("Test Item A", 2, 50), line("Test Item B", 1, 25.5)]}
		for i, ln in enumerate(d["lines"], 1):
			ln["id"] = i
		d.update(k)
		return d

	out = []

	def add(key, label, kind, d=None, optional=False):
		ok = std_ok if kind == "standard" else simp_ok
		out.append({"key": key, "label": label, "optional": optional, "skip": None if ok else _("this device does not issue {0} invoices").format(
			_("standard") if kind == "standard" else _("simplified")), "doc": d if ok else None})
		return d

	inv = add("std-invoice", _("Standard tax invoice (B2B), 15%"), "standard", doc("standard"))
	add("std-credit", _("Standard credit note"), "standard", doc("standard", "credit", billing_references=[inv["id"]] if inv else [],
		instruction_note="Goods returned damaged", lines=[line("Test Item A", 1, 50)]))
	add("std-debit", _("Standard debit note"), "standard", doc("standard", "debit", billing_references=[inv["id"]] if inv else [],
		instruction_note="Price corrected upwards", lines=[line("Price difference", 1, 10)]))
	sinv = add("simp-invoice", _("Simplified invoice (B2C), 15%"), "simplified", doc("simplified"))
	add("simp-credit", _("Simplified credit note"), "simplified", doc("simplified", "credit", billing_references=[sinv["id"]] if sinv else [],
		instruction_note="Goods returned by the customer", lines=[line("Test Item B", 1, 25.5)]))
	add("simp-debit", _("Simplified debit note"), "simplified", doc("simplified", "debit", billing_references=[sinv["id"]] if sinv else [],
		instruction_note="Delivery charge added", lines=[line("Delivery", 1, 15)]))
	add("std-export", _("Export of goods, zero rated (VATEX-SA-32)"), "standard", doc("standard", flags={"export": 1}, buyer=FOREIGN_BUYER,
		lines=[line("Exported Goods", 3, 200, "Z", code="VATEX-SA-32")]))
	add("std-zero", _("Zero rated domestic supply: medicines (VATEX-SA-35)"), "standard", doc("standard", lines=[line("Medicine", 5, 40, "Z", code="VATEX-SA-35")]))
	add("std-exempt", _("Exempt supply: financial services (VATEX-SA-29)"), "standard", doc("standard", lines=[line("Financing fee", 1, 500, "E", code="VATEX-SA-29")]))
	add("std-mixed", _("Mixed VAT categories: 15%, zero rated and exempt lines"), "standard", doc("standard", lines=[
		line("Standard Item", 2, 100), line("Medicine", 1, 60, "Z", code="VATEX-SA-35"), line("Financing fee", 1, 80, "E", code="VATEX-SA-29")]))
	add("std-allow-charge", _("Invoice discount (reason 95) and freight charge (reason FC)"), "standard", doc("standard",
		allowances=[{"amount": 10, "category": "S", "percent": 15, "reason": "Discount", "reason_code": "95"}],
		charges=[{"amount": 20, "category": "S", "percent": 15, "reason": "Freight", "reason_code": "FC"}]))
	add("std-price-discount", _("Item price discount (list price and discount on the line)"), "standard", doc("standard",
		lines=[line("Discounted Item", 2, 45, gross_price=50)]))
	add("std-line-reasons", _("Item discounts with a reason code per line (95 Discount, 100 Special rebate)"), "standard", doc("standard", lines=[
		line("Discounted Item", 2, 90, gross_price=100, discount_reason_code="95", discount_reason="Discount"),
		line("Rebated Item", 3, 40, gross_price=50, discount_reason_code="100", discount_reason="Special rebate")]))
	add("std-doc-discount-mixed", _("Invoice discount split across VAT categories (15% and zero rated)"), "standard", doc("standard",
		lines=[line("Standard Item", 2, 100), line("Medicine", 2, 50, "Z", code="VATEX-SA-35")],
		allowances=[{"amount": 20, "category": "S", "percent": 15, "reason": "Discount", "reason_code": "95"},
			{"amount": 10, "category": "Z", "percent": 0, "reason": "Discount", "reason_code": "95", "exemption_code": "VATEX-SA-35"}]))
	adv = add("std-advance", _("Advance payment invoice (type 386)"), "standard", doc("standard", "prepayment", lines=[line("Advance payment", 1, 100)]))
	add("std-final", _("Final invoice deducting the advance"), "standard", doc("standard", lines=[line("Contract works", 1, 300)],
		prepayments=[{"id": adv["id"], "uuid": adv["uuid"], "issue_date": adv["issue_date"], "issue_time": adv["issue_time"], "taxable": 100,
			"category": "S", "percent": 15}] if adv else []))
	add("std-summary", _("Summary invoice for a supply period"), "standard", doc("standard", flags={"summary": 1},
		supply_date=(now - datetime.timedelta(days=6)).strftime("%Y-%m-%d"), supply_end_date=date))
	add("std-nominal", _("Nominal (deemed) supply"), "standard", doc("standard", flags={"nominal": 1}, lines=[line("Goods for own use", 1, 120)]))
	add("std-retention", _("Invoice with a retention note and PO / contract references"), "standard", doc("standard",
		note="Retention 10% SAR 13.80 withheld until 2027-06-30. / محتجز ضمان 10% SAR 13.80 حتى 2027-06-30.",
		order_reference="PO-TEST-1", contract_reference="CT-TEST-1"))
	add("std-usd", _("Standard invoice in US dollars (VAT also in SAR)"), "standard", doc("standard", currency="USD", conversion_rate=3.75,
		lines=[line("Consulting", 4, 100)]))
	add("std-self-billed", _("Self-billed invoice (buyer issues it for the supplier)"), "standard", doc("standard", flags={"self_billed": 1},
		seller=TEST_SUPPLIER, buyer={k: seller.get(k) for k in ("name", "vat", "street", "building_no", "additional_no", "district", "city", "postal_code", "country")}),
		optional=True)
	return out


def summarize(results: list) -> dict:
	"""Counts and verdict of a finished run (pure). Optional scenarios do not fail the run."""
	c = {"passed": 0, "warnings": 0, "failed": 0, "skipped": 0, "optional_failed": 0}
	for r in results:
		if r["status"] == "Skipped":
			c["skipped"] += 1
		elif r["status"] in ACCEPTED:
			c["passed"] += 1
			if "Warnings" in r["status"]:
				c["warnings"] += 1
		elif r.get("optional"):
			c["optional_failed"] += 1
		else:
			c["failed"] += 1
	c["ready"] = c["failed"] == 0 and c["passed"] > 0
	return c


# ------------------------------------------------------------------ site
@frappe.whitelist()
def start(device: str) -> str:
	"""Start a test run on a Simulation or Sandbox device; returns the Fatoora Test Run name."""
	frappe.only_for(("System Manager", "Fatoora Manager"))
	dev = frappe.get_doc("Fatoora Device", device)
	if dev.environment == "Production":
		frappe.throw(_("Test runs are only for Simulation or Sandbox devices. Invoices sent with a Production device are real tax invoices."))
	if dev.status != "Active":
		frappe.throw(_("Connect the device to ZATCA first (status: {0}).").format(_(dev.status)))
	run = frappe.get_doc({"doctype": "Fatoora Test Run", "device": dev.name, "company": dev.company, "environment": dev.environment,
		"status": "Running", "started_on": now_datetime()})
	run.insert(ignore_permissions=True)
	frappe.db.commit()
	frappe.enqueue("neotec_fatoora.fatoora.testkit.execute", queue="long", timeout=1800, run_name=run.name, enqueue_after_commit=True)
	return run.name


def execute(run_name: str):
	from .mapper import seller_from_device
	from .utils import device_credentials
	from .zatca import rules, signer, ubl
	from .zatca.api_client import ZatcaClient, interpret, messages
	from .zatca.constants import INITIAL_PIH

	run = frappe.get_doc("Fatoora Test Run", run_name)
	dev = frappe.get_doc("Fatoora Device", run.device)
	results = []
	try:
		if dev.environment == "Production":
			raise frappe.ValidationError(_("Production devices cannot run tests"))
		token, secret, key = device_credentials(dev)
		client = ZatcaClient(dev.environment)
		for sc in build_scenarios(seller_from_device(dev), dev.invoice_types or "1100"):
			row = {"scenario": sc["label"], "key": sc["key"], "optional": cint(sc["optional"])}
			if sc["skip"]:
				results.append(dict(row, status="Skipped", errors=sc["skip"]))
				continue
			d = sc["doc"]
			row.update(kind=_("Standard") if d["type"] == "standard" else _("Simplified"), document=d["subtype"].title())
			try:
				icv, pih = frappe.db.get_value("Fatoora Device", dev.name, ["icv", "last_invoice_hash"], for_update=True)
				d["icv"], d["pih"] = cint(icv) + 1, pih or INITIAL_PIH
				xml, totals = ubl.build_unsigned(d)
				signed = signer.sign(xml, totals, d, key, token)
				local = [f"{i['code']} {i['message']}" for i in rules.validate(signed["xml"]) if i["level"] == "error"]
				b64 = base64.b64encode(signed["xml"].encode()).decode()
				send = client.clear if d["type"] == "standard" else client.report
				code, data = send(token, secret, signed["invoice_hash"], d["uuid"], b64)
				status = interpret(code, data, "clearance" if d["type"] == "standard" else "reporting")
				msgs = messages(data if isinstance(data, dict) else {})
				frappe.db.set_value("Fatoora Device", dev.name, {"icv": d["icv"], "last_invoice_hash": signed["invoice_hash"]}, update_modified=False)
				row.update(status=status, http_status=code, icv=d["icv"], uuid=d["uuid"],
					errors="\n".join(f"{c} {m}".strip() for c, m in msgs["errors"])[:2000] or (
						"" if status in ACCEPTED else json.dumps(data, ensure_ascii=False)[:1000]),
					warnings="\n".join(f"{c} {m}".strip() for c, m in msgs["warnings"])[:2000],
					local_check="\n".join(local)[:1000])
			except Exception as exc:
				row.update(status="Error", errors=f"{exc.__class__.__name__}: {exc}"[:2000])
			results.append(row)
			frappe.db.commit()
		c = summarize(results)
		run.update({"status": "Completed", "passed": c["passed"], "warnings": c["warnings"], "failed": c["failed"], "skipped": c["skipped"],
			"summary": (_("Ready for Production: every scenario was accepted by ZATCA {0}.").format(dev.environment) if c["ready"]
				else _("{0} scenario(s) not accepted. Open each one for ZATCA's codes, fix the cause and run again.").format(c["failed"]))
				+ (" " + _("{0} optional scenario(s) not accepted.").format(c["optional_failed"]) if c["optional_failed"] else "")})
	except Exception as exc:
		run.update({"status": "Failed", "summary": f"{exc.__class__.__name__}: {exc}"[:1000]})
		frappe.log_error(title=f"ZATCA test run {run_name} failed", message=frappe.get_traceback())
	run.set("results", [])
	for r in results:
		run.append("results", {k: r.get(k) for k in ("scenario", "kind", "document", "icv", "status", "http_status", "errors", "warnings", "local_check", "uuid", "optional")})
	run.finished_on = now_datetime()
	run.flags.ignore_permissions = True
	run.save()
	frappe.db.commit()
	frappe.publish_realtime("fatoora_test_run_done", {"name": run_name}, user=run.owner)
