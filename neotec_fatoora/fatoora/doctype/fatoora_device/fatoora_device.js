frappe.ui.form.on("Fatoora Device", {
	setup(frm) {
		frappe.realtime.on("fatoora_onboarding", (d) => {
			if (d.device !== frm.doc.name) return;
			if (d.progress === -1) {
				frappe.hide_progress();
				frappe.msgprint({ title: __("ZATCA onboarding failed"), message: d.message, indicator: "red" });
				frm.reload_doc();
			} else if (d.progress === 100) {
				frappe.hide_progress();
				frappe.show_alert({ message: d.message || __("Connected to ZATCA"), indicator: "green" }, 7);
				frm.reload_doc();
			} else {
				frappe.show_progress(__("Connecting to ZATCA"), d.progress || 0, 100, d.message);
			}
		});
	},

	company(frm) {
		if (!frm.doc.company || !frm.is_new()) return;
		frappe.call({
			method: "neotec_fatoora.fatoora.doctype.fatoora_device.fatoora_device.prefill_from_company",
			args: { company: frm.doc.company },
		}).then((r) => {
			Object.entries(r.message || {}).forEach(([k, v]) => v && !frm.doc[k] && frm.set_value(k, v));
			if (!frm.doc.device_name) frm.set_value("device_name", `${frm.doc.company} - Main`);
		});
	},

	refresh(frm) {
		const colors = { Active: "green", Failed: "red", "Not Onboarded": "orange" };
		frm.page.set_indicator(__(frm.doc.status), colors[frm.doc.status] || "blue");
		if (frm.is_new() || !frm.doc.phase.startsWith("Phase 2")) return;

		const here = frappe.boot.sitename;
		if (frm.doc.environment === "Production" && frm.doc.connected_on_site && here && frm.doc.connected_on_site !== here) {
			frm.dashboard.set_headline_alert(__("Production device connected on {0}. This site is {1}, so nothing is sent from here.", [frm.doc.connected_on_site, here]), "red");
			if (frappe.user.has_role("System Manager"))
				frm.add_custom_button(__("This Is The Production Site"), () => frappe.confirm(
					__("Only confirm if {0} is now your real production site. Invoices from here will then be reported to ZATCA as real tax invoices.", [here]),
					() => frappe.call({ method: "neotec_fatoora.fatoora.doctype.fatoora_device.fatoora_device.bind_to_this_site", args: { device: frm.doc.name } }).then(() => frm.reload_doc())), __("ZATCA"));
		}
		if (frm.doc.environment !== "Production" && frm.doc.status === "Active") {
			frm.add_custom_button(__("Run Test Invoices"), () => frappe.confirm(
				__("Send a full set of test invoices (every scenario) to ZATCA {0} with this device? They use this device's invoice counter. No ERPNext invoice is created.", [__(frm.doc.environment)]),
				() => frappe.call({ method: "neotec_fatoora.fatoora.testkit.start", args: { device: frm.doc.name } }).then((r) => {
					frappe.show_alert({ message: __("Test run {0} started. It takes about a minute.", [r.message]), indicator: "blue" }, 7);
					frappe.set_route("Form", "Fatoora Test Run", r.message);
				})), __("ZATCA"));
			frm.add_custom_button(__("Test Runs"), () => frappe.set_route("List", "Fatoora Test Run", { device: frm.doc.name }), __("ZATCA"));
		}

		if (frm.doc.status === "Active" && frm.doc.production_token) {
			const days = frm.doc.certificate_expiry ? moment(frm.doc.certificate_expiry).diff(moment(), "days") : null;
			if (days !== null && days <= 60)
				frm.dashboard.set_headline_alert(days < 0 ? __("The ZATCA certificate has expired. Renew it now.") : __("The ZATCA certificate expires in {0} days.", [days]), days < 15 ? "red" : "orange");
			frm.add_custom_button(__("Renew Certificate"), () => {
				const d = new frappe.ui.Dialog({
					title: __("Renew ZATCA certificate"),
					fields: [
						{ fieldtype: "HTML", options: `<p class="text-muted">${__("On fatoora.zatca.gov.sa choose Renew Existing Solution Unit, generate an OTP and paste it here. The invoice counter and chain continue unchanged.")}</p>` },
						{ fieldname: "otp", fieldtype: "Data", label: "OTP", reqd: 1, default: frm.doc.environment === "Sandbox" ? "123345" : "" },
					],
					primary_action_label: __("Renew"),
					primary_action(v) {
						d.hide();
						frappe.call({ method: "neotec_fatoora.fatoora.onboarding.start_renewal", args: { device: frm.doc.name, otp: v.otp } })
							.then(() => frappe.show_progress(__("Renewing certificate"), 5, 100, __("Queued")));
					},
				});
				d.show();
			}, __("ZATCA"));
		}

		const label = frm.doc.status === "Active" ? __("Re-onboard (new OTP)") : __("Connect to ZATCA");
		frm.add_custom_button(label, () => {
			const sandbox = frm.doc.environment === "Sandbox";
			const d = new frappe.ui.Dialog({
				title: __("Connect to ZATCA ({0})", [__(frm.doc.environment)]),
				fields: [
					{
						fieldtype: "HTML",
						options: `<p class="text-muted">${sandbox
							? __("Sandbox (ZATCA Developer Portal) uses the fixed OTP 123345. No real taxpayer data is needed.")
							: frm.doc.environment === "Simulation"
							? __("Log in to <b>fatoora.zatca.gov.sa</b>, click <b>Fatoora Simulation Portal</b>, then Onboard New Solution Unit/Device, generate an OTP (valid 1 hour) and paste it here. Invoices sent in Simulation have no tax effect.")
							: __("<b>Production:</b> log in to <b>fatoora.zatca.gov.sa</b> (not the simulation portal), Onboard New Solution Unit/Device, generate an OTP (valid 1 hour) and paste it here. Every invoice sent from now on is a real tax invoice.")}</p>`,
					},
					{ fieldname: "otp", fieldtype: "Data", label: "OTP", reqd: 1, default: sandbox ? "123345" : "" },
				],
				primary_action_label: __("Connect"),
				primary_action(v) {
					d.hide();
					frappe.call({
						method: "neotec_fatoora.fatoora.onboarding.start",
						args: { device: frm.doc.name, otp: v.otp },
					}).then(() => frappe.show_progress(__("Connecting to ZATCA"), 2, 100, __("Queued")));
				},
			});
			d.show();
		}).addClass("btn-primary");
	},
});
