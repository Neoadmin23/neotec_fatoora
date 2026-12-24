frappe.ui.form.on("Company", {
	refresh(frm) {
		if (frm.is_new() || !frappe.user.has_role(["System Manager", "Fatoora Manager", "Accounts Manager"])) return;
		frm.add_custom_button(__("Create KSA Tax Templates"), () => neotec_fatoora.tax_setup_dialog(frm.doc.name), __("ZATCA"));
		if (frm.doc.country !== "Saudi Arabia") return;
		// Seller details for ZATCA are taken from here and from the company address: say what is still missing.
		frappe.call({ method: "neotec_fatoora.fatoora.seller.company_check", args: { company: frm.doc.name } }).then((r) => {
			const gaps = r.message || [];
			if (!gaps.length) return;
			const esc = frappe.utils.escape_html;
			frm.dashboard.set_headline_alert(
				`<b>${__("ZATCA needs")}:</b> ${gaps.map((g) => `${esc(g.label)} <span class="text-muted">(${esc(g.where)})</span>`).join(", ")}
				 · <a class="nf-company-addr">${__("Add or open the company address")}</a>`, "orange");
			frm.dashboard.wrapper.find(".nf-company-addr").on("click", () => {
				frappe.call({ method: "neotec_fatoora.fatoora.seller.preview", args: { company: frm.doc.name } })
					.then((res) => {
						const addr = (res.message || {}).address;
						if (addr) return frappe.set_route("Form", "Address", addr);
						frappe.dynamic_link = { doc: frm.doc, fieldname: "name", doctype: "Company" };
						frappe.new_doc("Address", { is_your_company_address: 1, address_title: frm.doc.company_name, country: "Saudi Arabia" });
					});
			});
		});
	},
});
