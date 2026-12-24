frappe.provide("neotec_fatoora");

// Version of these built scripts; Fatoora Settings warns when the site serves an older copy.
neotec_fatoora.asset_version = "1.5.5";

// ---- Simple invoices: advance (386) and retention fields stay hidden unless Fatoora Settings turns them on,
// or the invoice already uses them.
neotec_fatoora.simple_mode = function (frm) {
	const f = frappe.boot.fatoora || {};
	const adv = !!f.use_advance_invoices || !!frm.doc.fatoora_is_prepayment || (frm.doc.fatoora_prepayments || []).length > 0;
	const ret = !!f.use_retention || !!frm.doc.fatoora_retention_amount || !!frm.doc.fatoora_retention_percent;
	["fatoora_is_prepayment", "fatoora_prepayments"].forEach((x) => frm.fields_dict[x] && frm.toggle_display(x, adv));
	if (frm.fields_dict.fatoora_refs_section)
		frm.toggle_display("fatoora_refs_section", adv || !!frm.doc.is_return || !!frm.doc.is_debit_note);
	if (frm.fields_dict.fatoora_retention_section) frm.toggle_display("fatoora_retention_section", ret && !frm.doc.is_return);
};

// ---- ZATCA stamp on submitted invoices: a round stamp at the top right of the form, and under it a
// short card with the reason when ZATCA has not cleared or reported the invoice.
neotec_fatoora.STAMP_LOOK = {
	"Cleared": ["ok", __("Cleared"), "✓"], "Cleared with Warnings": ["ok", __("Cleared"), "✓"],
	"Reported": ["ok", __("Reported"), "✓"], "Reported with Warnings": ["ok", __("Reported"), "✓"],
	"Pending": ["wait", __("Not yet sent"), "⏳"], "Failed": ["wait", __("Not sent"), "!"],
	"Rejected": ["bad", __("Rejected"), "✕"], "Phase 1": ["info", __("Phase 1 QR"), "▦"],
};
neotec_fatoora.stamp_css = function () {
	if (document.getElementById("nf-stamp-css")) return;
	const css = `
	.nf-stamp-wrap{position:absolute;top:6px;right:16px;z-index:3;display:flex;flex-direction:column;align-items:flex-end;gap:6px;pointer-events:none;max-width:320px}
	.nf-stamp{pointer-events:auto;cursor:pointer;width:96px;height:96px;border-radius:50%;border:3px solid currentColor;
		box-shadow:inset 0 0 0 3px var(--card-bg,#fff),inset 0 0 0 5px currentColor;display:flex;flex-direction:column;align-items:center;justify-content:center;
		transform:rotate(-12deg);opacity:.9;background:var(--card-bg,#fff);text-align:center;line-height:1.1;user-select:none;transition:opacity .15s}
	.nf-stamp:hover{opacity:1}
	.nf-stamp .nf-top{font-size:9px;letter-spacing:2px;font-weight:700}
	.nf-stamp .nf-icon{font-size:20px;font-weight:700;margin:1px 0}
	.nf-stamp .nf-label{font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;padding:0 6px}
	.nf-stamp .nf-date{font-size:8.5px;margin-top:2px;opacity:.85}
	.nf-stamp.ok{color:var(--green-600,#16a34a)} .nf-stamp.wait{color:var(--orange-600,#d97706)}
	.nf-stamp.bad{color:var(--red-600,#dc2626)} .nf-stamp.info{color:var(--gray-600,#4b5563)}
	.nf-reason{pointer-events:auto;font-size:12px;line-height:1.4;padding:8px 10px;border-radius:8px;border-left:3px solid currentColor;
		background:var(--card-bg,#fff);box-shadow:var(--shadow-sm,0 1px 3px rgba(0,0,0,.12));color:var(--text-color,#1f2937)}
	.nf-reason b{display:block;margin-bottom:2px}
	.nf-reason.wait{border-left-color:var(--orange-500,#f59e0b)} .nf-reason.bad{border-left-color:var(--red-500,#ef4444)} .nf-reason.ok{border-left-color:var(--yellow-500,#eab308)}
	.nf-reason a{font-weight:600}
	.nf-reason .nf-close{float:right;margin:-4px -2px 0 8px;font-size:15px;color:var(--text-muted,#6b7280);cursor:pointer;text-decoration:none}
	@media (max-width:767px){.nf-stamp-wrap{position:static;align-items:center;margin:6px 0}.nf-stamp{width:84px;height:84px}}`;
	$("<style id='nf-stamp-css'>").text(css).appendTo("head");
};
neotec_fatoora.show_stamp = function (frm) {
	const host = $(frm.layout && frm.layout.wrapper);
	host.find(".nf-stamp-wrap").remove();
	if (frm.doc.docstatus !== 1 || frm.is_new()) return;
	if (!frm.doc.fatoora_status && !frm.doc.fatoora_message) return;
	neotec_fatoora.stamp_css();
	frappe.call({ method: "neotec_fatoora.fatoora.syncinfo.stamp", args: { doctype: frm.doctype, name: frm.doc.name } }).then((r) => {
		const st = r.message || {};
		const look = neotec_fatoora.STAMP_LOOK[st.status] || ["wait", st.status ? __(st.status) : __("Not sent"), "!"];
		const esc = frappe.utils.escape_html;
		const when = st.on ? frappe.datetime.str_to_user(st.on).split(" ")[0] : (st.kind ? __(st.kind) : "");
		host.find(".nf-stamp-wrap").remove();
		host.css("position", "relative");
		const wrap = $(`<div class="nf-stamp-wrap"></div>`).appendTo(host);
		$(`<div class="nf-stamp ${look[0]}" title="${esc(__("ZATCA status: {0}. Click for details.", [__(st.status || "Not sent")]))}">
			<div class="nf-top">ZATCA</div><div class="nf-icon">${look[2]}</div>
			<div class="nf-label">${esc(look[1])}</div>${when ? `<div class="nf-date">${esc(when)}</div>` : ""}</div>`)
			.appendTo(wrap)
			.on("click", () => frm.doc.fatoora_invoice
				? frappe.db.get_doc("Fatoora Invoice", frm.doc.fatoora_invoice).then((d) => neotec_fatoora.show_sync_result(d))
				: frappe.msgprint(esc(st.reason || __("This invoice was not sent to ZATCA."))));
		let card = "";
		if (st.reason) {
			const title = { Rejected: __("Why ZATCA rejected it"), Failed: __("Why it was not sent"), Pending: __("Why it is not sent yet") }[st.status] || __("Why it is not with ZATCA");
			card = `<b>${title}</b>${esc(st.reason)}`;
		} else if (st.warnings && st.warnings.length) {
			card = `<b>${__("Accepted with warnings")}</b>${st.warnings.map(esc).join("<br>")}`;
		}
		if (card) {
			const cls = look[0] === "ok" ? "ok" : look[0];
			const resend = look[0] !== "ok" && look[0] !== "info" ? ` <a class="nf-resend">${__("Resend")}</a>` : "";
			const box = $(`<div class="nf-reason ${cls}"><a class="nf-close" title="${__("Hide")}">×</a>${card}${resend}</div>`).appendTo(wrap);
			box.find(".nf-close").on("click", () => box.remove());
			box.find(".nf-resend").on("click", () =>
				frappe.call({ method: "neotec_fatoora.fatoora.events.resend_for_invoice", args: { doctype: frm.doctype, name: frm.doc.name }, freeze: true })
					.then(() => frm.reload_doc()));
		}
	});
};

