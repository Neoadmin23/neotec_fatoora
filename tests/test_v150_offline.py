"""v1.5.0: seller details entered once (Company + company address, device overrides), automatic tax setup for
Saudi companies, templates following a replaced VAT account, and the simple-invoice switches."""
import os, sys, types

class Rec(dict):
    __getattr__ = dict.get
DB = {
    ("Company", "TPMC"): Rec(name="TPMC", company_name="Takdim Co", company_name_ar="شركة تقديم", tax_id="310541013900003",
                             cr_number="1010467204", country="Saudi Arabia", abbr="TPMC", fatoora_auto_setup_done=0),
    ("Address", "TPMC-Billing"): Rec(name="TPMC-Billing", address_line1="Olaya St", fatoora_building_no="2122", fatoora_additional_no="6829",
                                    fatoora_district="Al Nada", city="Riyadh", pincode="13317"),
}
fr = types.ModuleType("frappe"); fr._ = lambda s, *a, **k: s; fr.whitelist = lambda *a, **k: (lambda f: f); fr._dict = Rec
fr.get_cached_doc = lambda dt, n=None: DB[(dt, n)]
ADDR = ["TPMC-Billing"]
fr.db = types.SimpleNamespace(sql=lambda q, *a: [[ADDR[0]]] if ADDR else [],
    get_value=lambda dt, n, f, as_dict=False: Rec({k: DB[(dt, n)].get(k) for k in f}) if isinstance(f, list) else DB[(dt, n)].get(f),
    set_value=lambda dt, n, f, v=None, **k: DB[(dt, n)].__setitem__(f, v),
    exists=lambda dt, f=None: dt == "Sales Invoice" and f.get("company") == "OLD",
    get_single_value=lambda dt, f: 1)
class Meta:
    def has_field(self, f): return True
fr.get_meta = lambda dt: Meta()
fr.get_all = lambda dt, filters=None, pluck=None, **k: ["TPMC", "OLD"] if dt == "Company" else []
fr.log_error = lambda *a, **k: None
fr.as_json = lambda x, indent=None: str(x)
COMMENTS = []
fr.get_doc = lambda dt, n: types.SimpleNamespace(add_comment=lambda kind, text: COMMENTS.append(text))
u = types.ModuleType("frappe.utils"); u.cint = lambda x: int(float(x or 0)); fr.utils = u
u.flt = lambda x, p=None: float(x or 0)
for n in ("get_time", "getdate", "nowdate", "add_days", "get_datetime", "now_datetime", "add_to_date", "date_diff", "today", "cstr"): setattr(u, n, lambda *a, **k: None)
sys.modules.update({"frappe": fr, "frappe.utils": u})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from neotec_fatoora.fatoora import seller as S

# 1. a device with nothing filled takes everything from the Company and its address
dev = Rec(company="TPMC", crn_scheme="CRN")
p = S.resolve(dev)
assert p["vat_number"] == "310541013900003" and p["crn"] == "1010467204" and p["seller_name_ar"] == "شركة تقديم"
assert (p["street"], p["building_no"], p["additional_no"], p["district"], p["city"], p["postal_code"]) == ("Olaya St", "2122", "6829", "Al Nada", "Riyadh", "13317")
assert set(p["_source"].values()) == {"company"} and not S.missing(p)
# 2. a branch overrides only its address; placeholders count as empty
p = S.resolve(Rec(company="TPMC", street="King Fahd Rd", building_no="0000", district="Al Malqa"))
assert p["street"] == "King Fahd Rd" and p["_source"]["street"] == "device" and p["building_no"] == "2122" and p["_source"]["building_no"] == "company"
# 3. what is missing says where to fill it
ADDR.clear(); DB[("Company", "TPMC")]["cr_number"] = ""
gaps = dict(S.missing(S.resolve(dev)))
assert gaps["CR number"] == "Company > CR Number" and gaps["Building no"] == "Company address > Building No (ZATCA)" and "VAT number" not in gaps
assert S.missing_message(S.resolve(dev)).startswith("Seller details missing for ZATCA:")
ADDR.append("TPMC-Billing"); DB[("Company", "TPMC")]["cr_number"] = "1010467204"
# 4. the e-invoice seller uses the resolved details
from neotec_fatoora.fatoora import mapper
s = mapper.seller_from_device(dev)
assert s["name"] == "شركة تقديم" and s["vat"] == "310541013900003" and s["postal_code"] == "13317"

# 5. automatic setup: once, Saudi only, no guessing of accounts by name, marked done
from neotec_fatoora.fatoora import autosetup as A, tax_templates as T
CALLS = []
def fake_setup(company, guess=1, **k):
    CALLS.append((company, guess))
    return {"accounts": [{"account": "Output VAT 15% - TPMC"}, {"account": "Input VAT 15% - TPMC"}], "created": [{"doctype": "Sales Taxes and Charges Template", "name": "KSA VAT 15% - TPMC"}],
            "kept": [], "updated": [], "failed": []}
