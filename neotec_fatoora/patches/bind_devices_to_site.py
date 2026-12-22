"""v1.4.7: remember which site each connected device belongs to, so a restored copy never sends."""

import frappe


def execute():
	if not frappe.db.has_column("Fatoora Device", "connected_on_site"):
		return
	frappe.db.sql("""update `tabFatoora Device` set connected_on_site = %s
		where status = 'Active' and ifnull(connected_on_site, '') = ''""", frappe.local.site)