// ---- Print PDF/A-3: the printed invoice with the ZATCA XML embedded inside the PDF
neotec_fatoora.pdfa3_dialog = function (frm) {
	frappe.call({ method: "neotec_fatoora.fatoora.pdf.options", args: { doctype: frm.doctype, name: frm.doc.name } }).then((r) => {
		const o = r.message || {};
		const d = new frappe.ui.Dialog({
			title: __("Print PDF/A-3"),
			fields: [
				{ fieldname: "print_format", fieldtype: "Link", options: "Print Format", label: __("Print Format"), reqd: 1, default: o.print_format,
					get_query: () => ({ filters: { doc_type: frm.doctype, disabled: 0 } }) },
				{ fieldname: "letterhead", fieldtype: "Link", options: "Letter Head", label: __("Letter Head"), default: o.letterhead,
					depends_on: "eval:!doc.no_letterhead", get_query: () => ({ filters: { disabled: 0 } }) },
				{ fieldname: "no_letterhead", fieldtype: "Check", label: __("Without Letter Head") },
				{ fieldname: "language", fieldtype: "Link", options: "Language", label: __("Language"), reqd: 1, default: o.language },
				{ fieldname: "attach_file", fieldtype: "Check", label: __("Attach to this invoice"), default: 1,
					description: __("Replaces an earlier PDF/A-3 attachment of this invoice") },
				{ fieldtype: "HTML", options: `<p class="text-muted small">${__("The PDF carries the e-invoice XML ZATCA accepted (cleared XML for standard invoices, signed XML for simplified ones) as an embedded file, as PDF/A-3.")}</p>` },
			],
			primary_action_label: __("Generate PDF/A-3"),
			primary_action(v) {
				frappe.call({ method: "neotec_fatoora.fatoora.pdf.make", args: Object.assign({ doctype: frm.doctype, name: frm.doc.name }, v),
					freeze: true, freeze_message: __("Generating PDF/A-3") }).then((res) => {
					const m = res.message || {};
					d.hide();
					window.open(m.file_url || m.download, "_blank");
					if (m.file_url) frm.reload_doc();
				});
			},
		});
		d.show();
	});
};

