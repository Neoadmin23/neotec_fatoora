"""v1.4.12: the tax template dialog ships with the Fatoora Settings and Company form scripts, and the built
scripts carry the app version so Fatoora Settings can warn about a stale copy."""
import os, re
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "neotec_fatoora")
read = lambda p: open(os.path.join(R, p), encoding="utf-8").read()
version = re.search(r'__version__ = "([^"]+)"', read("__init__.py")).group(1)
assert f'neotec_fatoora.asset_version = "{version}"' in read("public/js/fatoora_invoice_form.js"), "bump asset_version with the app"
hooks = read("hooks.py")
assert '"Fatoora Settings": "public/js/tax_setup_dialog.js"' in hooks and '"public/js/tax_setup_dialog.js", "public/js/company_tax_setup.js"' in hooks
assert "neotec_fatoora.tax_setup_dialog = function" in read("public/js/tax_setup_dialog.js")
assert "tax_setup_dialog = function" not in read("public/js/fatoora_invoice_form.js")
assert "asset_version" in read("fatoora/doctype/fatoora_settings/fatoora_settings.js")
print("ALL OK")
