// KSA tax template setup dialog. Loaded with the Fatoora Settings and Company forms (form scripts are
// served from the app itself), so it is always the current version even before the site's assets are rebuilt.
frappe.provide("neotec_fatoora");

neotec_fatoora.tax_setup_dialog = function (company, after) {
	const M = "neotec_fatoora.fatoora.tax_templates.";
	const esc = frappe.utils.escape_html;
	const link = (dt, n) => (dt === "Fatoora Settings" || dt === "Tax Rule" && !n.startsWith("ACC")) ? esc(n)
		: `<a href="/app/${frappe.router.slug(dt)}/${encodeURIComponent(n)}" target="_blank">${esc(n)}</a>`;
	const acc = (role) => ({
		fieldname: role + "_account", fieldtype: "Link", options: "Account",
		label: role === "output" ? __("Output VAT Account (sales)") : __("Input VAT Account (purchases)"),
		description: __("Leave empty to use the account in Fatoora Settings, or create {0}. Its Account Type is set to Tax if needed.", [role === "output" ? "Output VAT 15%" : "Input VAT 15%"]),
		get_query: () => ({ filters: { company: d.get_value("company"), is_group: 0, root_type: ["in", ["Liability", "Asset"]] } }),
		onchange: () => preview(),
	});
	const d = new frappe.ui.Dialog({
		title: __("Create KSA Tax Templates"), size: "large",
		fields: [
			{ fieldname: "company", fieldtype: "Link", options: "Company", label: __("Company"), reqd: 1, default: company, onchange: () => { suggest(); } },
			acc("output"), acc("input"),
			{ fieldtype: "Section Break", label: __("Create") },
			{ fieldname: "sales", fieldtype: "Check", default: 1, label: __("Sales Taxes and Charges Templates (15)"), onchange: () => preview(),
				description: __("15%, 15% inclusive, zero rated exports, transport, medicines, metals, education, healthcare, military, exempt and out of scope") },
			{ fieldname: "purchase", fieldtype: "Check", default: 1, label: __("Purchase Taxes and Charges Templates (6)"), onchange: () => preview(),
				description: __("Input VAT 15%, 15% inclusive, reverse charge for imported services, zero rated, exempt, out of scope") },
			{ fieldname: "item", fieldtype: "Check", default: 1, label: __("Item Tax Templates (9)"), onchange: () => preview(),
				description: __("For items always taxed one way: 15%, medicines, metals, military goods, means of transport, exempt, out of scope") },
			{ fieldtype: "Column Break" },
			{ fieldname: "export_rule", fieldtype: "Check", default: 1, label: __("Export tax rule"),
				description: __("Customers with Tax Category 'KSA Export' get the zero-rated export template automatically") },
			{ fieldname: "fill_existing", fieldtype: "Check", default: 1, label: __("Fill ZATCA fields on existing templates"),
				description: __("Our templates that already exist are kept; only empty ZATCA fields are filled. Templates of another app (other VAT accounts) are left alone and ours are created with '(ZATCA)' in the name.") },
			{ fieldtype: "Section Break", label: __("Preview") },
			{ fieldname: "preview", fieldtype: "HTML" },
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
	let timer;
	function preview() {
		clearTimeout(timer);
		timer = setTimeout(() => {
			const v = d.get_values(true);
			if (!v || !v.company) return;
			d.fields_dict.preview.$wrapper.html(`<div class="text-muted small">${__("Checking...")}</div>`);
			frappe.call({ method: M + "setup", args: Object.assign({}, v, { dry_run: 1 }) }).then((r) => {
				const p = r.message || {};
				const accs = (p.accounts || []).map((a) => `${a.role === "output" ? __("Output VAT") : __("Input VAT")}: <b>${esc(a.account)}</b>${a.created ? " (" + __("will be created") + ")" : ""}`).join("<br>");
				const kept = (p.kept || []).map((k) => `<li>${link(k.doctype, k.name)}${k.note ? ` <span style="color:var(--orange-600)">· ${esc(k.note)}</span>` : ""}</li>`).join("");
				d.fields_dict.preview.$wrapper.html(`<div class="small">${accs}</div>
					<div style="margin-top:8px"><b>${__("Will be created")}: ${(p.created || []).length}</b> · ${__("Already there (kept)")}: ${(p.kept || []).length}</div>
					${kept ? `<ul class="small" style="margin-top:6px">${kept}</ul>` : ""}
					${(p.notes || []).map((n) => `<div class="small" style="color:var(--orange-600)">⚠️ ${esc(n)}</div>`).join("")}`);
			}).catch(() => d.fields_dict.preview.$wrapper.html(""));
		}, 300);
	}
	function suggest() {
		const c = d.get_value("company");
		if (!c) return;
		frappe.call({ method: M + "suggest", args: { company: c } }).then((r) => {
			const s = r.message || {};
			if (s.output && !d.get_value("output_account")) d.set_value("output_account", s.output);
			if (s.input && !d.get_value("input_account")) d.set_value("input_account", s.input);
			preview();
		});
	}
	function show(rep) {
		const list = (title, rows, color) => rows && rows.length
			? `<h6 style="margin-top:12px;${color ? "color:" + color : ""}">${title} (${rows.length})</h6><ul>${rows.map((x) => `<li>${link(x.doctype, x.name)} <span class="text-muted">${__(x.doctype)}</span>${x.note ? ` <span style="color:var(--orange-600)">· ${esc(x.note)}</span>` : ""}${x.error ? `<div style="color:var(--red-600)">${esc(x.error)}</div>` : ""}</li>`).join("")}</ul>` : "";
		const accs = (rep.accounts || []).map((a) => `<li>${link("Account", a.account)} — ${a.role === "output" ? __("Output VAT") : __("Input VAT")}${a.created ? " <b>(" + __("created") + ")</b>" : ""}</li>`).join("");
		const nothing = !(rep.created || []).length && !(rep.updated || []).length;
		frappe.msgprint({
			title: (rep.failed || []).length ? __("KSA tax templates: {0} not created", [rep.failed.length]) : __("KSA tax templates"),
			indicator: (rep.failed || []).length ? "red" : nothing ? "orange" : "green", wide: true,
			message: `<h6>${__("VAT accounts")}</h6><ul>${accs}</ul>`
				+ list(__("Not created: ERPNext refused them"), rep.failed, "var(--red-600)")
				+ list(__("Created"), rep.created) + list(__("Updated (ZATCA fields filled)"), rep.updated) + list(__("Already there, unchanged"), rep.kept)
				+ (nothing && !(rep.failed || []).length ? `<p style="color:var(--orange-600)">${__("Nothing new was needed: every template already exists with the same name.")}</p>` : "")
				+ ((rep.notes || []).length ? `<ul class="text-muted">${rep.notes.map((n) => "<li>" + esc(n) + "</li>").join("")}</ul>` : ""),
		});
	}
	d.show();
	suggest();
};
