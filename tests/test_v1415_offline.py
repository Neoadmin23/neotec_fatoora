"""v1.4.15: Print PDF/A-3. The XML is embedded as text/xml (escaped correctly), with /AF and PDF/A-3 metadata;
print format, letter head and language reach the print; the user's language is restored; attach or download."""
import io, os, sys, types
from pypdf import PdfReader, PdfWriter

def blank_pdf():
    w = PdfWriter(); w.add_blank_page(width=200, height=200); b = io.BytesIO(); w.write(b); return b.getvalue()

class Rec(dict):
    __getattr__ = dict.get
CALLS, FILES, CACHE = [], {}, {}
fr = types.ModuleType("frappe"); fr._ = lambda s, *a, **k: s; fr.whitelist = lambda *a, **k: (lambda f: f)
fr.local = types.SimpleNamespace(lang="en", response={})
fr.local.response = Rec()
def throw(m, *a, **k): raise RuntimeError(m)
fr.throw = throw
fr.log_error = lambda *a, **k: None
DOCS = {("Sales Invoice", "SI1"): Rec(name="SI1", fatoora_invoice="FI1", company="C"), ("Fatoora Invoice", "FI1"): Rec(name="FI1", cleared_xml="<Invoice>ok</Invoice>")}
class FileDoc(Rec):
    def insert(self, **k):
        self["file_url"] = "/private/files/" + self["file_name"]; FILES[self["file_name"]] = self; return self
fr.get_doc = lambda a, b=None: DOCS[(a, b)] if b else FileDoc(a)
def get_print(dt, name, print_format=None, as_pdf=False, letterhead=None, no_letterhead=0):
    CALLS.append(dict(fmt=print_format, lh=letterhead, nolh=no_letterhead, lang=fr.local.lang)); return blank_pdf()
fr.get_print = get_print
fr.db = types.SimpleNamespace(exists=lambda dt, n=None: True, get_value=lambda *a, **k: None, set_value=lambda *a, **k: None)
fr.get_meta = lambda dt: Rec(default_print_format=None, has_field=lambda f: False)
fr.get_all = lambda *a, **k: []
fr.delete_doc = lambda *a, **k: None
PERM = {"write": True}
fr.has_permission = lambda dt, ptype="read", name=None, throw=False: PERM.get(ptype, True)
fr.generate_hash = lambda length=10: "k" * length
fr.cache = lambda: types.SimpleNamespace(set_value=lambda k, v, expires_in_sec=None: CACHE.__setitem__(k, v), get_value=lambda k: CACHE.get(k))
sys.modules["frappe"] = fr
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from neotec_fatoora.fatoora import pdf as P
from neotec_fatoora.fatoora.zatca import pdfa3

out = P.build("Sales Invoice", "SI1", "My Format", "LH Arabic", "ar")
assert CALLS[-1] == dict(fmt="My Format", lh="LH Arabic", nolh=0, lang="ar") and fr.local.lang == "en"
r = PdfReader(io.BytesIO(out))
assert pdfa3.read_embedded(out) == {"SI1.xml": b"<Invoice>ok</Invoice>"}
root = r.trailer["/Root"]
assert "/AF" in root and b"<pdfaid:part>3</pdfaid:part>" in root["/Metadata"].get_object().get_data()
spec = root["/AF"][0].get_object()
assert spec["/AFRelationship"] == "/Alternative"
assert spec["/EF"]["/F"].get_object()["/Subtype"] == "/text/xml", spec["/EF"]["/F"].get_object()["/Subtype"]
assert b"/text#2Fxml" in out and b"#232F" not in out

m = P.make("Sales Invoice", "SI1", None, None, "en", 1, 1)
assert m == {"file_url": "/private/files/SI1-zatca.pdf"} and CALLS[-1]["nolh"] == 1
PERM["write"] = False
m = P.make("Sales Invoice", "SI1", None, None, "en", 0, 1)
assert m["download"].startswith("/api/method/neotec_fatoora.fatoora.pdf.fetch?doctype=Sales+Invoice&name=SI1&key=")
P.fetch("Sales Invoice", "SI1", "k" * 16)
assert fr.local.response.filename == "SI1-zatca.pdf" and fr.local.response.filecontent[:4] == b"%PDF"
print("ALL OK")
