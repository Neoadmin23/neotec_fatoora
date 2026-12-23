"""v1.4.13: ZATCA stamp on invoice forms. Server data for each status (accepted date, warnings, reason) and
the script pieces that draw it."""
import os, re, sys, types
fr = types.ModuleType("frappe"); fr._ = lambda s, *a, **k: s; fr.whitelist = lambda *a, **k: (lambda f: f)
u = types.ModuleType("frappe.utils")
for n in ("cint", "flt"): setattr(u, n, lambda x, *a: int(float(x or 0)))
for n in ("add_to_date", "now_datetime", "get_datetime", "time_diff_in_seconds", "format_datetime", "pretty_date"): setattr(u, n, lambda *a, **k: None)
fr.utils = u
sys.modules.update({"frappe": fr, "frappe.utils": u})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from neotec_fatoora.fatoora import syncinfo as S

class Rec(dict):
    __getattr__ = dict.get
    def check_permission(self, p): pass
LOGS = {}
INV = {}
fr.get_doc = lambda dt, name: (INV if dt != "Fatoora Invoice" else LOGS)[name]
fr.db = types.SimpleNamespace(exists=lambda dt, n: n in LOGS)
NOTES = []
S.note = lambda *a, **k: NOTES.append(a)
S.diagnose = lambda fi: fi.get("_why")

def run(status, **fi):
    LOGS["FI"] = Rec(status=status, invoice_kind="Standard", accepted_on="2026-12-20 10:00:00", reference_doctype="Sales Invoice", reference_name="SI", **fi)
    INV["SI"] = Rec(docstatus=1, fatoora_status=status, fatoora_invoice="FI")
    return S.stamp("Sales Invoice", "SI")

r = run("Cleared"); assert r["status"] == "Cleared" and r["on"] and not r["reason"]
r = run("Reported with Warnings", zatca_messages="WARNING BR-KSA-08: seller address\n\nWARNING BR-KSA-63"); assert r["warnings"] == ["WARNING BR-KSA-08: seller address", "WARNING BR-KSA-63"]
r = run("Rejected", _why="BR-KSA-40: buyer VAT", sync_note="old"); assert r["reason"] == "BR-KSA-40: buyer VAT" and NOTES
r = run("Pending", sync_note="waiting for the next run"); assert r["reason"] == "waiting for the next run"
INV["S2"] = Rec(docstatus=1, fatoora_status=None, fatoora_invoice=None, fatoora_message="No ZATCA device for this company")
assert S.stamp("Sales Invoice", "S2")["reason"] == "No ZATCA device for this company"

js = open(os.path.join(os.path.dirname(S.__file__), "..", "public", "js", "fatoora_invoice_form.js"), encoding="utf-8").read()
for status in ("Cleared", "Cleared with Warnings", "Reported", "Reported with Warnings", "Pending", "Failed", "Rejected", "Phase 1"):
    assert f'"{status}": [' in js, status
assert "neotec_fatoora.show_stamp(frm);" in js and "syncinfo.stamp" in js and "why not synced" not in js
print("ALL OK")
