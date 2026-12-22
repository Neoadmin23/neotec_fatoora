"""Offline checks for v1.4.7: every scenario of the Simulation test run builds, signs and passes local
validation; skipping and the verdict work."""
import base64, datetime, os, sys, types

fr = types.ModuleType("frappe")
fr._ = lambda s, *a, **k: s
fr.whitelist = lambda *a, **k: (lambda f: f)
u = types.ModuleType("frappe.utils")
u.cint = lambda x: int(float(x or 0))
u.flt = lambda x, p=None: round(float(x or 0), p) if p is not None else float(x or 0)
u.now_datetime = datetime.datetime.now
fr.utils = u
sys.modules.update({"frappe": fr, "frappe.utils": u})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from neotec_fatoora.fatoora.testkit import build_scenarios, summarize
from neotec_fatoora.fatoora.zatca import crypto, rules, signer, ubl
from neotec_fatoora.fatoora.zatca.constants import INITIAL_PIH

key = crypto.generate_private_key_pem()
csr = x509.load_pem_x509_csr(base64.b64decode(crypto.build_csr(key, environment="Simulation", common_name="EGS1", organization="Neotec",
    organization_unit="Riyadh", egs_serial="1-a|2-b|3-c", vat_number="310789713900003", location="Riyadh", industry="Retail")))
ca = ec.generate_private_key(ec.SECP256K1()); now = datetime.datetime.now(datetime.timezone.utc)
cert = (x509.CertificateBuilder().subject_name(csr.subject).issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "CA")]))
        .public_key(csr.public_key()).serial_number(1).not_valid_before(now).not_valid_after(now + datetime.timedelta(days=30)).sign(ca, hashes.SHA256()))
bst = base64.b64encode(base64.b64encode(cert.public_bytes(serialization.Encoding.DER))).decode()
seller = {"name": "شركة تقديم لإدارة المشاريع", "vat": "310789713900003", "crn": "1010619271", "crn_scheme": "CRN", "street": "Al Diyafah",
          "building_no": "4222", "additional_no": "6829", "district": "Al Raed Dist.", "city": "Riyadh", "postal_code": "12352", "country": "SA"}

sc = build_scenarios(seller, "1100")
assert len(sc) == 21 and not any(s["skip"] for s in sc), len(sc)
assert len({s["doc"]["uuid"] for s in sc}) == 21 and len({s["key"] for s in sc}) == 21
pih, xmls = INITIAL_PIH, {}
for i, s in enumerate(sc, 1):
    d = s["doc"]; d["icv"], d["pih"] = i, pih
    x, t = ubl.build_unsigned(d)
    signed = signer.sign(x, t, d, key, bst)
    errs = [f"{e['code']} {e['message']}" for e in rules.validate(signed["xml"]) if e["level"] == "error"]
    assert not errs, (s["key"], errs)
    xmls[s["key"]] = signed["xml"]
    pih = signed["invoice_hash"]
assert 'name="0100100"' in xmls["std-export"] and ">386<" in xmls["std-advance"] and "PrepaidAmount" in xmls["std-final"]
assert 'name="0100001"' in xmls["std-self-billed"] and "USD" in xmls["std-usd"] and "SAR" in xmls["std-usd"]
lr = xmls["std-line-reasons"]
assert "<cbc:AllowanceChargeReasonCode>95</cbc:AllowanceChargeReasonCode>" in lr and "<cbc:AllowanceChargeReasonCode>100</cbc:AllowanceChargeReasonCode>" in lr
assert lr.count("<cbc:AllowanceChargeReason>Special rebate</cbc:AllowanceChargeReason>") == 1
print("SCENARIOS OK", len(sc))

# a standard-only or simplified-only device skips what it cannot issue
std_only = build_scenarios(seller, "1000")
assert {s["key"] for s in std_only if s["skip"]} == {"simp-invoice", "simp-credit", "simp-debit"}
simp_only = build_scenarios(seller, "0100")
assert {s["key"] for s in simp_only if not s["skip"]} == {"simp-invoice", "simp-credit", "simp-debit"}
print("SKIP OK")

ok = [{"status": "Cleared"}, {"status": "Reported with Warnings"}, {"status": "Skipped"}]
assert summarize(ok) == {"passed": 2, "warnings": 1, "failed": 0, "skipped": 1, "optional_failed": 0, "ready": True}
assert summarize(ok + [{"status": "Rejected", "optional": 1}])["ready"], "an optional scenario does not fail the run"
assert not summarize(ok + [{"status": "Rejected"}])["ready"] and not summarize([{"status": "Skipped"}])["ready"]
print("VERDICT OK")

# a restored copy of the site never sends with a Production device
fr.local = types.SimpleNamespace(site="staging.k.frappe.cloud")
pw = types.ModuleType("frappe.utils.password"); pw.decrypt = pw.encrypt = lambda x: x
sys.modules["frappe.utils.password"] = pw
for n in ("add_days", "add_to_date", "getdate", "nowdate", "get_datetime", "get_time"):
    setattr(u, n, lambda *a, **k: None)
from neotec_fatoora.fatoora.utils import site_mismatch
class D(dict):
    get = dict.get
prod = D(name="EGS-00001", environment="Production", connected_on_site="niiksa.k.frappe.cloud")
assert "staging.k.frappe.cloud" in site_mismatch(prod) and "niiksa.k.frappe.cloud" in site_mismatch(prod)
fr.local.site = "niiksa.k.frappe.cloud"
assert site_mismatch(prod) is None, "the production site itself sends"
fr.local.site = "staging.k.frappe.cloud"
assert site_mismatch(D(prod, environment="Simulation")) is None, "test devices may send from any copy"
assert site_mismatch(D(prod, connected_on_site="")) is None, "devices connected before v1.4.7 are bound on migrate"
print("SITE GUARD OK")
print("ALL OK")