neotec_fatoora.show_sync_result = neotec_fatoora.show_sync_result || function (d) {
	const esc = frappe.utils.escape_html;
	const lines = (d.zatca_messages || "").split("\n").filter(Boolean)
		.map((l) => `<li style="color:${l.startsWith("ERROR") ? "var(--red-600)" : "var(--orange-600)"}">${esc(l)}</li>`).join("");
	frappe.msgprint({
		title: __("ZATCA: {0}", [__(d.status)]),
		indicator: ["Cleared", "Reported"].includes(d.status) ? "green" : d.status === "Rejected" ? "red" : "orange",
		message: `<p>${esc(d.sync_note || "")}</p>${lines ? `<ul>${lines}</ul>` : ""}`,
	});
};

// ---- Check ZATCA on a draft: everything submit would do, nothing saved or sent
neotec_fatoora.zatca_check = function (frm, quiet) {
	const run = () => frappe.call({
		method: "neotec_fatoora.fatoora.precheck." + (quiet ? "check_after_save" : "check"),
		args: { doctype: frm.doctype, name: frm.doc.name },
		freeze: !quiet, freeze_message: __("Checking with ZATCA rules"),
	}).then((r) => {
		const res = r.message;
		if (!res) return;
		frm.__zatca_check = res;
		neotec_fatoora.zatca_check_indicator(frm);
		if (!quiet) neotec_fatoora.zatca_check_dialog(frm, res);
		else if (res.applies && !res.ready) frappe.show_alert({ message: __("ZATCA check: {0} problem(s). Click 'Check ZATCA' for details.", [res.errors]), indicator: "red" }, 7);
	});
	if (!quiet && frm.is_dirty()) frm.save().then(run); else run();
};

neotec_fatoora.zatca_check_indicator = function (frm) {
	const res = frm.__zatca_check;
	if (!res || !res.applies || frm.doc.docstatus !== 0) return;
	if (res.ready) frm.dashboard.add_indicator(res.warnings ? __("ZATCA check: ready, {0} warning(s)", [res.warnings]) : __("ZATCA check: ready to submit"), res.warnings ? "orange" : "green");
	else frm.dashboard.add_indicator(__("ZATCA check: {0} problem(s)", [res.errors]), "red");
};

