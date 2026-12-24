app_name = "neotec_fatoora"
app_title = "Neotec Fatoora"
app_publisher = "Neotec Integrated Solutions"
app_description = "ZATCA e-invoicing (Fatoora) Phase 1 and 2 for ERPNext, with complete monitoring"
app_email = "support@neotec.ai"
app_license = "Proprietary"
required_apps = ["erpnext"]

app_include_js = ["/assets/neotec_fatoora/js/fatoora_invoice_form.js"]
doctype_js = {
	"Company": ["public/js/tax_setup_dialog.js", "public/js/company_tax_setup.js"],
	"Fatoora Settings": "public/js/tax_setup_dialog.js",
}

before_install = "neotec_fatoora.install.before_install"
after_install = "neotec_fatoora.install.after_install"
after_migrate = "neotec_fatoora.install.after_migrate"
boot_session = "neotec_fatoora.fatoora.autosetup.boot"

doc_events = {
	"Sales Taxes and Charges Template": {"validate": "neotec_fatoora.fatoora.tax_setup.validate_template"},
	"Item Tax Template": {"validate": "neotec_fatoora.fatoora.tax_setup.validate_template"},
	"Sales Invoice": {
		"before_insert": "neotec_fatoora.fatoora.coexist.before_insert",
		"validate": [
			"neotec_fatoora.fatoora.retention.validate",
			"neotec_fatoora.fatoora.tax_setup.validate_invoice",
			"neotec_fatoora.fatoora.scenarios.validate_invoice",
		],
		"on_submit": ["neotec_fatoora.fatoora.events.on_submit", "neotec_fatoora.fatoora.retention.on_submit"],
		"before_cancel": ["neotec_fatoora.fatoora.lock.before_cancel", "neotec_fatoora.fatoora.events.before_cancel", "neotec_fatoora.fatoora.retention.before_cancel"],
		"on_trash": "neotec_fatoora.fatoora.lock.on_trash",
		"before_update_after_submit": "neotec_fatoora.fatoora.lock.before_update_after_submit",
	},
	"Purchase Invoice": {
		"validate": "neotec_fatoora.fatoora.scenarios.validate_purchase",
		"on_submit": "neotec_fatoora.fatoora.events.on_submit",
		"before_cancel": ["neotec_fatoora.fatoora.lock.before_cancel", "neotec_fatoora.fatoora.events.before_cancel"],
		"on_trash": "neotec_fatoora.fatoora.lock.on_trash",
		"before_update_after_submit": "neotec_fatoora.fatoora.lock.before_update_after_submit",
	},
	"Purchase Taxes and Charges Template": {"validate": "neotec_fatoora.fatoora.tax_setup.validate_purchase_template"},
	"Address": {"validate": "neotec_fatoora.fatoora.ksa_data.validate_address"},
	"Company": {
		"validate": ["neotec_fatoora.fatoora.coexist.company_validate", "neotec_fatoora.fatoora.seller.company_validate"],
		"after_insert": "neotec_fatoora.fatoora.autosetup.company_after_insert",
	},
	"Fatoora Invoice": {"on_trash": "neotec_fatoora.fatoora.lock.protect_record"},
	"Customer": {"validate": "neotec_fatoora.fatoora.ksa_data.validate_customer"},
	"Supplier": {"validate": "neotec_fatoora.fatoora.ksa_data.validate_supplier"},
	"POS Invoice": {
		"validate": [
			"neotec_fatoora.fatoora.tax_setup.validate_invoice",
			"neotec_fatoora.fatoora.scenarios.validate_invoice",
		],
		"on_submit": "neotec_fatoora.fatoora.events.on_submit",
		"before_cancel": ["neotec_fatoora.fatoora.lock.before_cancel", "neotec_fatoora.fatoora.events.before_cancel"],
		"on_trash": "neotec_fatoora.fatoora.lock.on_trash",
		"before_update_after_submit": "neotec_fatoora.fatoora.lock.before_update_after_submit",
	},
}

scheduler_events = {
	"cron": {
		"*/10 * * * *": ["neotec_fatoora.fatoora.events.retry_pending"],
		"0 7 * * *": ["neotec_fatoora.fatoora.monitor.daily_digest"],
	},
	"hourly": [
		"neotec_fatoora.fatoora.events.alert_unsent",
		"neotec_fatoora.fatoora.monitor.health_check",
		"neotec_fatoora.fatoora.syncinfo.refresh_waiting",
	],
	"daily": [
		"neotec_fatoora.fatoora.onboarding.certificate_expiry_alerts",
		"neotec_fatoora.fatoora.monitor.purge_api_logs",
		"neotec_fatoora.fatoora.watch.daily",
	],
}

jinja = {
	"methods": [
		"neotec_fatoora.fatoora.utils.invoice_qr_image",
		"neotec_fatoora.fatoora.utils.qr_image",
	]
}

fixtures = []
