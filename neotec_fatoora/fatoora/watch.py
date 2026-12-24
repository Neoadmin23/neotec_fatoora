"""ZATCA updates watch.

Once a day, reads ZATCA's public sources for e-invoicing changes and records anything new as a
Fatoora Update, so a Fatoora Manager can see that ZATCA changed something and decide what to do:
  - the developer community announcements feed (SDK releases, breaking changes, new rules);
  - the E-Invoice Specifications page (XML implementation standard, data dictionary);
  - the e-invoicing Laws and Regulations page (resolutions, controls, waves);
  - the SDK download page (new SDK versions).
For the pages, a new or renamed document, or a changed "Last Update" date, is an update.

Changes this app already handles are listed in HANDLED, so they are recorded as handled with the
app version, not as new. Fetch errors never raise: the next run tries again.
"""

import hashlib
import html
import re
from email.utils import parsedate_to_datetime

import frappe
from frappe import _

TIMEOUT = 25
UA = "Mozilla/5.0 (compatible; NeotecFatoora-UpdatesWatch/1.0; +https://neotec.ai)"

FEED = ("ZATCA Developer Announcements", "https://zatca1.discourse.group/c/announcements/18.rss")
PAGES = (
	("E-Invoice Specifications", "https://zatca.gov.sa/en/E-Invoicing/SystemsDevelopers/Pages/E-Invoice-specifications.aspx"),
	("E-Invoicing Laws and Regulations", "https://zatca.gov.sa/en/E-Invoicing/Introduction/LawsAndRegulations/Pages/default.aspx"),
	("ZATCA SDK", "https://zatca.gov.sa/en/E-Invoicing/SystemsDevelopers/ComplianceEnablementToolbox/Pages/DownloadSDK.aspx"),
)

# Announcement topic id -> (app version that handles it, what the app does)
HANDLED = {
	"6858": ("1.0.0", "Dates are always written as YYYY-MM-DD (Gregorian)."),
	"7274": ("1.0.0", "Uses the system trust store; no certificate pinning."),
	"7836": ("1.0.0", "Uses gw-fatoora.zatca.gov.sa for all environments."),
	"6859": ("1.4.16", "208 on clearance is taken as cleared with the returned copy; 409 on reporting as reported."),
	"4611": ("1.4.16", "Duplicate responses 208 and 409 are handled; the cleared copy is stored."),
	"8189": ("1.4.16", "Other Seller/Buyer ID formats checked: TIN starts with 3, CRN 10 digits, 700 starts with 7, NAT 1, IQA 2."),
	"7826": ("1.4.16", "Continuous supply (flag 8) and B2G (flag 9) supported; B2G needs the contract ID (BR-KSA-92)."),
}


def _get(url: str) -> str | None:
	import requests

	try:
		r = requests.get(url, timeout=TIMEOUT, headers={"User-Agent": UA, "Accept-Language": "en"})
		if r.status_code != 200:
			return None
		r.encoding = r.encoding or "utf-8"
		return r.text
	except Exception:
		return None


def _fp(*parts) -> str:
	return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()


def topic_id(link: str) -> str | None:
	m = re.search(r"/t/[^/]+/(\d+)", link or "")
	return m.group(1) if m else None


def parse_feed(xml: str) -> list:
	"""Items of an RSS feed: [{title, link, published}] (pure)."""
	out = []
	for item in re.findall(r"<item>(.*?)</item>", xml or "", re.S):
		def tag(name):
			m = re.search(rf"<{name}>(.*?)</{name}>", item, re.S)
			v = (m.group(1) if m else "").strip()
			v = re.sub(r"^<!\[CDATA\[(.*)\]\]>$", r"\1", v, flags=re.S)
			return html.unescape(v).strip()
		title, link, pub = tag("title"), tag("link"), tag("pubDate")
		if title and link:
			out.append({"title": title, "link": link, "published": pub})
	return out


