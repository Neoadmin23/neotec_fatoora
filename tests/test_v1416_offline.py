"""v1.4.16: duplicate 208/409 handling, TIN starts with 3, KSA-2 flags 8/9 with BR-KSA-92, and the ZATCA updates
watch (feed and page parsing, seeding, handled changes)."""
import os, sys, types
from datetime import datetime
fr = types.ModuleType("frappe"); fr._ = lambda s, *a, **k: s; fr.whitelist = lambda *a, **k: (lambda f: f)
u = types.ModuleType("frappe.utils"); u.cint = lambda x: int(float(x or 0)); u.flt = lambda x, p=None: float(x or 0)
u.now_datetime = datetime.now; u.escape_html = lambda s: s
for n in ("get_datetime", "getdate", "nowdate", "add_days", "add_to_date", "date_diff", "today", "time_diff_in_seconds", "get_url", "cstr", "pretty_date", "format_datetime"): setattr(u, n, lambda *a, **k: None)
fr.utils = u
STORE = []
class Doc(dict):
    def insert(self, **k): STORE.append(dict(self)); return self
fr.get_doc = lambda v: Doc(v)
fr.db = types.SimpleNamespace(exists=lambda dt, f: any(r["fingerprint"] == f["fingerprint"] for r in STORE), count=lambda dt, f=None: len(STORE))
sys.modules.update({"frappe": fr, "frappe.utils": u})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from neotec_fatoora.fatoora.zatca import api_client, rules, ubl
from neotec_fatoora.fatoora import watch as W

# 208 / 409
assert api_client.interpret(208, {"clearanceStatus": "CLEARED", "clearedInvoice": "x"}, "clearance") == "Cleared"
assert api_client.interpret(208, {"validationResults": {"status": "WARNING"}}, "clearance") == "Cleared with Warnings"
assert api_client.interpret(409, {}, "reporting") == "Duplicate"
src = open(os.path.join(os.path.dirname(W.__file__), "events.py")).read()
assert 'duplicate = status == "Duplicate" or code == 208' in src and "duplicate check, response" in src
# TIN
assert rules.party_id_problem("TIN", "3123456789") is None and rules.party_id_problem("TIN", "2123456789")
# KSA-2 flags
assert ubl.transaction_code("standard", {"export": 1}) == "0100100"
assert ubl.transaction_code("standard", {"b2g": 1}) == "010000001"
assert ubl.transaction_code("simplified", {"continuous": 1}) == "020000010"
assert rules.re.fullmatch(r"0[12][01]{5}([01]{2})?", "010000001")
from neotec_fatoora.fatoora import scenarios as SC
assert any("BR-KSA-92" in e for e in SC.flag_errors("standard", {"b2g": 1}))
assert not SC.flag_errors("standard", {"b2g": 1, "_contract": True})
assert any("standard" in e for e in SC.flag_errors("simplified", {"b2g": 1, "_contract": True}))
rsrc = open(rules.__file__).read()
assert 'err("BR-KSA-92"' in rsrc and 'err("NF-B2G"' in rsrc

# watch: feed + page parsing
rss = """<rss><channel><item><title><![CDATA[Breaking Change: Checking the duplicate (response codes 208 &amp; 409)]]></title>
<link>https://zatca1.discourse.group/t/breaking-change-checking-the-duplicate-response-codes-208-409/6859</link><pubDate>Thu, 07 Aug 2025 10:00:00 +0000</pubDate></item>
<item><title>Release of SDK 3.5.0</title><link>https://zatca1.discourse.group/t/release-of-sdk-3-5-0/9001</link><pubDate>Mon, 01 Dec 2026 08:00:00 +0000</pubDate></item></channel></rss>"""
items = W.parse_feed(rss)
assert items[0]["title"].endswith("(response codes 208 & 409)") and W.topic_id(items[0]["link"]) == "6859"
page = """<div>Download <a href="/ar/E-Invoicing/SystemsDevelopers/Documents/20230519_ZATCA_Electronic_Invoice_XML_Implementation_Standard_%20vF.pdf">
<span>XML Implementation Standard</span></a></div><span>Last Update: 12 Jan 2026 11:01 AM Saudi Arabia Time</span>"""
p = W.parse_page(page, "https://zatca.gov.sa/en/x.aspx")
assert p["last_update"] == "12 Jan 2026 11:01 AM Saudi Arabia Time"
assert list(p["documents"].values()) == ["XML Implementation Standard"] and list(p["documents"])[0].startswith("https://zatca.gov.sa/ar/")

# watch: first run seeds quietly, handled changes marked; later runs report only what is new
PAGES = {W.FEED[1]: rss, W.PAGES[0][1]: page}
W._get = lambda url: PAGES.get(url)
r1 = W.check()
assert r1["seed"] and r1["new"] == [] and set(r1["failed"]) == {W.PAGES[1][0], W.PAGES[2][0]}
h = [x for x in STORE if x["link"].endswith("/6859")][0]
assert h["status"] == "Handled by the App" and h["handled_in"] == "1.4.16"
assert [x for x in STORE if x["link"].endswith("/9001")][0]["status"] == "Reviewed - No Change Needed"
PAGES[W.FEED[1]] = rss.replace("</channel>", "<item><title>Release of SDK 3.6.0</title><link>https://zatca1.discourse.group/t/release-of-sdk-3-6-0/9100</link><pubDate>Tue, 22 Dec 2026 08:00:00 +0000</pubDate></item></channel>")
PAGES[W.PAGES[0][1]] = page.replace("12 Jan 2026", "20 Dec 2026")
r2 = W.check()
assert not r2["seed"] and sorted(r2["new"]) == sorted(["Release of SDK 3.6.0", "E-Invoice Specifications page updated: 20 Dec 2026 11:01 AM Saudi Arabia Time"]), r2["new"]
assert W.check()["new"] == []
print("ALL OK")
