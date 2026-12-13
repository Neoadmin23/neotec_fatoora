# Neotec Fatoora (v1.1.0)

ZATCA e-invoicing (Fatoora) Phase 1 and Phase 2 for ERPNext v15 and v16, with complete monitoring.
The same engine runs inside Neotec SaaS Hub; this app is for regular (non-SaaS) implementations.

## What it does

- **Connect in one step**: create a Fatoora Device per company (or per POS profile / branch), enter the seller
  address, paste the OTP from fatoora.zatca.gov.sa. The app creates the key, CSR, compliance CSID, passes the six
  compliance checks and gets the production CSID by itself.
- **Every invoice**: Sales Invoice and POS Invoice are signed (UBL 2.1, XAdES, QR with 9 tags) on submit. Standard
  (B2B) invoices are cleared before they are final; simplified (B2C) invoices are reported. Credit and debit notes are
  supported. Cleared invoices can carry a PDF/A-3 with the XML embedded.
- **Never lose an invoice**: invoices that cannot be sent wait and are retried (10, 10, 20, 40, then every 60 minutes,
  for 3 days); cleared or reported invoices cannot be cancelled; sending can be paused without breaking the chain.
- **Phase 1**: QR code only, for companies not yet in a Phase 2 wave.

## Tax templates and VAT accounts (v1.1)

- **VAT accounts per company** (Fatoora Settings): only tax rows on these accounts are sent to ZATCA as VAT. With
  none listed, every "On Net Total" row is VAT (v1.0 behaviour), and the health check reminds you to list them.
- **Sales Taxes and Charges Template** and **Item Tax Template** get a ZATCA section: tax category (Standard,
  Zero rated, Exempt, Out of scope) and the exemption reason (VATEX code). Saving checks the template: VAT rows must
  be "On Net Total", the rate must fit the category (15% expected for Standard), and the reason must belong to the
  category.
- **Invoices**: the exemption reason comes from the line's Item Tax Template, then the invoice, then the invoice's
  tax template, so zero-rated exports or medicines need no manual choice. Submitting is stopped if a VAT row uses a
  charge type ZATCA cannot represent; non-VAT tax rows get a warning that the ZATCA total will differ.
- **Monitor and health check**: a Tax templates section lists every template problem per company; errors make the
  device Critical.

## Monitoring

- **ZATCA Monitor page** (`/app/zatca-monitor`): acceptance rate, cleared / reported / with warnings / rejected /
  waiting, B2C invoices against the 24-hour reporting deadline with hours left, B2B invoices not cleared, devices
  (status, environment, ICV, certificate days left, last accepted, last failure, queue), top ZATCA error and warning
  codes, VAT in ERPNext vs VAT accepted by ZATCA, submitted invoices with no ZATCA record, signed invoices later
  cancelled in ERPNext, API health for the last 24 hours (calls, failures, network errors, average and 95% response
  time) and latest activity. Refreshes every minute; resend selected or all waiting invoices.
- **Fatoora API Log**: every call to ZATCA (operation, result, HTTP status, response time, errors, response body),
  kept 90 days by default. Failed clearances that blocked a submit are logged too.
- **Health check** (hourly and on demand): invoice chain integrity per device (ICV gaps or duplicates, previous-hash
  links, device counter), certificate and CR expiry, devices not connected or not on Production, invoices past the
  24-hour deadline.
- **Alerts** to Fatoora Managers (email + bell) and extra addresses: rejection (immediately), invoices not accepted
  after N hours, critical health, certificate and CR expiry. A bilingual daily summary email at 07:00.
- **Reports**: ZATCA Compliance Audit, ZATCA VAT Reconciliation (by day, month or company), ZATCA Error Analysis,
  ZATCA Missing Invoices.
- **Workspace** "ZATCA" with live counts of waiting and rejected invoices.

## Install (Frappe Cloud)

1. Push this repository to GitHub, add it to your bench group, deploy, and install `neotec_fatoora` on the site.
2. Roles: give **Fatoora Manager** to whoever owns ZATCA (setup, resend, alerts) and **Fatoora User** to anyone who
   should only watch the monitor.
3. Fatoora Settings: VAT accounts per company, alert emails, daily summary, API log retention.
   On each tax template set the ZATCA tax category (and the reason for 0% templates).
4. Create a Fatoora Device, environment Simulation first, connect with the OTP, submit test invoices, then create a
   Production device.

Do not install it on a site that has Neotec SaaS Hub (it already contains this engine; installation is refused).
If another ZATCA app is installed, the settings and the monitor warn you: only one app should send a company's
invoices.

## Development

- `python dev/gen_doctypes.py` - DocType JSON from `dev/doctype_specs.py`
- `python dev/extract_strings.py && python dev/build_translations.py` - Arabic (`translations/ar.csv`, `locale/ar.po`)
- `python verify_tree.py`, `python tests/test_zatca_offline.py`, `python tests/test_monitor_offline.py`
- Staging: `bench --site <site> run-tests --app neotec_fatoora`

## Changelog

- **1.1.0** Tax template link: VAT accounts per company, ZATCA category and exemption reason on Sales Taxes and
  Charges Template and Item Tax Template, invoice checks on submit, tax template checks in the health check and the
  monitor.
- **1.0.0** First release: the ZATCA engine from Neotec SaaS Hub 1.2.1 as a standalone app, plus Fatoora Settings,
  Fatoora API Log, health checks, alerts, daily summary, ZATCA Monitor page, three new reports and the ZATCA workspace.