def parse_page(text: str, base: str) -> dict:
	"""'Last Update' stamp and the documents linked from a ZATCA page (pure)."""
	last = None
	m = re.search(r"Last Update:\s*([^<\n]+?)\s*(?:<|\n|$)", text or "")
	if m:
		last = re.sub(r"\s+", " ", m.group(1)).strip()
	docs = {}
	for href, label in re.findall(r'<a[^>]+href="([^"]+\.(?:pdf|xlsx|xls|docx|zip))"[^>]*>(.*?)</a>', text or "", re.S | re.I):
		url = html.unescape(href)
		if url.startswith("/"):
			m2 = re.match(r"(https?://[^/]+)", base)
			url = (m2.group(1) if m2 else "") + url
		name = re.sub(r"<[^>]+>", " ", label)
		name = re.sub(r"\s+", " ", html.unescape(name)).strip() or url.rsplit("/", 1)[-1]
		docs[url] = name[:300]
	return {"last_update": last, "documents": docs}


def _published(value):
	try:
		return parsedate_to_datetime(value).replace(tzinfo=None) if value else None
	except Exception:
		return None


def _record(source, title, link, fingerprint, published=None, summary=None, seed=False) -> bool:
	if frappe.db.exists("Fatoora Update", {"fingerprint": fingerprint}):
		return False
	tid = topic_id(link)
	handled = HANDLED.get(tid) if tid else None
	status = "Handled by the App" if handled else ("Reviewed - No Change Needed" if seed else "New")
	frappe.get_doc({
		"doctype": "Fatoora Update", "title": title[:500], "source": source, "link": (link or "")[:1000],
		"published": published, "found_on": frappe.utils.now_datetime(), "fingerprint": fingerprint,
		"status": status, "handled_in": handled[0] if handled else None,
		"summary": (handled[1] if handled else summary) or None,
		"note": _("Existed when the updates watch started.") if seed and not handled else None,
	}).insert(ignore_permissions=True)
	return status == "New"


def check(seed: bool | None = None) -> dict:
	"""Read every source once. Returns {new: [...titles], checked: n, failed: [...sources]}."""
	if seed is None:
		seed = not frappe.db.count("Fatoora Update")
	new, failed, checked = [], [], 0
	text = _get(FEED[1])
	if text is None:
		failed.append(FEED[0])
	else:
		checked += 1
		for it in parse_feed(text):
			if _record(FEED[0], it["title"], it["link"], _fp("feed", topic_id(it["link"]) or it["link"]),
					_published(it["published"]), seed=seed):
				new.append(it["title"])
	for source, url in PAGES:
		text = _get(url)
		if text is None:
			failed.append(source)
			continue
		checked += 1
		page = parse_page(text, url)
		for doc_url, name in page["documents"].items():
			if _record(source, _("New document: {0}").format(name), doc_url, _fp("doc", doc_url), seed=seed,
					summary=_("A document was added or renamed on the ZATCA page.")):
				new.append(name)
		if page["last_update"]:
			title = _("{0} page updated: {1}").format(source, page["last_update"])
			if _record(source, title, url, _fp("page", url, page["last_update"]), seed=seed,
					summary=_("The page's 'Last Update' date changed. Open it to see what is new.")):
				new.append(title)
	return {"new": new, "checked": checked, "failed": failed, "seed": seed}


def daily():
	"""Scheduler: check, and tell Fatoora Managers about anything new."""
	try:
		res = check()
	except Exception:
		frappe.log_error(title="ZATCA updates watch failed")
		return
	if res["new"] and not res["seed"]:
		from .monitor import _notify

		items = "".join(f"<li>{frappe.utils.escape_html(t)}</li>" for t in res["new"][:20])
		_notify(_("ZATCA published {0} e-invoicing update(s)").format(len(res["new"])),
			_("New on ZATCA's e-invoicing pages:") + f"<ul>{items}</ul>"
			+ _("Review them in Fatoora Update and mark each as handled, no change needed, or needs change."),
			key="nf-zatca-updates-" + _fp(*res["new"])[:12])


@frappe.whitelist()
def check_now() -> dict:
	frappe.only_for(("System Manager", "Fatoora Manager"))
	res = check()
	frappe.db.commit()
	return res


@frappe.whitelist()
def open_count() -> int:
	return frappe.db.count("Fatoora Update", {"status": ["in", ["New", "Needs Change"]]})
