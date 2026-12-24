// OTP helpers for the connect and renew dialogs: open the Fatoora portal beside the form, paste the OTP,
// keep it to 6 digits and show how long it stays valid.
const NF_PORTAL = "https://fatoora.zatca.gov.sa/";
function nf_otp_tools(env, renew) {
	if (env === "Sandbox") return [];
	const steps = renew
		? __("Sign in with your ZATCA (ERAD) account, choose <b>Renew Existing Cryptographic Stamp Identifier</b>, generate an OTP and copy it.")
		: env === "Simulation"
		? __("Sign in with your ZATCA (ERAD) account, click <b>Fatoora Simulation Portal</b> at the top, then <b>Onboard New Solution Unit/Device</b>, generate one OTP and copy it.")
		: __("Sign in with your ZATCA (ERAD) account (stay on the main portal, not the simulation one), click <b>Onboard New Solution Unit/Device</b>, generate one OTP and copy it.");
	return [{ fieldname: "otp_tools", fieldtype: "HTML", options: `
		<div class="nf-otp" style="margin:4px 0 10px">
			<div class="small text-muted" style="margin-bottom:8px">${steps}</div>
			<button class="btn btn-sm btn-default nf-open-portal">${__("Open Fatoora Portal")} ↗</button>
			<button class="btn btn-sm btn-default nf-paste" style="margin-left:6px">${__("Paste OTP")}</button>
			<div class="small nf-otp-timer" style="margin-top:8px;color:var(--orange-600)"></div>
		</div>` }];
}
function nf_wire_otp(d) {
	const w = d.fields_dict.otp_tools && d.fields_dict.otp_tools.$wrapper;
	const clean = (v) => (v || "").replace(/[٠-٩]/g, (c) => "٠١٢٣٤٥٦٧٨٩".indexOf(c)).replace(/\D/g, "").slice(0, 6);
	d.fields_dict.otp.$input.on("input", () => {
		const v = clean(d.get_value("otp"));
		if (v !== d.get_value("otp")) d.set_value("otp", v);
	});
	if (!w) return;
	w.find(".nf-open-portal").on("click", () => {
		window.open(NF_PORTAL, "nf_fatoora_portal", `width=${Math.min(1200, screen.availWidth - 80)},height=${screen.availHeight - 120},left=40,top=40`);
		const until = moment().add(1, "hour").format("HH:mm");
		w.find(".nf-otp-timer").text(__("An OTP you generate now stays valid until about {0}. Paste it here and click the button below.", [until]));
	});
	w.find(".nf-paste").on("click", async () => {
		try {
			const raw = (await navigator.clipboard.readText()).replace(/[٠-٩]/g, (c) => "٠١٢٣٤٥٦٧٨٩".indexOf(c)).replace(/\D/g, "");
			const t = raw.length === 6 ? raw : "";
			if (t) d.set_value("otp", t);
			else frappe.show_alert({ message: __("The clipboard has no 6-digit OTP. Copy it from the portal first."), indicator: "orange" });
		} catch (e) {
			frappe.show_alert({ message: __("The browser did not allow reading the clipboard. Paste with Ctrl+V into the OTP box."), indicator: "orange" });
		}
	});
}
function nf_otp_ok(v) {
	if (!/^[0-9]{6}$/.test(v.otp || "")) {
		frappe.msgprint(__("The OTP is 6 digits. Copy it from the Fatoora portal."));
		return false;
	}
	return true;
}

// Seller details actually sent to ZATCA, and where each comes from (nothing is copied from the Company).
function nf_seller_summary(frm) {
	const f = frm.fields_dict.seller_source;
	if (!f) return;
	if (!frm.doc.company) return f.$wrapper.html("");
	frappe.call({ method: "neotec_fatoora.fatoora.seller.preview", args: { device: frm.is_new() ? null : frm.doc.name, company: frm.doc.company } }).then((r) => {
		const m = r.message || {}, esc = frappe.utils.escape_html;
		const rows = (m.rows || []).map((x) => `<tr><td class="text-muted" style="width:38%">${esc(x.label)}</td>
			<td>${x.value ? esc(x.value) : `<span style="color:var(--red-600)">${__("missing")}</span>`}</td>
			<td class="small text-muted">${x.source === "device" ? __("this device") : esc(x.where)}</td></tr>`).join("");
		const links = `<a href="/app/company/${encodeURIComponent(frm.doc.company)}">${__("Open Company")}</a>` +
			(m.address ? ` · <a href="/app/address/${encodeURIComponent(m.address)}">${__("Open Company Address")}</a>`
				: ` · <a class="nf-new-addr">${__("Add Company Address")}</a>`);
		const gap = (m.missing || []).length
			? `<div class="small" style="color:var(--red-600);margin-bottom:6px">${__("Fill these on the Company or its address before connecting to ZATCA.")}</div>` : "";
		f.$wrapper.html(`<div style="margin-bottom:10px">${gap}<table class="table table-sm" style="margin-bottom:4px">${rows}</table>
			<div class="small">${links}</div><div class="small text-muted" style="margin-top:4px">${__("Fill a field below only when this device's branch is registered with different details.")}</div></div>`);
		f.$wrapper.find(".nf-new-addr").on("click", () => {
			frappe.dynamic_link = { doc: { name: frm.doc.company }, fieldname: "name", doctype: "Company" };
			frappe.new_doc("Address", { is_your_company_address: 1, address_title: frm.doc.company, country: "Saudi Arabia" });
		});
	});
}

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
		if (frm.doc.company && frm.is_new() && !frm.doc.device_name) frm.set_value("device_name", `${frm.doc.company} - Main`);
		nf_seller_summary(frm);
	},

	refresh(frm) {
		nf_seller_summary(frm);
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
						{ fieldtype: "HTML", options: `<p class="text-muted">${__("The invoice counter and chain continue unchanged.")}</p>` },
						...nf_otp_tools(frm.doc.environment, true),
						{ fieldname: "otp", fieldtype: "Data", label: "OTP", reqd: 1, default: frm.doc.environment === "Sandbox" ? "123345" : "" },
					],
					primary_action_label: __("Renew"),
					primary_action(v) {
						if (!nf_otp_ok(v)) return;
						d.hide();
						frappe.call({ method: "neotec_fatoora.fatoora.onboarding.start_renewal", args: { device: frm.doc.name, otp: v.otp } })
							.then(() => frappe.show_progress(__("Renewing certificate"), 5, 100, __("Queued")));
					},
				});
				d.show();
				nf_wire_otp(d);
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
							? __("Simulation: invoices sent have no tax effect.")
							: __("<b>Production:</b> every invoice sent from now on is a real tax invoice.")}</p>`,
					},
					...nf_otp_tools(frm.doc.environment, false),
					{ fieldname: "otp", fieldtype: "Data", label: "OTP", reqd: 1, default: sandbox ? "123345" : "" },
				],
				primary_action_label: __("Connect"),
				primary_action(v) {
					if (!nf_otp_ok(v)) return;
					d.hide();
					frappe.call({
						method: "neotec_fatoora.fatoora.onboarding.start",
						args: { device: frm.doc.name, otp: v.otp },
					}).then(() => frappe.show_progress(__("Connecting to ZATCA"), 2, 100, __("Queued")));
				},
			});
			d.show();
			nf_wire_otp(d);
		}).addClass("btn-primary");
	},
});