neotec_fatoora.zatca_check_dialog = function (frm, res) {
	const esc = frappe.utils.escape_html;
	const icon = { ok: "✅", warning: "⚠️", error: "❌", info: "ℹ️" };
	const color = { ok: "var(--green-600)", warning: "var(--orange-600)", error: "var(--red-600)", info: "var(--text-muted)" };
	let html;
	if (!res.applies) {
		html = `<div class="alert alert-info">${esc(res.message || "")}</div>`;
	} else {
		const banner = res.ready
			? `<div style="padding:12px;border-radius:8px;background:var(--green-50);color:var(--green-700);font-weight:600">✅ ${__("Ready to submit")}${res.warnings ? " · " + __("{0} warning(s) to review", [res.warnings]) : ""}</div>`
			: `<div style="padding:12px;border-radius:8px;background:var(--red-50);color:var(--red-700);font-weight:600">❌ ${__("Not ready: fix {0} problem(s) before submitting", [res.errors])}</div>`;
		const order = { error: 0, warning: 1, info: 2, ok: 3 };
		const rows = [...res.items].sort((a, b) => order[a.status] - order[b.status]).map((i) => `<tr>
			<td style="width:28px">${icon[i.status]}</td>
			<td><b style="color:${color[i.status]}">${esc(i.title)}</b>${i.code ? ` <code>${esc(i.code)}</code>` : ""}${i.detail ? `<div class="small">${esc(i.detail)}</div>` : ""}</td></tr>`).join("");
		const s = res.summary || {};
		const money = (v) => format_currency(v, s.currency);
		const sum = s.kind ? `<table class="table table-bordered small" style="margin-top:12px">
			<tr><td>${__("Device")}</td><td>${esc(s.device)} · ${esc(__(s.environment || ""))}</td></tr>
			<tr><td>${__("Sent as")}</td><td>${esc(s.kind)} · ${esc(s.document)} · ${__("type")} ${esc(s.type_code)} · KSA-2 ${esc(s.transaction_code)}</td></tr>
			<tr><td>${__("On submit")}</td><td>${esc(s.on_submit)}</td></tr>
			<tr><td>${__("Totals sent")}</td><td>${__("Taxable")} ${money(s.taxable)} · ${__("VAT")} ${money(s.vat)} · ${__("Total")} ${money(s.total)}${s.prepaid ? " · " + __("Advance") + " " + money(s.prepaid) : ""} · <b>${__("Payable")} ${money(s.payable)}</b></td></tr>
			<tr><td>${__("Invoice counter")}</td><td>${__("Next ICV would be {0}", [s.next_icv])}</td></tr></table>` : "";
		html = banner + `<table class="table" style="margin-top:12px">${rows}</table>` + sum
			+ `<div class="text-muted small">${__("Nothing was saved or sent: this check signs the e-invoice in memory and checks it against ZATCA's business rules. ZATCA itself gives the final answer on submit.")}</div>`;
	}
	const d = new frappe.ui.Dialog({ title: __("ZATCA check: {0}", [frm.doc.name]), size: "large", fields: [{ fieldtype: "HTML", fieldname: "body" }] });
	d.fields_dict.body.$wrapper.html(html);
	if (res.xml) {
		d.set_secondary_action_label(__("Download XML preview"));
		d.set_secondary_action(() => {
			const blob = new Blob([res.xml], { type: "application/xml" });
			const a = document.createElement("a");
			a.href = URL.createObjectURL(blob);
			a.download = `${frm.doc.name}-zatca-preview.xml`;
			a.click();
			URL.revokeObjectURL(a.href);
		});
	}
	d.set_primary_action(__("Check again"), () => { d.hide(); neotec_fatoora.zatca_check(frm); });
	d.show();
};

// ---- ZATCA lock: a signed invoice is corrected with a credit/debit note, never altered
neotec_fatoora.apply_lock = function (frm) {
	if (!frm.doc.fatoora_invoice || frm.doc.docstatus === 0) return;
	frappe.call({ method: "neotec_fatoora.fatoora.lock.lock_state", args: { doctype: frm.doctype, name: frm.doc.name } }).then((r) => {
		const st = r.message || {};
		if (!st.locked) return;
		if (frm.doc.docstatus === 1) frm.page.clear_secondary_action();  // Cancel (and so Amend)
		frm.page.menu.find("a.dropdown-item").filter((i, el) => [__("Delete"), "Delete"].includes($(el).text().trim())).closest("li").remove();
		frm.set_intro(__("Locked for ZATCA ({0}): it cannot be cancelled, amended or deleted, and nothing in the e-invoice can change. Remarks, other custom fields and ledger-only changes stay allowed. Correct it with a Credit Note (Create > Return / Credit Note) or a Debit Note.", [__(st.status || "Pending")]), "blue");
	});
};

neotec_fatoora.zatca_check_button = function (frm) {
	if (frm.doc.docstatus !== 0 || frm.is_new()) return;
	if (frm.doctype === "Purchase Invoice" && !frm.doc.fatoora_self_billed) return;
	frm.add_custom_button(__("Check ZATCA"), () => neotec_fatoora.zatca_check(frm), __("ZATCA"));
	neotec_fatoora.zatca_check_indicator(frm);
};

