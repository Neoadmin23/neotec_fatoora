frappe.provide("neotec_fatoora");

neotec_fatoora.tax_setup_dialog = function (company, after) {
	const M = "neotec_fatoora.fatoora.tax_templates.";
	const acc = (role) => ({
		fieldname: role + "_account", fieldtype: "Link", options: "Account",
		label: role === "output" ? __("Output VAT Account (sales)") : __("Input VAT Account (purchases)"),
		description: __("Leave empty to use the existing account or create {0}", [role === "output" ? "Output VAT 15%" : "Input VAT 15%"]),
		get_query: () => ({ filters: { company: d.get_value("company"), is_group: 0, account_type: "Tax" } }),
	});
	const d = new frappe.ui.Dialog({
		title: __("Create KSA Tax Templates"),
		fields: [
			{ fieldname: "company", fieldtype: "Link", options: "Company", label: __("Company"), reqd: 1, default: company,
				onchange: () => suggest() },
			acc("output"), acc("input"),
			{ fieldtype: "Section Break", label: __("Create") },
			{ fieldname: "sales", fieldtype: "Check", default: 1, label: __("Sales Taxes and Charges Templates (15)"),
				description: __("15%, 15% inclusive, zero rated exports, transport, medicines, metals, education, healthcare, military, exempt and out of scope") },
			{ fieldname: "purchase", fieldtype: "Check", default: 1, label: __("Purchase Taxes and Charges Templates (6)"),
				description: __("Input VAT 15%, 15% inclusive, reverse charge for imported services, zero rated, exempt, out of scope") },
			{ fieldname: "item", fieldtype: "Check", default: 1, label: __("Item Tax Templates (9)"),
				description: __("For items always taxed one way: 15%, medicines, metals, military goods, means of transport, exempt, out of scope") },
			{ fieldtype: "Column Break" },
			{ fieldname: "export_rule", fieldtype: "Check", default: 1, label: __("Export tax rule"),
				description: __("Customers with Tax Category 'KSA Export' get the zero-rated export template automatically") },
			{ fieldname: "fill_existing", fieldtype: "Check", default: 1, label: __("Fill ZATCA fields on existing templates"),
				description: __("Templates that already exist with the same name are kept; only empty ZATCA fields are filled") },
		],
		primary_action_label: __("Create"),
		primary_action(v) {
			frappe.call({ method: M + "setup", args: v, freeze: true, freeze_message: __("Creating tax templates") }).then((r) => {
				d.hide();
				show(r.message || {});
				after && after();
			});
		},
	});
	function suggest() {
		const c = d.get_value("company");
		if (!c) return;
		frappe.call({ method: M + "suggest", args: { company: c } }).then((r) => {
			const s = r.message || {};
			if (s.output && !d.get_value("output_account")) d.set_value("output_account", s.output);
			if (s.input && !d.get_value("input_account")) d.set_value("input_account", s.input);
		});
	}
	function show(rep) {
		const link = (dt, n) => `<a href="/app/${frappe.router.slug(dt)}/${encodeURIComponent(n)}">${frappe.utils.escape_html(n)}</a>`;
		const list = (title, rows) => rows && rows.length
			? `<h6 style="margin-top:12px">${title} (${rows.length})</h6><ul>${rows.map((x) => `<li>${link(x.doctype, x.name)} <span class="text-muted">${__(x.doctype)}</span></li>`).join("")}</ul>` : "";
		const accs = (rep.accounts || []).map((a) => `<li>${link("Account", a.account)} — ${a.role === "output" ? __("Output VAT") : __("Input VAT")}${a.created ? " <b>(" + __("created") + ")</b>" : ""}</li>`).join("");
		frappe.msgprint({
			title: __("KSA tax templates"), indicator: "green", wide: true,
			message: `<h6>${__("VAT accounts")}</h6><ul>${accs}</ul>${list(__("Created"), rep.created)}${list(__("Updated (ZATCA fields filled)"), rep.updated)}${list(__("Already there, unchanged"), rep.kept)}`
				+ ((rep.notes || []).length ? `<ul class="text-muted">${rep.notes.map((n) => "<li>" + frappe.utils.escape_html(n) + "</li>").join("")}</ul>` : ""),
		});
	}
	d.show();
	suggest();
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
		refresh(frm) {
			const kinds = [["fatoora_export", __("Export")], ["fatoora_third_party", __("Third party")], ["fatoora_nominal", __("Nominal")],
				["fatoora_summary", __("Summary")], ["fatoora_is_prepayment", __("Advance payment (386)")], ["fatoora_pmm", __("Profit margin - not sent")]]
				.filter(([f]) => frm.doc[f]).map(([, l]) => l);
			if (kinds.length) frm.dashboard.add_indicator(__("ZATCA kind: {0}", [kinds.join(", ")]), "blue");
			const s = frm.doc.fatoora_status;
			if (!s || frm.doc.docstatus !== 1) return;
			frm.dashboard.add_indicator(__("ZATCA: {0}", [__(s)]), OK.includes(s) ? "green" : s === "Rejected" ? "red" : "orange");
			if (!OK.includes(s)) {
				frm.add_custom_button(__("Resend to ZATCA"), () =>
					frappe.call({
						method: "neotec_fatoora.fatoora.events.resend_for_invoice",
						args: { doctype: frm.doctype, name: frm.doc.name },
						freeze: true,
					}).then((r) => { frappe.show_alert(__("ZATCA: {0}", [r.message])); frm.reload_doc(); }),
					__("ZATCA")
				);
			}
			if (frm.doc.fatoora_invoice && s !== "Phase 1") {
				frm.add_custom_button(__("PDF/A-3 with XML"), () => {
					window.open(`/api/method/neotec_fatoora.fatoora.pdf.download?doctype=${encodeURIComponent(frm.doctype)}&name=${encodeURIComponent(frm.doc.name)}`);
				}, __("ZATCA"));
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
		refresh(frm) {
			if (frm.doc.fatoora_self_billed) frm.dashboard.add_indicator(__("Self-billed e-invoice"), "blue");
			if (frm.doc.fatoora_self_billed || frm.doc.fatoora_status) handler.refresh.call(this, frm);
		},
	});
})();
