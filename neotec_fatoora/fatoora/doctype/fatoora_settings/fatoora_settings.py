import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, validate_email_address


class FatooraSettings(Document):
	def validate(self):
		for f in ("alert_recipients", "digest_recipients"):
			for e in [x.strip() for x in (self.get(f) or "").replace(";", ",").split(",") if x.strip()]:
				if not validate_email_address(e):
					frappe.throw(_("{0} is not a valid email address").format(e))
		if cint(self.alert_after_hours) < 1:
			self.alert_after_hours = 1
		if cint(self.alert_after_hours) > 23:
			frappe.msgprint(_("Simplified invoices must reach ZATCA within 24 hours; alert earlier than that."), indicator="orange")
		seen = set()
		for r in self.get("vat_accounts") or []:
			if frappe.db.get_value("Account", r.account, "company") != r.company:
				frappe.throw(_("Row {0}: account {1} does not belong to {2}").format(r.idx, r.account, r.company))
			if (r.company, r.account) in seen:
				frappe.throw(_("Row {0}: {1} is listed twice").format(r.idx, r.account))
			seen.add((r.company, r.account))
		if cint(self.api_log_retention_days) < 7:
			self.api_log_retention_days = 7

	def on_update(self):
		self._follow_replaced_vat_accounts()
		before = self.get_doc_before_save()
		if before and cint(before.enabled) and not cint(self.enabled):
			frappe.msgprint(
				_("Sending to ZATCA is paused. Invoices are still signed and wait as Pending; they are sent when you switch it back on."),
				indicator="orange",
			)


	def _follow_replaced_vat_accounts(self):
		"""When a company's output or input VAT account is replaced here, move our KSA tax templates to the new one."""
		before = self.get_doc_before_save()
		if not before:
			return

		def single(doc):
			out = {}
			for r in doc.get("vat_accounts") or []:
				out.setdefault((r.company, r.vat_type or "Output"), []).append(r.account)
			return {k: v[0] for k, v in out.items() if len(v) == 1}

		old, new = single(before), single(self)
		moved = []
		for key, acc in new.items():
			prev = old.get(key)
			if not prev or prev == acc:
				continue
			company = key[0]
			if frappe.db.get_value("Account", acc, "account_type") not in ("Tax", "Chargeable"):
				frappe.db.set_value("Account", acc, "account_type", "Tax")
			count = 0
			for parent_dt, child_dt, field in (("Sales Taxes and Charges Template", "Sales Taxes and Charges", "account_head"),
					("Purchase Taxes and Charges Template", "Purchase Taxes and Charges", "account_head"),
					("Item Tax Template", "Item Tax Template Detail", "tax_type")):
				filters = {"company": company}
				if frappe.get_meta(parent_dt).has_field("fatoora_tax_category"):
					filters["fatoora_tax_category"] = ["is", "set"]
				parents = frappe.get_all(parent_dt, filters=filters, pluck="name")
				if not parents:
					continue
				for row in frappe.get_all(child_dt, filters={"parenttype": parent_dt, "parent": ["in", parents], field: prev}, pluck="name"):
					frappe.db.set_value(child_dt, row, field, acc, update_modified=False)
					count += 1
			if count:
				moved.append(_("{0}: {1} replaced by {2} in {3} tax template row(s)").format(company, prev, acc, count))
		if moved:
			frappe.msgprint("<br>".join(moved), title=_("ZATCA tax templates updated"), indicator="green")
