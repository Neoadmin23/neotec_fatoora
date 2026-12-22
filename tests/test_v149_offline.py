"""Offline checks for v1.4.9: a reason code on each discounted line, the line reason lookup order
(own field -> NeoCharges reason -> invoice reason -> 95), bad codes refused, the VAT-inclusive rounding rows,
and the item reason field."""
import datetime, os, sys, types

fr = types.ModuleType("frappe")
fr._ = lambda s, *a, **k: s
fr.whitelist = lambda *a, **k: (lambda f: f)
u = types.ModuleType("frappe.utils")
u.cint = lambda x: int(float(x or 0))
u.flt = lambda x, p=None: round(float(x or 0), p) if p is not None else float(x or 0)
u.now_datetime = datetime.datetime.now
for n in ("date_diff", "get_datetime", "getdate", "get_time", "nowdate", "add_days", "today", "now", "cstr", "get_url"):
    setattr(u, n, lambda *a, **k: None)
fr.utils = u
REASON_DOCS = {"ND-REBATE": {"reason_code": "100", "reason_text_en": "Special rebate"}, "ND-ODD": {"reason_code": "", "reason_text_en": "Loyalty"}}
fr.db = types.SimpleNamespace(exists=lambda dt, name=None: dt == "DocType" and name == "NeoDiscount Reason")
fr.get_cached_doc = lambda dt, name=None: REASON_DOCS[name]
cf = types.ModuleType("cf"); cf.create_custom_fields = lambda *a, **k: None
sys.modules.update({"frappe": fr, "frappe.utils": u, "frappe.custom": types.ModuleType("a"), "frappe.custom.doctype": types.ModuleType("b"),
    "frappe.custom.doctype.custom_field": types.ModuleType("c"), "frappe.custom.doctype.custom_field.custom_field": cf})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from neotec_fatoora.fatoora import mapper, precheck
from neotec_fatoora.fatoora.zatca import rules, ubl
from neotec_fatoora.fatoora.testkit import build_scenarios
import neotec_fatoora.install as ins


class Row(dict):
    __getattr__ = dict.get


inv = Row(fatoora_discount_reason="")
# 1. lookup order
assert mapper.line_discount_reason(inv, Row(fatoora_line_discount_reason="65 - Production error discount", custom_nd_reason="ND-REBATE")) == ("65", "Production error discount")
assert mapper.line_discount_reason(inv, Row(custom_nd_reason="ND-REBATE")) == ("100", "Special rebate")
assert mapper.line_discount_reason(Row(fatoora_discount_reason="64 - Special agreement"), Row()) == ("64", "Special agreement")
assert mapper.line_discount_reason(inv, Row()) == ("95", "Discount")
assert mapper.line_discount_reason(inv, Row(custom_nd_reason="ND-ODD")) == ("95", "Discount"), "NeoCharges reason without a code falls back to 95"

# 2. XML: code then text inside the price allowance; net + discount = gross exactly
seller = {"name": "Neotec", "vat": "310789713900003", "crn": "1010619271", "crn_scheme": "CRN", "street": "Al Diyafah",
          "building_no": "4222", "additional_no": "6829", "district": "Al Raed", "city": "Riyadh", "postal_code": "12352", "country": "SA"}
sc = {s["key"]: s for s in build_scenarios(seller, "1100")}
assert {"std-line-reasons", "std-doc-discount-mixed"} <= set(sc)
from neotec_fatoora.fatoora.zatca.constants import INITIAL_PIH
for n, s in enumerate(sc.values(), 1):
    s["doc"]["icv"], s["doc"]["pih"] = n, INITIAL_PIH
x, _t = ubl.build_unsigned(sc["std-line-reasons"]["doc"])
i = x.index("<cbc:AllowanceChargeReasonCode>100</cbc:AllowanceChargeReasonCode>")
assert x.index("<cbc:AllowanceChargeReason>Special rebate</cbc:AllowanceChargeReason>") > i
assert "<cbc:BaseAmount currencyID=\"SAR\">50</cbc:BaseAmount>" in x and "<cbc:Amount currencyID=\"SAR\">10</cbc:Amount>" in x
assert not [e for e in rules.validate(x) if e["level"] == "error" and e["code"].startswith("NF-PRICE")]
x2, _t = ubl.build_unsigned(sc["std-doc-discount-mixed"]["doc"])
assert x2.count("<cbc:ChargeIndicator>false</cbc:ChargeIndicator>") >= 2 and "VATEX-SA-35" in x2

# 3. a code outside UNTDID 5189 allowances is refused
bad = x.replace("<cbc:AllowanceChargeReasonCode>100<", "<cbc:AllowanceChargeReasonCode>ZZ9<")
assert any(e["code"] == "NF-PRICE-REASON" for e in rules.validate(bad))

# 4. no code on a line still gives the plain text, as before
d = sc["std-line-reasons"]["doc"]
for ln in d["lines"]:
    ln.pop("discount_reason_code", None); ln.pop("discount_reason", None)
x3, _t = ubl.build_unsigned(d)
assert "AllowanceChargeReasonCode" not in x3.split("<cac:InvoiceLine>", 1)[1] and "<cbc:AllowanceChargeReason>discount<" in x3

# 5. VAT-inclusive rounding rows
doc = Row(items=[Row(idx=1, price_list_rate=120, rate=100, amount=100), Row(idx=2, price_list_rate=11, rate=10.01, amount=10.01),
                 Row(idx=3, price_list_rate=50, rate=50, amount=50), Row(idx=4, price_list_rate=20, rate=10.01, amount=10.01)])
rows = precheck.inclusive_rounding_rows(doc, lambda it: 0 if it.idx == 4 else 15)
for r in rows:
    it = doc["items"][r - 1]; net = round(it.amount / 1.15, 2)
    assert round(net + round(net * 0.15, 2), 2) != it.amount
assert 1 not in rows and 3 not in rows and 4 not in rows

# 6. item reason field on both item tables, empty first option
f = ins._item_fields()[0]
assert f["fieldname"] == "fatoora_line_discount_reason" and f["options"].startswith("\n95 - Discount")
src = open(ins.__file__).read()
assert 'fields["Sales Invoice Item"] = _item_fields()' in src and 'fields["POS Invoice Item"] = _item_fields()' in src
print("ALL OK")
