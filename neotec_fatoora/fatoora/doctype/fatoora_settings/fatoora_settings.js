// Automatic tax setup: per company, what was done, what is pending and why, with Run Now.
function nf_auto_setup_status(frm, rows) {
	const f = frm.fields_dict.auto_setup_status;
	if (!f) return;
	const draw = (list) => {
		const esc = frappe.utils.escape_html;
		const badge = { ready: ["green", __("Ready")], own: ["blue", __("Own setup")], pending: ["orange", __("Not set up")], "not-saudi": ["gray", __("Skipped")] };
		const saudi = (list || []).filter((r) => r.state !== "not-saudi");
		if (!saudi.length) return f.$wrapper.html("");
		const trs = saudi.map((r) => `<tr><td>${esc(r.company)}</td>
			<td><span class="indicator-pill ${badge[r.state][0]}">${badge[r.state][1]}</span></td>
			<td class="small">${esc(r.note)}${r.error_log ? ` · <a href="/app/error-log/${encodeURIComponent(r.error_log)}">${__("Why it failed")}</a>` : ""}</td></tr>`).join("");
		const pending = saudi.some((r) => r.state === "pending");
		f.$wrapper.html(`<div style="margin:8px 0 4px"><div class="small text-muted" style="margin-bottom:6px">${__("Automatic tax setup: Output VAT 15% and Input VAT 15% accounts and the KSA tax templates for each Saudi company without tax settings of its own.")}</div>
			<table class="table table-sm table-bordered" style="margin-bottom:6px">${trs}</table>
			${pending ? `<button class="btn btn-sm btn-primary nf-run-setup">${__("Set Up Now")}</button>` : ""}</div>`);
		f.$wrapper.find(".nf-run-setup").on("click", () =>
			frappe.call({ method: "neotec_fatoora.fatoora.autosetup.run_now", freeze: true, freeze_message: __("Creating VAT accounts and tax templates") })
				.then((r) => { frm.reload_doc(); nf_auto_setup_status(frm, r.message); }));
	};
	if (rows) return draw(rows);
	frappe.call({ method: "neotec_fatoora.fatoora.autosetup.get_status" }).then((r) => draw(r.message));
}

frappe.ui.form.on("Fatoora Settings", {
	setup(frm) {
		frm.set_query("account", "vat_accounts", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			return { filters: { company: row.company, is_group: 0, root_type: ["in", ["Liability", "Asset"]] } };
		});
		frm.set_query("account", "retention_accounts", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			return { filters: { company: row.company, is_group: 0, root_type: "Asset" } };
		});
	},
	refresh(frm) {
		const c = { Healthy: "green", Attention: "orange", Critical: "red" }[frm.doc.health_status] || "gray";
		frm.page.set_indicator(__(frm.doc.health_status || "Not Checked"), c);
		const site_v = ((frappe.boot.versions || {}).neotec_fatoora || "").split(" ")[0];
		const js_v = (window.neotec_fatoora || {}).asset_version || "";
		if (site_v && js_v !== site_v)
			frm.dashboard.set_headline_alert(
				__("This page loaded old Neotec Fatoora scripts ({0}) while the app is {1}. Invoice buttons may not work. Rebuild the site's assets (bench build --app neotec_fatoora, then clear cache) and reload with Ctrl+Shift+R.",
					[js_v || __("none"), site_v]), "red");
		else if (frm.doc.other_zatca_apps)
			frm.dashboard.set_headline_alert(
				__("Another ZATCA app is installed on this site: {0}. Make sure only one app sends each company's invoices to ZATCA.", [frm.doc.other_zatca_apps]),
				"orange"
			);
		frm.add_custom_button(__("ZATCA Monitor"), () => frappe.set_route("zatca-monitor"));
		frm.add_custom_button(__("Run Health Check"), () =>
			frappe.call({ method: "neotec_fatoora.fatoora.monitor.health_check", freeze: true, args: { notify: 0 } }).then(() => frm.reload_doc())
		);
		frm.add_custom_button(__("API Log"), () => frappe.set_route("List", "Fatoora API Log"));
		nf_auto_setup_status(frm);
		frm.add_custom_button(__("ZATCA Updates"), () => frappe.set_route("List", "Fatoora Update", { status: ["in", ["New", "Needs Change"]] }), __("Updates"));
		frm.add_custom_button(__("Check ZATCA For Updates Now"), () =>
			frappe.call({ method: "neotec_fatoora.fatoora.watch.check_now", freeze: true, freeze_message: __("Reading ZATCA's e-invoicing pages") }).then((r) => {
				const m = r.message || {};
				const failed = (m.failed || []).length ? "<br>" + __("Could not reach: {0}", [m.failed.join(", ")]) : "";
				frappe.msgprint((m.new || []).length
					? __("{0} new ZATCA update(s). Review them in ZATCA Updates.", [m.new.length]) + failed
					: (m.seed ? __("Updates watch started: {0} source(s) read. You will be told when ZATCA publishes something new.", [m.checked])
						: __("Nothing new from ZATCA ({0} source(s) read).", [m.checked])) + failed);
				frm.reload_doc();
			}), __("Updates"));
		frappe.call({ method: "neotec_fatoora.fatoora.watch.open_count" }).then((r) => {
			if (r.message) frm.dashboard.add_comment(__("{0} ZATCA update(s) to review: Updates > ZATCA Updates.", [r.message]), "blue", true);
		});
		frm.add_custom_button(__("Create KSA Tax Templates"), () => neotec_fatoora.tax_setup_dialog(null, () => frm.reload_doc()), __("Setup"));
		frm.add_custom_button(__("Attach XML To Accepted Invoices"), () =>
			frappe.call({ method: "neotec_fatoora.fatoora.xml_store.run_attach_missing", freeze: true, freeze_message: __("Attaching ZATCA XML") })
				.then((r) => frappe.msgprint(__("ZATCA XML attached to {0} invoice(s).", [r.message || 0]))), __("Setup"));
		frm.add_custom_button(__("Fix QR Shown By Other VAT App"), () =>
			frappe.call({ method: "neotec_fatoora.fatoora.coexist.run_sync", freeze: true }).then((r) => {
				const m = r.message || {};
				frappe.msgprint(__("Arabic company names filled: {0}. Invoices now showing the ZATCA QR: {1}.", [m.companies || 0, m.invoices || 0]));
			}), __("Setup"));
	},
});