T.run_setup = fake_setup
assert A.needs_setup("TPMC")
A.run("TPMC")
assert CALLS == [("TPMC", 0)] and DB[("Company", "TPMC")]["fatoora_auto_setup_done"] == 1 and "Output VAT 15% - TPMC" in COMMENTS[0]
assert A.run("TPMC") is None and len(CALLS) == 1
DB[("Company", "UAE")] = Rec(name="UAE", country="United Arab Emirates", fatoora_auto_setup_done=0)
assert not A.needs_setup("UAE")
# 6. any company with existing tax setup, devices or invoices is never touched, at upgrade or later
HAS = {("Sales Invoice", "OLD"), ("Fatoora VAT Account", "MAPPED"), ("Sales Taxes and Charges Template", "TPL"), ("Fatoora Device", "DEV"), ("Tax Rule", "RULE")}
fr.db.exists = lambda dt, f=None: dt == "DocType" or (dt, (f or {}).get("company")) in HAS
ALL = ("OLD", "MAPPED", "TPL", "DEV", "RULE", "BLANK")
for c in ALL:
    DB[("Company", c)] = Rec(name=c, country="Saudi Arabia", fatoora_auto_setup_done=0)
fr.get_all = lambda dt, filters=None, pluck=None, **k: [c for c in ALL if not (filters or {}).get("fatoora_auto_setup_done") or DB[("Company", c)]["fatoora_auto_setup_done"]]
A.mark_existing_companies()
# tax settings already defined -> left alone; invoices or a device alone -> still set up
assert [DB[("Company", c)]["fatoora_auto_setup_done"] for c in ALL] == [0, 1, 1, 0, 1, 0]
# companies the 1.5.1 rule skipped for invoices / a device are reopened by the 1.5.2 repair, set-up ones stay closed
DB[("Company", "OLD")]["fatoora_auto_setup_done"] = 1; DB[("Company", "DEV")]["fatoora_auto_setup_done"] = 1
A.repair_skipped()
assert [DB[("Company", c)]["fatoora_auto_setup_done"] for c in ALL] == [0, 1, 1, 0, 1, 0]
# a site that never saved Fatoora Settings: automatic setup counts as on
fr.db.get_single_value = lambda dt, f: None
assert A._enabled()
fr.db.get_single_value = lambda dt, f: 0
assert not A._enabled() and A.needs_setup("BLANK", force=True) and not A.needs_setup("BLANK")
fr.db.get_single_value = lambda dt, f: 1
assert A.existing_setup("MAPPED") == "VAT accounts listed in Fatoora Settings" and A.existing_setup("BLANK") is None
DB[("Company", "TPL")]["fatoora_auto_setup_done"] = 0
COMMENTS.clear()
assert not A.needs_setup("TPL") and DB[("Company", "TPL")]["fatoora_auto_setup_done"] == 1 and "skipped" in COMMENTS[0] and "Nothing was changed" in COMMENTS[0]
assert A.needs_setup("BLANK")
CALLS.clear(); A.run("TPL"); assert CALLS == [], "an already set-up company never reaches the setup"
# 7. find_vat_accounts with guess=0 never picks accounts by name
src = open(T.__file__).read()
assert "if not cint(guess):\n\t\treturn out" in src and "find_vat_accounts(company, guess)" in src

# 8. source checks: device form no longer copies, settings follow replaced accounts, invoices hide advanced fields
R = os.path.join(os.path.dirname(S.__file__), "..")
devjs = open(os.path.join(R, "fatoora", "doctype", "fatoora_device", "fatoora_device.js")).read()
assert "prefill_from_company" not in devjs and "nf_seller_summary" in devjs
assert "_follow_replaced_vat_accounts" in open(os.path.join(R, "fatoora", "doctype", "fatoora_settings", "fatoora_settings.py")).read()
inv = open(os.path.join(R, "public", "js", "fatoora_invoice_form.js")).read()
assert "neotec_fatoora.simple_mode(frm);" in inv
import json
st = {f["fieldname"]: f for f in json.load(open(os.path.join(R, "fatoora", "doctype", "fatoora_settings", "fatoora_settings.json")))["fields"]}
assert st["use_fatoora_print_format"]["default"] == "0" and st["allow_legacy_credit_notes"]["default"] == "1" and st["auto_setup"]["default"] == "1"
assert not st["use_retention"].get("default") and not st["use_advance_invoices"].get("default")
dv = {f["fieldname"]: f for f in json.load(open(os.path.join(R, "fatoora", "doctype", "fatoora_device", "fatoora_device.json")))["fields"]}
assert not any(dv[f].get("reqd") for f in S.FIELDS)
print("ALL OK")
