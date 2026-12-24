"""Offline checks for v1.4.10: KSA tax template setup on a site where another app already has
templates with the same names and the VAT accounts have no account type. Runs setup() end to end against
a small in-memory stand-in for the site."""
import os, sys, types

DB = {}          # (doctype, name) -> dict
CHILD = []       # child rows: dict with parenttype, parent, and fields
class Rec(dict):
    __getattr__ = dict.get
    def __setattr__(self, k, v): self[k] = v

fr = types.ModuleType("frappe")
fr._ = lambda s, *a, **k: s
fr.whitelist = lambda *a, **k: (lambda f: f)
fr.only_for = lambda *a, **k: None
fr.local = types.SimpleNamespace(message_log=[])
fr.log_error = lambda *a, **k: None
fr.as_json = lambda x, indent=None: str(x)
def throw(msg, *a, **k): raise RuntimeError(msg)
fr.throw = throw
u = types.ModuleType("frappe.utils"); u.cint = lambda x: int(float(x or 0)); u.flt = lambda x, p=None: float(x or 0)
fr.utils = u

def matches(rec, filters):
    for k, v in (filters or {}).items():
        if isinstance(v, list) and v[0] == "like":
            if v[1].strip("%").lower() not in (rec.get(k) or "").lower(): return False
        elif rec.get(k) != v: return False
    return True

def exists(dt, name=None):
    if dt == "DocType": return True
    if isinstance(name, dict): return any(k[0] == dt and matches(r, name) for k, r in DB.items())
    return (dt, name) in DB

def get_value(dt, filters, field, **k):
    if isinstance(filters, str):
        r = DB.get((dt, filters));
        if r is None: return None
        return Rec({f: r.get(f) for f in field}) if isinstance(field, list) else r.get(field)
    for key, r in DB.items():
        if key[0] == dt and matches(r, filters): return r.get(field)

def set_value(dt, name, upd): DB[(dt, name)].update(upd)

SAVEPOINT = {}
def savepoint(sp): SAVEPOINT["snap"] = ({k: dict(v) for k, v in DB.items()}, list(CHILD))
def rollback(save_point=None):
    d, c = SAVEPOINT["snap"]; DB.clear(); DB.update({k: Rec(v) for k, v in d.items()}); CHILD[:] = c
fr.db = types.SimpleNamespace(exists=exists, get_value=get_value, set_value=set_value, savepoint=savepoint, rollback=rollback)

def get_all(dt, filters=None, fields=None, pluck=None, **k):
    rows = [r for r in CHILD if r["_dt"] == dt and matches(r, filters)] + [r for key, r in DB.items() if key[0] == dt and matches(r, filters)]
    return [r.get(pluck) for r in rows] if pluck else [Rec(r) for r in rows]
fr.get_all = get_all

CHILD_DT = {"Sales Taxes and Charges Template": "Sales Taxes and Charges", "Purchase Taxes and Charges Template": "Purchase Taxes and Charges",
            "Item Tax Template": "Item Tax Template Detail"}
class Doc(Rec):
    flags = types.SimpleNamespace()
    def insert(self, **k):
        dt = self["doctype"]
        if dt in CHILD_DT:
            abbr = DB[("Company", self["company"])]["abbr"]
            self["name"] = f"{self['title']} - {abbr}"
            for row in self.get("taxes") or []:
                acc = row.get("account_head") or row.get("tax_type")
                if dt == "Item Tax Template" and DB[("Account", acc)].get("account_type") not in ("Tax", "Chargeable"):
                    raise RuntimeError(f"Item Tax Row must have an account of type Tax: {acc}")
        else:
            self["name"] = self.get("name") or self.get("title") or f"{dt}-{len(DB)}"
        if (dt, self["name"]) in DB: raise RuntimeError("duplicate " + self["name"])
        for row in self.get("taxes") or []:
            CHILD.append(dict(row, _dt=CHILD_DT[dt], parent=self["name"], parenttype=dt))
        DB[(dt, self["name"])] = Rec({k: v for k, v in self.items() if k != "taxes"})
        return self
    def save(self): DB[(self["doctype"], self["name"])].update(self)
fr.get_doc = lambda values, name=None: Doc(values) if isinstance(values, dict) else Doc(DB[(values, name)], doctype=values, name=name)
fr.get_cached_doc = lambda dt, name: Rec(DB[(dt, name)])
fr.get_cached_value = lambda dt, name, f: DB[(dt, name)].get(f)
class Single(Rec):
    flags = types.SimpleNamespace()
    def append(self, f, row): self.setdefault(f, []).append(Rec(row))
    def save(self): pass
