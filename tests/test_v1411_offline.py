"""Offline checks for v1.4.11: living alongside a Phase 1 VAT app : Arabic company name copied
into its field, our Phase 2 QR put into its qr_code field (its old image removed), nothing done when it is
not installed, and the health check no longer flags it."""
import os, sys, types

APPS = ["frappe", "erpnext", "neotec_fatoora", "ksa_vat"]
DB = {("Company", "TPMC"): {"company_name_ar": "شركة تقديم", "company_name_in_arabic": ""},
      ("Sales Invoice", "SINV-1"): {"qr_code": "/files/old-phase1.png"}}
FILES = {"F-OLD": {"file_url": "/files/old-phase1.png", "attached_to_doctype": "Sales Invoice", "attached_to_name": "SINV-1"}}
DELETED = []
class Rec(dict):
    __getattr__ = dict.get
fr = types.ModuleType("frappe")
fr._ = lambda s, *a, **k: s
fr.whitelist = lambda *a, **k: (lambda f: f)
fr.get_installed_apps = lambda: list(APPS)
fr.log_error = lambda *a, **k: None
class Field:
    def __init__(self, t): self.fieldtype = t
class Meta:
    def __init__(self, dt): self.dt = dt
    def has_field(self, f): return (self.dt, f) in {("Company", "company_name_in_arabic"), ("Company", "company_name_ar"), ("Sales Invoice", "qr_code")}
    def get_field(self, f): return Field("Attach Image") if self.has_field(f) else None
fr.get_meta = lambda dt: Meta(dt)
def get_value(dt, name, f):
    r = DB[(dt, name)]
    return tuple(r.get(x) for x in f) if isinstance(f, list) else r.get(f)
def set_value(dt, name, f, v=None, **k): DB[(dt, name)][f] = v
fr.db = types.SimpleNamespace(get_value=get_value, set_value=set_value)
class FileDoc(Rec):
    flags = types.SimpleNamespace()
    def insert(self):
        self["file_url"] = "/files/" + self["file_name"]; FILES["F-NEW"] = dict(self); return self
fr.get_doc = lambda v: FileDoc(v)
fr.get_all = lambda dt, filters=None, pluck=None, **k: [n for n, f in FILES.items() if all(f.get(a) == b for a, b in filters.items())]
fr.delete_doc = lambda dt, name, **k: (DELETED.append(name), FILES.pop(name))
u = types.ModuleType("frappe.utils"); u.cint = lambda x: int(float(x or 0)); fr.utils = u
sys.modules.update({"frappe": fr, "frappe.utils": u})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from neotec_fatoora.fatoora import coexist as C
C.qr_png = lambda qr: b"\x89PNG fake"

# Arabic name: copied once, never overwritten
C.before_insert(Rec(company="TPMC"))
assert DB[("Company", "TPMC")]["company_name_in_arabic"] == "شركة تقديم"
DB[("Company", "TPMC")]["company_name_in_arabic"] = "اسم آخر"
assert not C.copy_arabic_name("TPMC") and DB[("Company", "TPMC")]["company_name_in_arabic"] == "اسم آخر"
class CompanyDoc(Rec):
    meta = Meta("Company")
    def set(self, k, v): self[k] = v
cd = CompanyDoc(company_name_ar="شركة", company_name_in_arabic=None); C.company_validate(cd)
assert cd["company_name_in_arabic"] == "شركة"

# QR: ours replaces the Phase 1 image, which is removed
assert C.put_qr("Sales Invoice", "SINV-1", "AQ1hYmM=")
assert DB[("Sales Invoice", "SINV-1")]["qr_code"] == "/files/zatca-qr-SINV-1.png" and DELETED == ["F-OLD"]
assert not C.put_qr("POS Invoice", "P-1", "AQ1hYmM=") and not C.put_qr("Sales Invoice", "SINV-1", None)

# not installed: nothing happens
APPS.remove("ksa_vat")
DB[("Sales Invoice", "SINV-1")]["qr_code"] = "/files/x.png"
assert not C.put_qr("Sales Invoice", "SINV-1", "AQ1hYmM=") and DB[("Sales Invoice", "SINV-1")]["qr_code"] == "/files/x.png"
assert C.sync_all() == {"companies": 0, "invoices": 0}

# health check no longer counts it
src = open(os.path.join(os.path.dirname(C.__file__), "monitor.py")).read()
assert "if a not in PHASE1_APPS" in src
# a QR copy failure never breaks sending
C.put_qr = lambda *a: 1 / 0
assert C.safe_put_qr("Sales Invoice", "SINV-1", "x") is False
print("ALL OK")