// Shared by Sales Invoice and POS Invoice forms
(function () {
	const OK = ["Cleared", "Cleared with Warnings", "Reported", "Reported with Warnings", "Phase 1"];
	const handler = {
		setup(frm) {
			frm.set_query("prepayment_invoice", "fatoora_prepayments", () => ({
				filters: { customer: frm.doc.customer, company: frm.doc.company, docstatus: 1, fatoora_is_prepayment: 1, name: ["!=", frm.doc.name] },
			}));
		},
		fatoora_export(frm) {
			if (frm.doc.fatoora_export && (frm.doc.fatoora_invoice_type || "Auto") === "Auto") frm.set_value("fatoora_invoice_type", "Standard");
		},
		after_save(frm) {
			if (frm.doc.docstatus === 0) neotec_fatoora.zatca_check(frm, true);
		},
		refresh(frm) {
			neotec_fatoora.zatca_check_button(frm);
			neotec_fatoora.apply_lock(frm);
			const kinds = [["fatoora_export", __("Export")], ["fatoora_third_party", __("Third party")], ["fatoora_nominal", __("Nominal")],
				["fatoora_summary", __("Summary")], ["fatoora_continuous", __("Continuous supply")], ["fatoora_b2g", __("Government (B2G)")], ["fatoora_is_prepayment", __("Advance payment (386)")], ["fatoora_pmm", __("Profit margin - not sent")]]
				.filter(([f]) => frm.doc[f]).map(([, l]) => l);
			if (kinds.length) frm.dashboard.add_indicator(__("ZATCA kind: {0}", [kinds.join(", ")]), "blue");
			neotec_fatoora.show_stamp(frm);
			neotec_fatoora.simple_mode(frm);
			const s = frm.doc.fatoora_status;
			if (!s || frm.doc.docstatus !== 1) return;
			frm.dashboard.add_indicator(__("ZATCA: {0}", [__(s)]), OK.includes(s) ? "green" : s === "Rejected" ? "red" : "orange");
			if (!OK.includes(s)) {
				frm.add_custom_button(__("Resend to ZATCA"), () =>
					frappe.call({
						method: "neotec_fatoora.fatoora.events.resend_for_invoice",
						args: { doctype: frm.doctype, name: frm.doc.name },
						freeze: true,
					}).then(() => frm.reload_doc()).then(() => frappe.db.get_doc("Fatoora Invoice", frm.doc.fatoora_invoice)).then((d) => neotec_fatoora.show_sync_result(d)),
					__("ZATCA")
				);
			}
			if (frm.doc.fatoora_invoice && s !== "Phase 1") {
				frm.add_custom_button(__("Print PDF/A-3"), () => neotec_fatoora.pdfa3_dialog(frm), __("ZATCA"));
				frm.page.add_menu_item(__("Print PDF/A-3 (ZATCA)"), () => neotec_fatoora.pdfa3_dialog(frm));
			}
			if (frm.doc.fatoora_invoice && OK.includes(s) && s !== "Phase 1") {
				frm.add_custom_button(__("Attach ZATCA XML"), () =>
					frappe.call({ method: "neotec_fatoora.fatoora.xml_store.attach_xml", args: { doctype: frm.doctype, name: frm.doc.name }, freeze: true })
						.then(() => { frappe.show_alert({ message: __("ZATCA XML attached"), indicator: "green" }); frm.reload_doc(); }),
					__("ZATCA"));
			}
			if (frm.doc.fatoora_invoice) {
				frm.add_custom_button(__("ZATCA Log"), () => frappe.set_route("Form", "Fatoora Invoice", frm.doc.fatoora_invoice), __("ZATCA"));
			}
		},
	};
	frappe.ui.form.on("Sales Invoice", Object.assign({}, handler, {
		fatoora_retention_percent(frm) { frm.trigger("fatoora_retention_calc"); },
		fatoora_retention_amount(frm) { if (!frm.doc.fatoora_retention_percent) frm.trigger("fatoora_retention_calc"); },
		fatoora_retention_calc(frm) {
			const total = frm.doc.disable_rounded_total ? frm.doc.grand_total : (frm.doc.rounded_total || frm.doc.grand_total);
			const pct = flt(frm.doc.fatoora_retention_percent);
			const ret = pct ? flt(total * pct / 100, 2) : flt(frm.doc.fatoora_retention_amount);
			if (pct) frm.set_value("fatoora_retention_amount", ret);
			frm.set_value("fatoora_amount_due_now", ret ? flt(total - ret, 2) : 0);
		},
	}));
	frappe.ui.form.on("POS Invoice", handler);
	// self-billed Purchase Invoices: status and ZATCA buttons
	frappe.ui.form.on("Purchase Invoice", {
		after_save(frm) {
			if (frm.doc.docstatus === 0 && frm.doc.fatoora_self_billed) neotec_fatoora.zatca_check(frm, true);
		},
		refresh(frm) {
			neotec_fatoora.apply_lock(frm);
			if (frm.doc.fatoora_self_billed) frm.dashboard.add_indicator(__("Self-billed e-invoice"), "blue");
			if (frm.doc.fatoora_self_billed || frm.doc.fatoora_status) handler.refresh.call(this, frm);
		},
	});
})();