SETTINGS = Single(vat_accounts=[Rec(company="TPMC Co", account="230002 - Output Vat @ 15% - TPMC", vat_type="Output"),
                                Rec(company="TPMC Co", account="150101 - Input Vat @15% - TPMC", vat_type="Input")])
fr.get_single = lambda dt: SETTINGS
for r in SETTINGS.vat_accounts:
    CHILD.append(dict(r, _dt="Fatoora VAT Account", parent="Fatoora Settings"))
class Meta:
    def has_field(self, f): return f in ("fatoora_tax_category", "fatoora_exemption_code", "tax_category", "is_default", "company")
fr.get_meta = lambda dt: Meta()
sys.modules.update({"frappe": fr, "frappe.utils": u})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from neotec_fatoora.fatoora import tax_templates as T

# site: company, two VAT accounts with no type, another app's templates on its own account
DB[("Company", "TPMC Co")] = Rec(name="TPMC Co", abbr="TPMC", cost_center="Main - TPMC")
for n in ("230002 - Output Vat @ 15% - TPMC", "150101 - Input Vat @15% - TPMC", "VAT 15% - TPMC"):
    DB[("Account", n)] = Rec(name=n, company="TPMC Co", account_type="", is_group=0, root_type="Liability")
DB[("Account", "VAT 15% - TPMC")]["account_type"] = "Tax"
for dt, title in (("Sales Taxes and Charges Template", "KSA VAT 15%"), ("Item Tax Template", "KSA VAT 15%")):
    Doc(doctype=dt, title=title, company="TPMC Co", is_default=1,
        taxes=[{"account_head": "VAT 15% - TPMC", "tax_type": "VAT 15% - TPMC", "rate": 15, "tax_rate": 15}]).insert()
DB[("Account", "VAT 15% - TPMC")]["account_type"] = "Tax"

# pure helpers
assert T.is_foreign({"VAT 15% - TPMC"}, "230002", "150101") and not T.is_foreign({"230002"}, "230002", "150101") and not T.is_foreign(set(), "a", "b")

dry = T.setup("TPMC Co", dry_run=1)
assert len(dry["created"]) == 30, len(dry["created"])
assert any("will be set to Tax" in n for n in dry["notes"])
rep = T.setup("TPMC Co")
assert not rep["failed"], rep["failed"]
assert len(rep["created"]) == 30, len(rep["created"])
names = {c["name"] for c in rep["created"]}
assert "KSA VAT 15% (ZATCA) - TPMC" in names and "KSA VAT 15% - TPMC" not in names
assert DB[("Account", "230002 - Output Vat @ 15% - TPMC")]["account_type"] == "Tax"
assert DB[("Sales Taxes and Charges Template", "KSA VAT 15% - TPMC")].get("fatoora_tax_category") is None, "the other app's template is untouched"
assert sum("another app" in n for n in rep["notes"]) == 2
assert rep["rules"] and rep["rules"][0]["created"] == 1
# running again creates nothing new and fails nothing
again = T.setup("TPMC Co")
assert not again["failed"] and not again["created"] and len(again["kept"]) + len(again["updated"]) == 30, (again["created"], again["failed"])
# a fresh company with nothing set up: the automatic path (guess=0) creates both accounts, maps them, makes all templates
DB[("Company", "NEW Co")] = Rec(name="NEW Co", abbr="NEW", cost_center="Main - NEW")
DB[("Account", "Duties and Taxes - NEW")] = Rec(name="Duties and Taxes - NEW", company="NEW Co", account_type="Tax", is_group=1, root_type="Liability")
DB[("Account", "VAT 15% old - NEW")] = Rec(name="VAT 15% old - NEW", account_name="VAT Output old", company="NEW Co", account_type="Tax", is_group=0)
_insert = Doc.insert
def insert_account(self, **k):
    if self.get("doctype") == "Account":
        self["name"] = f"{self['account_name']} - NEW"; DB[("Account", self["name"])] = Rec(self); return self
    return _insert(self, **k)
Doc.insert = insert_account
new = T.run_setup("NEW Co", guess=0)
assert not new["failed"], new["failed"]
assert [a["account"] for a in new["accounts"]] == ["Output VAT 15% - NEW", "Input VAT 15% - NEW"], new["accounts"]
assert all(a["created"] for a in new["accounts"]) and len(new["created"]) == 30
assert {r.account for r in SETTINGS.vat_accounts if r.company == "NEW Co"} == {"Output VAT 15% - NEW", "Input VAT 15% - NEW"}
assert DB[("Sales Taxes and Charges Template", "KSA VAT 15% - NEW")].get("is_default") == 1
print("ALL OK")
