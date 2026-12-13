"""Install / migrate: roles, custom fields, Saudi units, settings. Idempotent."""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from neotec_fatoora.fatoora.zatca.constants import PAYMENT_MEANS

ROLES = {"Fatoora Manager": 1, "Fatoora User": 1}

# apps that already contain this ZATCA engine (same DocTypes and fields)
CONFLICTING_APPS = ("neotec_saas",)

VATEX_OPTIONS = "\n" + "\n".join(
	[
		"VATEX-SA-29", "VATEX-SA-29-7", "VATEX-SA-30", "VATEX-SA-32", "VATEX-SA-33", "VATEX-SA-34-1", "VATEX-SA-34-2",
		"VATEX-SA-34-3", "VATEX-SA-34-4", "VATEX-SA-34-5", "VATEX-SA-35", "VATEX-SA-36", "VATEX-SA-EDU", "VATEX-SA-HEA",
		"VATEX-SA-MLTRY", "VATEX-SA-OOS",
	]
)


def before_install():
	clash = [a for a in CONFLICTING_APPS if a in frappe.get_installed_apps()]
	if clash:
		frappe.throw(
			_("{0} is installed on this site and already includes ZATCA e-invoicing. Use it instead of Neotec Fatoora.").format(", ".join(clash))
		)


def after_install():
	after_migrate()


def after_migrate():
	ensure_roles()
	ensure_fatoora_fields()
	ensure_settings()
	frappe.db.commit()


def ensure_roles():
	for role, desk in ROLES.items():
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": desk}).insert(ignore_permissions=True)


def ensure_settings():
	from neotec_fatoora.fatoora.monitor import other_zatca_apps

	others = ", ".join(other_zatca_apps()) or None
	if frappe.db.get_single_value("Fatoora Settings", "other_zatca_apps") != others:
		frappe.db.set_single_value("Fatoora Settings", "other_zatca_apps", others)
	if not frappe.db.get_single_value("Fatoora Settings", "health_status"):
		s = frappe.get_single("Fatoora Settings")
		s.flags.ignore_mandatory = True
		s.save(ignore_permissions=True)  # stores the field defaults


def _invoice_fields():
	return [
		{"fieldname": "fatoora_section", "fieldtype": "Section Break", "label": "ZATCA E-Invoicing", "collapsible": 1, "insert_after": "remarks"},
		{"fieldname": "fatoora_invoice_type", "fieldtype": "Select", "label": "ZATCA Invoice Type", "options": "Auto\nStandard\nSimplified", "default": "Auto", "insert_after": "fatoora_section", "no_copy": 1},
		{"fieldname": "fatoora_payment_means", "fieldtype": "Select", "label": "ZATCA Payment Means", "options": "\n" + "\n".join(PAYMENT_MEANS.keys()), "insert_after": "fatoora_invoice_type"},
		{"fieldname": "fatoora_exemption_code", "fieldtype": "Select", "label": "VAT Exemption Reason (for 0% lines)", "options": VATEX_OPTIONS, "insert_after": "fatoora_payment_means"},
		{"fieldname": "fatoora_reason", "fieldtype": "Small Text", "label": "Credit / Debit Note Reason", "insert_after": "fatoora_exemption_code", "depends_on": "eval:doc.is_return || doc.is_debit_note"},
		{"fieldname": "fatoora_cb", "fieldtype": "Column Break", "insert_after": "fatoora_reason"},
		{"fieldname": "fatoora_status", "fieldtype": "Data", "label": "ZATCA Status", "read_only": 1, "no_copy": 1, "allow_on_submit": 1, "insert_after": "fatoora_cb", "in_standard_filter": 1},
		{"fieldname": "fatoora_uuid", "fieldtype": "Data", "label": "ZATCA UUID", "read_only": 1, "no_copy": 1, "allow_on_submit": 1, "insert_after": "fatoora_status"},
		{"fieldname": "fatoora_invoice", "fieldtype": "Link", "options": "Fatoora Invoice", "label": "ZATCA Record", "read_only": 1, "no_copy": 1, "allow_on_submit": 1, "insert_after": "fatoora_uuid"},
		{"fieldname": "fatoora_qr", "fieldtype": "Long Text", "label": "ZATCA QR", "read_only": 1, "hidden": 1, "no_copy": 1, "allow_on_submit": 1, "insert_after": "fatoora_invoice"},
	]


def ensure_fatoora_fields():
	if not frappe.db.exists("DocType", "Sales Invoice"):
		return
	fields = {
		"Sales Invoice": _invoice_fields(),
		"Address": [
			{"fieldname": "fatoora_building_no", "fieldtype": "Data", "label": "Building No (ZATCA)", "insert_after": "address_line2", "length": 4},
			{"fieldname": "fatoora_district", "fieldtype": "Data", "label": "District (ZATCA)", "insert_after": "fatoora_building_no"},
		],
		"Sales Taxes and Charges Template": _template_fields("tax_category"),
		"Item Tax Template": _template_fields("company"),
		"Customer": [
			{"fieldname": "fatoora_id_scheme", "fieldtype": "Select", "label": "ZATCA Buyer ID Type", "options": "\nNAT\nIQA\nPAS\nCRN\nMOM\nMLS\n700\nSAG\nGCC\nTIN\nOTH", "insert_after": "tax_id"},
			{"fieldname": "fatoora_id_number", "fieldtype": "Data", "label": "ZATCA Buyer ID Number", "insert_after": "fatoora_id_scheme"},
		],
	}
	if frappe.db.exists("DocType", "POS Invoice"):
		fields["POS Invoice"] = _invoice_fields()
	fields["Company"] = [
		{"fieldname": "company_name_ar", "fieldtype": "Data", "label": "Company Name (Arabic)", "insert_after": "company_name", "translatable": 0},
		{"fieldname": "cr_number", "fieldtype": "Data", "label": "Commercial Registration No.", "insert_after": "tax_id"},
		{"fieldname": "cr_expiry", "fieldtype": "Date", "label": "CR Expiry Date", "insert_after": "cr_number"},
	]
	if frappe.db.exists("DocType", "UOM"):
		fields["UOM"] = [
			{"fieldname": "fatoora_unit_code", "fieldtype": "Data", "label": "ZATCA Unit Code (UN/ECE)", "insert_after": "uom_name",
			 "description": "e.g. C62 (one), KGM, LTR, HUR"},
		]
	create_custom_fields(fields, update=True)
	from neotec_fatoora.fatoora.uom import ensure_saudi_uoms

	ensure_saudi_uoms()




def _template_fields(after):
	from neotec_fatoora.fatoora.tax_setup import CATEGORY_OPTIONS

	return [
		{"fieldname": "fatoora_section", "fieldtype": "Section Break", "label": "ZATCA", "insert_after": after, "collapsible": 1},
		{"fieldname": "fatoora_tax_category", "fieldtype": "Select", "label": "ZATCA Tax Category", "options": CATEGORY_OPTIONS,
			"insert_after": "fatoora_section", "description": "Standard 15%, or zero rated / exempt / out of scope with a reason"},
		{"fieldname": "fatoora_exemption_code", "fieldtype": "Select", "label": "ZATCA Exemption Reason", "options": VATEX_OPTIONS,
			"insert_after": "fatoora_tax_category", "depends_on": "eval:doc.fatoora_tax_category && doc.fatoora_tax_category.indexOf('(S)') < 0",
			"description": "Filled on invoices automatically for 0% VAT lines"},
	]
