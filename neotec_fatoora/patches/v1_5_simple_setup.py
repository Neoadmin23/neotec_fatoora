"""v1.5.0: companies that already invoice keep their own tax setup; sites already using advance
invoices or retention keep seeing those fields."""

import frappe


def execute():
	frappe.reload_doc("fatoora", "doctype", "fatoora_settings")
	try:
		after_migrate_fields()
	except Exception:
		pass
	from neotec_fatoora.fatoora.autosetup import enable_used_features, mark_existing_companies

	mark_existing_companies()
	enable_used_features()


def after_migrate_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({"Company": [{"fieldname": "fatoora_auto_setup_done", "fieldtype": "Check", "label": "ZATCA Tax Setup Done",
		"insert_after": "cr_expiry", "read_only": 1, "hidden": 1, "no_copy": 1}]}, update=True)
