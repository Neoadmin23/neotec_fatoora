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
