"""Offline checks for v1.4.6: invoices in ZATCA's record cannot be cancelled, amended, deleted or have
their e-invoice content changed; other fields stay editable."""
import os, sys, types

class R:
    def __init__(self, **k): self.__dict__.update(k)
    def get(self, k, d=None): return self.__dict__.get(k, d)

fr = types.ModuleType("frappe")
fr._ = lambda s, *a, **k: s
fr.whitelist = lambda *a, **k: (lambda f: f)
u = types.ModuleType("frappe.utils")
u.cint = lambda x: int(float(x or 0))
u.flt = lambda x, p=None: round(float(x or 0), p) if p is not None else float(x or 0)
fr.utils = u
sys.modules.update({"frappe": fr, "frappe.utils": u})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from neotec_fatoora.fatoora.lock import cancel_block_reason, changed_fields

# ---- cancel: blocked for everything in ZATCA's record except a rejected clearance
for st in ("Cleared", "Cleared with Warnings", "Reported", "Reported with Warnings", "Pending", "Failed", "Phase 1"):
    for kind in ("Standard", "Simplified"):
        assert cancel_block_reason(st, kind), (st, kind)
assert cancel_block_reason("Rejected", "Standard") is None, "a refused clearance was never a valid invoice"
assert cancel_block_reason("Rejected", "Simplified"), "a reported B2C invoice was already issued"
assert cancel_block_reason(None, None) is None and cancel_block_reason("", "Standard") is None
assert "Credit Note" in cancel_block_reason("Pending", "Simplified")
print("CANCEL OK")

# ---- after submit: e-invoice content locked, everything else free
def inv(**k):
    base = dict(name="SINV-1", customer="C1", tax_id="300409324100003", posting_date="2026-12-21", grand_total=115.0, po_no="PO-1",
                remarks="", custom_site_notes="", fatoora_reason="Goods returned damaged", fatoora_status="Pending", fatoora_message="Queued",
                items=[R(name="i1", idx=1, item_code="SRV", item_name="Service", qty=1, rate=100.0, net_amount=100.0, income_account="4110 - Sales", cost_center="Main", project=None)],
                taxes=[R(name="t1", idx=1, account_head="VAT", rate=15.0, tax_amount=15.0, cost_center="Main")],
                fatoora_billing_references=[], fatoora_prepayments=[])
    base.update(k)
    return R(**base)

b = inv()
assert changed_fields(b, inv(remarks="Delivered on site", custom_site_notes="Gate 4")) == [], "free text stays editable"
assert changed_fields(b, inv(items=[R(**dict(b.items[0].__dict__, income_account="4120 - Services", cost_center="Riyadh", project="P-9"))])) == [], "ledger-only changes stay allowed"
assert changed_fields(b, inv(fatoora_status="Reported", fatoora_message="Accepted")) == [], "the app's own status fields are not a user change"
assert changed_fields(b, inv(po_no="PO-2")) == ["po_no"]
assert changed_fields(b, inv(tax_id="300000000000003")) == ["tax_id"]
assert changed_fields(b, inv(fatoora_reason="Something else")) == ["fatoora_reason"]
assert changed_fields(b, inv(grand_total=115.004)) == [], "rounding noise is not a change"
c = changed_fields(b, inv(items=[R(**dict(b.items[0].__dict__, qty=2))]))
assert c == ["items row 1: qty"], c
assert changed_fields(b, inv(items=b.items + [R(name="i2", idx=2, item_code="X")])) == ["items: rows added or removed"]
assert changed_fields(b, inv(taxes=[R(**dict(b.taxes[0].__dict__, rate=5.0))])) == ["taxes row 1: rate"]
assert changed_fields(b, inv(taxes=[R(**dict(b.taxes[0].__dict__, cost_center="Riyadh"))])) == [], "tax row cost center is ledger-only"
assert changed_fields(b, inv(fatoora_billing_references=[R(name="r1", idx=1, reference_invoice="SINV-0")])) == ["fatoora_billing_references: rows added or removed"]
# internal attributes of real ERPNext rows (flags) are not treated as a change
rb = R(name="r1", idx=1, reference_invoice="SINV-0", flags={"a": 1}); ra = R(name="r1", idx=1, reference_invoice="SINV-0", flags={"b": 2})
assert changed_fields(inv(fatoora_billing_references=[rb]), inv(fatoora_billing_references=[ra])) == []
print("AFTER SUBMIT OK")
print("ALL OK")
