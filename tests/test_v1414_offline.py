"""v1.4.14: the accepted e-invoice XML is attached to the invoice (cleared XML for standard, signed for
simplified), an earlier copy is replaced, nothing is attached before acceptance, and older invoices can be done."""
import os, sys, types
FILES = {}
class Rec(dict):
    __getattr__ = dict.get
fr = types.ModuleType("frappe"); fr._ = lambda s, *a, **k: s; fr.whitelist = lambda *a, **k: (lambda f: f)
fr.log_error = lambda *a, **k: None
def throw(m, *a, **k): raise RuntimeError(m)
fr.throw = throw
LOGS = {}
fr.get_doc = lambda v, n=None: LOGS[n] if n else FileDoc(v)
class FileDoc(Rec):
    def insert(self, **k):
        self["file_url"] = "/private/files/" + self["file_name"]; FILES[f"F{len(FILES)+1}"] = self; return self
def get_all(dt, filters=None, pluck=None, fields=None, **k):
    if dt == "File":
        return [n for n, f in FILES.items() if all(f.get(a) == b for a, b in filters.items())]
    return [Rec(name=n, reference_doctype=l.reference_doctype, reference_name=l.reference_name) for n, l in LOGS.items() if l.status in filters["status"][1]]
fr.get_all = get_all
fr.delete_doc = lambda dt, n, **k: FILES.pop(n)
fr.db = types.SimpleNamespace(set_value=lambda *a, **k: None, exists=lambda dt, f: any(
    x.get("attached_to_name") == f["attached_to_name"] and x.get("file_name") in f["file_name"][1] for x in FILES.values()))
sys.modules["frappe"] = fr
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from neotec_fatoora.fatoora import xml_store as X

LOGS["FI1"] = Rec(name="FI1", status="Cleared", reference_doctype="Sales Invoice", reference_name="SI1", cleared_xml="<Invoice>cleared</Invoice>", signed_xml="<Invoice>signed</Invoice>")
LOGS["FI2"] = Rec(name="FI2", status="Reported", reference_doctype="Sales Invoice", reference_name="SI2", cleared_xml=None, signed_xml="<Invoice>signed</Invoice>")
LOGS["FI3"] = Rec(name="FI3", status="Pending", reference_doctype="Sales Invoice", reference_name="SI3", signed_xml="<Invoice/>")
assert X.attach_to_invoice("FI1") == "/private/files/SI1-zatca-cleared.xml"
assert X.attach_to_invoice("FI1") and sum(f["attached_to_name"] == "SI1" for f in FILES.values()) == 1, "earlier copy replaced"
f1 = [f for f in FILES.values() if f["attached_to_name"] == "SI1"][0]
assert f1["content"] == b"<Invoice>cleared</Invoice>" and f1["is_private"] == 1
assert X.attach_to_invoice("FI3") is None
assert X.attach_missing() == 1 and any(f["file_name"] == "SI2-zatca-reported.xml" and f["content"] == b"<Invoice>signed</Invoice>" for f in FILES.values())
assert X.attach_missing() == 0
src = open(os.path.join(os.path.dirname(X.__file__), "events.py")).read()
assert 'if vals["status"] in FINAL_OK:' in src and "attach_to_invoice(fi.name)" in src
print("ALL OK")
