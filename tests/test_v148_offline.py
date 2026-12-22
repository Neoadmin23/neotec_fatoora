"""Offline checks for v1.4.8: ZATCA fields sit in their own 'ZATCA' tab after the form's last tab."""
import os, sys, types

fr = types.ModuleType("frappe")
fr._ = lambda s, *a, **k: s
fr.whitelist = lambda *a, **k: (lambda f: f)
u = types.ModuleType("frappe.utils")
u.cint = lambda x: int(float(x or 0))
fr.utils = u
cf = types.ModuleType("frappe.custom.doctype.custom_field.custom_field"); cf.create_custom_fields = lambda *a, **k: None
sys.modules.update({"frappe": fr, "frappe.utils": u, "frappe.custom": types.ModuleType("frappe.custom"),
    "frappe.custom.doctype": types.ModuleType("x"), "frappe.custom.doctype.custom_field": types.ModuleType("y"),
    "frappe.custom.doctype.custom_field.custom_field": cf})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import neotec_fatoora.install as ins

def check(dt, fields, existing):
    out = ins.in_zatca_tab(dt, fields, existing)
    names = [f["fieldname"] for f in out]
    assert out[0]["fieldtype"] == "Tab Break" and out[0]["label"] == "ZATCA", out[0]
    std = [n for n in existing if not n.startswith("fatoora_") and n not in ins.OWN_PLAIN_FIELDS]
    assert out[0]["insert_after"] == std[-1], (dt, out[0]["insert_after"])
    for i, f in enumerate(out[1:], 1):
        assert f["insert_after"] in names[:i], (dt, f["fieldname"], f["insert_after"])   # anchored inside the tab only
    assert names[1:] == [f["fieldname"] for f in fields], "order kept"
    return out

# Sales Invoice: standard fields end in another tab; old ZATCA fields already present must not be the anchor
si_existing = ["customer", "items", "remarks", "fatoora_section", "fatoora_reason", "connections_tab", "custom_other_app"]
out = check("Sales Invoice", ins._invoice_fields() + ins._retention_fields(), si_existing)
assert out[0]["insert_after"] == "custom_other_app"
by = {f["fieldname"]: f for f in out}
assert by["fatoora_section"]["insert_after"] == "fatoora_tab" and not by["fatoora_section"].get("collapsible")
assert by["fatoora_retention_section"]["insert_after"] == "fatoora_prepayments"
check("Purchase Invoice", ins._purchase_fields(), ["supplier", "items", "remarks", "more_info_tab", "is_opening"])
cust = [{"fieldname": "fatoora_customer_name_ar", "fieldtype": "Data", "insert_after": "customer_name"},
        {"fieldname": "fatoora_buyer_type", "fieldtype": "Select", "insert_after": "tax_id"},
        {"fieldname": "fatoora_id_scheme", "fieldtype": "Select", "insert_after": "fatoora_buyer_type"},
        {"fieldname": "fatoora_id_number", "fieldtype": "Data", "insert_after": "fatoora_id_scheme"}]
out = check("Customer", cust, ["customer_name", "tax_id", "portal_users_tab", "portal_users"])
assert [f["insert_after"] for f in out] == ["portal_users", "fatoora_tab", "fatoora_customer_name_ar", "fatoora_buyer_type", "fatoora_id_scheme"]
comp = [{"fieldname": "company_name_ar", "fieldtype": "Data", "insert_after": "company_name"},
        {"fieldname": "cr_number", "fieldtype": "Data", "insert_after": "tax_id"}]
out = check("Company", comp, ["company_name", "tax_id", "dashboard_tab", "company_name_ar", "cr_number"])
assert out[0]["insert_after"] == "tax_id" or out[0]["insert_after"] == "dashboard_tab"
print("TABS OK")
print("ALL OK")
