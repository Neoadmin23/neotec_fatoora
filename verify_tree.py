"""Structural checks without a bench: compile, DocType JSON, Link targets, hook paths,
JS -> Python whitelisted methods, report/page/workspace files, translations."""

import ast
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(ROOT, "neotec_fatoora")
CORE = {"Company", "POS Profile", "DocType", "User", "UOM", "Customer", "Address", "Sales Invoice", "POS Invoice", "Role", "Module Def", "Account", "Item", "Bank Account", "Branch", "Cost Center"}
errors = []


def mod_file(dotted):
	parts = dotted.split(".")
	for i in range(len(parts), 0, -1):
		base = os.path.join(ROOT, *parts[:i])
		if os.path.isfile(base + ".py"):
			return base + ".py", parts[i:]
		if os.path.isfile(os.path.join(base, "__init__.py")) and i == len(parts):
			return os.path.join(base, "__init__.py"), []
	return None, parts


def defined(dotted, need_whitelist=False):
	path, rest = mod_file(dotted)
	if not path or len(rest) != 1:
		return False
	tree = ast.parse(open(path, encoding="utf-8").read())
	for node in tree.body:
		if isinstance(node, ast.FunctionDef) and node.name == rest[0]:
			if not need_whitelist:
				return True
			return any("whitelist" in ast.unparse(d) for d in node.decorator_list)
	return False


# 1. compile
for py in glob.glob(f"{APP}/**/*.py", recursive=True):
	try:
		compile(open(py, encoding="utf-8").read(), py, "exec")
	except SyntaxError as e:
		errors.append(f"syntax: {py}: {e}")

# 2. doctypes
doctypes = {}
for j in glob.glob(f"{APP}/*/doctype/*/*.json"):
	d = json.load(open(j))
	if d.get("doctype") == "DocType":
		doctypes[d["name"]] = (j, d)
		folder = os.path.basename(os.path.dirname(j))
		if folder != d["name"].lower().replace(" ", "_") or not os.path.isfile(j[:-5] + ".py"):
			errors.append(f"doctype folder/controller: {d['name']}")
		if not os.path.isfile(os.path.join(os.path.dirname(j), "__init__.py")):
			errors.append(f"missing __init__: {d['name']}")
for name, (j, d) in doctypes.items():
	for f in d["fields"]:
		if f["fieldtype"] in ("Link", "Table", "Table MultiSelect") and f.get("options") not in doctypes and f.get("options") not in CORE:
			errors.append(f"link target {name}.{f['fieldname']} -> {f.get('options')}")
		if f["fieldtype"] == "Dynamic Link" and f.get("options") not in [x["fieldname"] for x in d["fields"]]:
			errors.append(f"dynamic link {name}.{f['fieldname']}")

# 3. hooks
hooks = open(os.path.join(APP, "hooks.py"), encoding="utf-8").read()
for path in re.findall(r'"(neotec_fatoora\.[a-z0-9_.]+)"', hooks):
	if not defined(path):
		errors.append(f"hook path missing: {path}")
for asset in re.findall(r'"/assets/neotec_fatoora/([^"]+)"', hooks):
	if not os.path.isfile(os.path.join(APP, "public", asset)):
		errors.append(f"asset missing: {asset}")

# 4. JS -> whitelisted python
calls = 0
for js in glob.glob(f"{APP}/**/*.js", recursive=True):
	src = open(js, encoding="utf-8").read()
	prefix = re.search(r'const M = "(neotec_fatoora\.[a-z0-9_.]+\.)"', src)
	found = re.findall(r'"(neotec_fatoora\.[a-z0-9_.]+)"', src) + re.findall(r"/api/method/(neotec_fatoora\.[a-z0-9_.]+)", src)
	if prefix:
		found += [prefix.group(1) + m for m in re.findall(r'M \+ "([a-z_]+)"', src)]
	for m in found:
		if m.endswith("."):
			continue
		calls += 1
		if not defined(m, need_whitelist=True):
			errors.append(f"JS calls non-whitelisted/missing {m} ({os.path.relpath(js, ROOT)})")
for py in glob.glob(f"{APP}/**/*.py", recursive=True):
	for m in re.findall(r'"(neotec_fatoora\.[a-z0-9_.]+)"', open(py, encoding="utf-8").read()):
		if not defined(m):
			errors.append(f"enqueue/dotted path missing {m} ({os.path.relpath(py, ROOT)})")

# 5. reports, pages, workspace links
for j in glob.glob(f"{APP}/*/report/*/*.json"):
	d = json.load(open(j))
	base = j[:-5]
	for ext in (".py", ".js"):
		if not os.path.isfile(base + ext):
			errors.append(f"report file missing {base + ext}")
	if d["ref_doctype"] not in doctypes and d["ref_doctype"] not in CORE:
		errors.append(f"report ref {d['name']}")
reports = {json.load(open(j))["name"] for j in glob.glob(f"{APP}/*/report/*/*.json")}
pages = {json.load(open(j))["name"] for j in glob.glob(f"{APP}/*/page/*/*.json")}
for j in glob.glob(f"{APP}/*/workspace/*/*.json"):
	w = json.load(open(j))
	for l in w["links"] + w["shortcuts"]:
		to, kind = l.get("link_to"), l.get("link_type") or l.get("type")
		if kind in ("Card Break",) or not to:
			continue
		ok = (kind == "DocType" and (to in doctypes or to in CORE)) or (kind == "Report" and to in reports) or (kind == "Page" and to in pages)
		if not ok:
			errors.append(f"workspace link {l['label']} -> {kind} {to}")
	names = {s["label"] for s in w["shortcuts"]}
	for block in json.loads(w["content"]):
		if block["type"] == "shortcut" and block["data"]["shortcut_name"] not in names:
			errors.append(f"workspace block {block['data']['shortcut_name']}")

# 6. translations
if not os.path.isfile(os.path.join(APP, "translations", "ar.csv")):
	errors.append("translations/ar.csv missing")
modules = open(os.path.join(APP, "modules.txt")).read().split()
for m in modules:
	if not os.path.isdir(os.path.join(APP, m.lower().replace(" ", "_"))):
		errors.append(f"module folder missing {m}")

if errors:
	print("\n".join(errors))
	sys.exit(1)
print(f"verify_tree OK - {len(doctypes)} doctypes, {len(reports)} reports, {len(pages)} page, {calls} JS calls checked")
