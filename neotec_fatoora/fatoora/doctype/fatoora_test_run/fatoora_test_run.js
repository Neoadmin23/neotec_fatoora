frappe.ui.form.on("Fatoora Test Run", {
	setup(frm) {
		frappe.realtime.on("fatoora_test_run_done", (d) => { if (d.name === frm.doc.name) frm.reload_doc(); });
	},
	refresh(frm) {
		const color = { Running: "blue", Completed: frm.doc.failed ? "red" : "green", Failed: "red" }[frm.doc.status];
		frm.page.set_indicator(frm.doc.status === "Completed" ? (frm.doc.failed ? __("Not ready") : __("Ready for Production")) : __(frm.doc.status), color);
		if (frm.doc.summary) frm.dashboard.set_headline_alert(frappe.utils.escape_html(frm.doc.summary), color);
		if (frm.doc.status === "Running") setTimeout(() => frm.reload_doc(), 8000);
		if (frm.doc.status !== "Running")
			frm.add_custom_button(__("Run Again"), () => frappe.call({ method: "neotec_fatoora.fatoora.testkit.start", args: { device: frm.doc.device } })
				.then((r) => frappe.set_route("Form", "Fatoora Test Run", r.message)));
	},
});
