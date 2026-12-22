"""Offline check for v1.4.5: KSA tax setup creates each template on its own; refusals are listed, not fatal."""
import sys, types
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
class O:
    def __init__(self, **k): self.__dict__.update(k)
    def __getattr__(self, n): return None
    def get(self, k, d=None): return self.__dict__.get(k, d)
class VE(Exception): pass
fr = types.ModuleType("frappe"); fr._ = lambda s, *a, **k: s; fr.whitelist = lambda *a, **k: (lambda f: f)
fr.ValidationError = VE
def throw(m, *a, **k): fr.local.message_log.append({"message": m}); raise VE(m)
fr.throw = throw; fr.only_for = lambda r: None
fr.local = types.SimpleNamespace(message_log=[], fatoora_vat_cache={})
EXIST = {("Company", "TPMC Co"), ("Sales Taxes and Charges Template", "KSA VAT 15% - TPMC"), ("Item Tax Template", "KSA VAT 15% - TPMC"),
         ("DocType", "Sales Taxes and Charges Template"), ("DocType", "Purchase Taxes and Charges Template"), ("DocType", "Item Tax Template"),
         ("DocType", "Tax Rule"), ("DocType", "Tax Category"), ("Account", "1501 - Vat @ 15% - TPMC")}
CREATED, SP = [], []
ACCTYPE = {"1501 - Vat @ 15% - TPMC": ""}  # the other app's VAT account has no account type
def exists(dt, n=None):
    if isinstance(n, dict): return False
    return (dt, n) in EXIST
def get_value(dt, n, f=None, **k):
    if dt == "Account" and f == "company": return "TPMC Co"
    if dt == "Account" and f == "account_type": return ACCTYPE.get(n, "Tax")
    return None
fr.db = types.SimpleNamespace(exists=exists, get_value=get_value, set_value=lambda *a, **k: None,
    savepoint=lambda n: SP.append(("sp", n)), rollback=lambda save_point=None: SP.append(("rb", save_point)))
fr.get_cached_doc = lambda dt, n: O(abbr="TPMC", cost_center="Main - TPMC")
fr.get_meta = lambda dt: types.SimpleNamespace(has_field=lambda f: f != "nothing")
fr.get_all = lambda dt, filters=None, fields=None, pluck=None, **k: (
    [O(account="1501 - Vat @ 15% - TPMC", vat_type="Output")] if dt == "Fatoora VAT Account" else
    ["1501 - Vat @ 15% - TPMC"] if pluck else [])
class Doc(O):
    def __init__(self, **k):
        super().__init__(**k); self.flags = types.SimpleNamespace()
    def insert(self):
        if self.doctype == "Item Tax Template" and any(ACCTYPE.get(r["tax_type"], "Tax") not in ("Tax", "Chargeable") for r in self.taxes):
            fr.throw("Item Tax Row 1 must have account of type Tax or Income or Expense or Chargeable")
        self.name = self.title + " - TPMC" if self.title else "ACC-TAX-RULE-0001"
        CREATED.append((self.doctype, self.name))
    def append(self, f, row): self.__dict__.setdefault(f, []).append(O(**row))
    def save(self): CREATED.append(("Fatoora Settings", "saved"))
fr.get_doc = lambda v, n=None: Doc(**v) if isinstance(v, dict) else Doc(doctype=v, name=n)
fr.get_single = lambda dt: Doc(doctype=dt, vat_accounts=[O(company="TPMC Co", account="1501 - Vat @ 15% - TPMC", vat_type="Output")])
fr.log_error = lambda **k: CREATED.append(("log", k["title"]))
fr.as_json = lambda x, indent=None: str(x)
u = types.ModuleType("frappe.utils"); u.cint = lambda x: int(float(x or 0)); u.flt = float
fr.utils = u
sys.modules.update({"frappe": fr, "frappe.utils": u})
from neotec_fatoora.fatoora import tax_templates as tt
tt._ensure_account = lambda c, n: (f"{n} - TPMC", True)
tt._ensure_tax_category = lambda n: None
tt._existing_note = lambda dt, n, o: "no ZATCA category"
# 1. preview: nothing is written
dry = tt.setup("TPMC Co", dry_run=1)
assert not CREATED and len(dry["created"]) == 28 and len(dry["kept"]) == 2, (len(dry["created"]), len(dry["kept"]))
print("preview:", len(dry["created"]), "to create,", len(dry["kept"]), "kept;", [n[:60] for n in dry["notes"]])
# 2. real run: item templates refused, everything else created
rep = tt.setup("TPMC Co", fill_existing=0)
made = [c for c in CREATED if c[0] in ("Sales Taxes and Charges Template", "Purchase Taxes and Charges Template", "Item Tax Template")]
print("created:", len(made), "failed:", len(rep["failed"]), "kept:", len(rep["kept"]), "rule:", rep["rules"])
print("first failure:", rep["failed"][0]["name"], "->", rep["failed"][0]["error"][:70])
assert len(made) == 14 + 6 and len(rep["failed"]) == 8 and fr.local.message_log == []
assert all(f["doctype"] == "Item Tax Template" for f in rep["failed"])
assert ("log", "KSA tax templates: 8 not created for TPMC Co") in CREATED
print("TAX SETUP OK")
print("ALL OK")
