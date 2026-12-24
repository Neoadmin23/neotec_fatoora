# Neotec Fatoora (v1.5.5)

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

## Self-billing, retention, VAT return, cashier devices (v1.4)

- **Self-billing**: tick Self-billing Agreement on the Supplier (with its Arabic name, VAT, CR and a complete
  address). Purchase Invoices for that supplier are then self-billed: on submit they are signed by the company's
  device and cleared with ZATCA as standard invoices with the self-billed flag, the supplier as seller and the
  company as buyer. Returns become self-billed credit notes. Print format: Fatoora Self-Billed Invoice. Checks: the
  agreement, the supplier's VAT and address, no reverse charge, no future date, credit notes against a self-billed
  invoice. Self-billed invoices appear on the monitor and in the missing-invoice checks.
- **Retention** (Sales Invoice > Retention): retention % or amount and due date. VAT stays on the full amount and the
  e-invoice keeps its full totals with a bilingual note; the printed invoice shows retention and the amount payable
  now. On submit a Journal Entry moves the retention from the customer's balance to the Retention Receivable account
  (Fatoora Settings > Retention); cancelling the invoice cancels it. **Retention Register** report: retention per
  invoice, due date, status and the customer's retention balance.
- **KSA VAT Return** report: ZATCA boxes 1 to 16 (amount, adjustment, VAT) for a company and period. Sales and
  purchases are placed by VAT rate and the ZATCA category and exemption reason of the item or tax template: citizens'
  healthcare and education (box 2), exports (box 4), customs imports (box 8, from the Supplier or invoice flag),
  reverse charge (box 9). Credit and debit notes go to Adjustment. Corrections (box 14, warned outside +/-5,000) and
  credit carried forward (box 15) are inputs. Out-of-scope and unclassified lines are listed, VAT is checked against
  the ledger, and Show Invoices lists every invoice per box.
- **VAT account types**: VAT accounts in Fatoora Settings are now Output or Input (existing rows become Output).
  Create KSA Tax Templates fills both.
- **Several devices per POS profile**: list the cashiers on each device (Cashiers). The device listing the invoice's
  user signs it; a device with no cashiers takes everyone else. Saving a device warns about clashes.

## Ready-made KSA tax templates (v1.3)

**Create KSA Tax Templates** (Fatoora Settings > Setup, or Company > ZATCA) builds the whole VAT setup for a company
in one click, with the ZATCA category and exemption reason already filled:

- **VAT accounts**: uses the company's existing output and input VAT accounts, or creates Output VAT 15% and
  Input VAT 15% under Duties and Taxes, and lists the output account in Fatoora Settings.
- **15 sales templates**: VAT 15% (default), VAT 15% inclusive (retail and POS), zero rated export of goods
  (VATEX-SA-32) and services (33), international transport of goods (34-1) and passengers (34-2), medicines (35),
  qualifying metals (36), private education (EDU) and healthcare (HEA) to citizens, military goods (MLTRY),
  exempt financial services (29), life insurance (29-7) and residential real estate (30), out of scope (OOS).
- **6 purchase templates**: input VAT 15% (default), 15% inclusive, reverse charge 15% for imported services (input
  VAT added, output VAT deducted), zero rated, exempt, out of scope. Purchase templates now carry the ZATCA category too.
- **9 item tax templates** for items always taxed one way: 15%, medicines, qualifying metals, military goods,
  qualifying means of transport (34-4), exempt financial services, life insurance, residential real estate, out of scope.
- **Export tax rule**: customers with Tax Category "KSA Export" get the zero-rated export template automatically.

It can be run again safely: existing templates with the same name are kept, and only their empty ZATCA fields are filled.

## Invoice scenarios (v1.2)

- **Invoice kinds (KSA-2)**: tick Export, Third party, Nominal supply or Summary on the invoice (ZATCA section). Export
  makes the invoice standard (B2B), no buyer VAT number is needed and a VAT charge on an export gets a warning.
  Summary needs the supply date and supply end date. The transaction code is stored on the Fatoora Invoice.
- **Supply dates**: Supply Date (KSA-5) and Supply End Date (KSA-24) when they differ from the posting date.
  The PO number and a contract reference are sent too.
- **Credit and debit notes**: Return Against, or any number of original invoices in the Original Invoices table,
  including invoices issued before ERPNext (switch on in settings). A note without a reference cannot be submitted.
- **Advance payments (386)**: tick Advance Payment Invoice on the advance. On the final invoice, list the advance
  under Advance Payments Deducted and add the Advance Payment Item with a negative amount. The app fills the advance's
  UUID, date, time, VAT category and remaining amount, stops over-deduction, and sends the deduction lines ZATCA
  requires (BR-KSA-80), so the amount due matches ERPNext.
- **Discounts and charges**: Show Discounts mode sends the item discount as a price discount and the invoice
  discount as a document allowance with a reason (UNTDID 5189). Tax rows on Charge Accounts (freight, delivery,
  installation) are sent as document charges with a reason (UNTDID 7161) and VAT category; VAT may then be "On Previous
  Row Total" directly after standard-rated charge rows. Rounding adjustment is sent as PayableRoundingAmount.
- **Profit margin scheme**: such invoices (used goods) are kept out of ZATCA when allowed in settings, and are left
  out of the missing-invoice checks.
- **Local validation**: before signing, the XML is checked against ZATCA's main business rules (types and flags,
  dates, references, seller and buyer data, VAT categories and exemption reasons, every total, line rounding,
  advance deduction, decimals). Block On Errors (default) stops the invoice with a clear list; Warn Only records
  the warnings on the Fatoora Invoice. ZATCA stays the final authority.
- **B2C batches**: simplified invoices can be sent every 10 minutes instead of on submit.
- **Devices per branch or cost center**: the device is chosen by POS profile, then branch, then cost center, then
  the company default.
- **Certificate renewal**: Renew Certificate on the device with a renewal OTP. A new key and CSR are created; the
  invoice counter and chain continue. If the renewal fails, the current certificate stays in use.
- **Print format** Fatoora Tax Invoice (bilingual): invoice kind and flags, supply dates, references, item and
  invoice discounts, charges, advances deducted, VAT in SAR for foreign currency, bank details from settings.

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
  24-hour deadline, duplicate UUIDs, row-wise tax rounding in Accounts Settings, missing advance item.
- **Data quality** section on the monitor: invoices whose printed VAT differs from the e-invoice VAT, invoices with
  local validation warnings, duplicate UUIDs and the count of each invoice kind.
- **Alerts** to Fatoora Managers (email + bell) and extra addresses: rejection (immediately), invoices not accepted
  after N hours, critical health, certificate and CR expiry. A bilingual daily summary email at 07:00.
- **Reports**: ZATCA Compliance Audit, ZATCA VAT Reconciliation (by day, month or company), ZATCA Error Analysis,
  ZATCA Missing Invoices.
- **Workspace** "ZATCA" with live counts of waiting and rejected invoices.

## Install (Frappe Cloud)

1. Push this repository to GitHub, add it to your bench group, deploy, and install `neotec_fatoora` on the site.
2. Roles: give **Fatoora Manager** to whoever owns ZATCA (setup, resend, alerts) and **Fatoora User** to anyone who
   should only watch the monitor.
3. Fatoora Settings > Setup > Create KSA Tax Templates for each company. Then charge accounts, local validation, B2C mode, discounts mode,
   advance payment item, bank account, alert emails, daily summary, API log retention.
   In Accounts Settings untick row-wise tax rounding.
   On each tax template set the ZATCA tax category (and the reason for 0% templates).
4. Create a Fatoora Device, environment Simulation first, connect with the OTP, submit test invoices, then create a
   Production device.

Do not install it on a site that has Neotec SaaS Hub (it already contains this engine; installation is refused).
If another ZATCA app is installed, the settings and the monitor warn you: only one app should send a company's
invoices.

## Development

- `python dev/gen_doctypes.py` - DocType JSON from `dev/doctype_specs.py`
- `python dev/extract_strings.py && python dev/build_translations.py` - Arabic (`translations/ar.csv`, `locale/ar.po`)
- `python verify_tree.py`, `python tests/test_zatca_offline.py`, `python tests/test_monitor_offline.py`,
  `python tests/test_rules_offline.py`,
  `python tests/test_tax_templates_offline.py`,
  `python tests/test_v14_offline.py`,
  `python tests/test_v141_offline.py`, `python tests/test_v142_offline.py`,
  `python tests/test_v143_offline.py`,
  `python tests/test_v144_offline.py`,
  `python tests/test_v145_offline.py`,
  `python tests/test_v146_offline.py`,
  `python tests/test_v147_offline.py`,
  `python tests/test_v148_offline.py`
- Staging: `bench --site <site> run-tests --app neotec_fatoora`

## Changelog

- **1.5.5** Connect: the device log first states the VAT number sent to ZATCA and where it comes from (device or Company
  Tax ID), the seller name and the environment, so an OTP from another taxpayer or portal is easy to spot. The OTP box no
  longer rewrites itself while typing; the OTP is cleaned once on Connect and again on the server (Arabic digits, spaces).
- **1.5.4** When ZATCA refuses an OTP (Invalid-OTP) while connecting or renewing, the device log explains it: which portal
  the device's environment needs (Sandbox fixed OTP, Simulation Portal, or the main portal for Production), and that each
  OTP works once, for one hour, for one VAT number.
- **1.5.3** New devices treat invoices as standard (B2B) when the customer type is Company (and it has a VAT number);
  existing devices keep their setting.
- **1.5.2** The automatic tax setup is decided by tax settings only: a company is left alone when it has VAT accounts in
  Fatoora Settings, sales or purchase tax templates or tax rules. Invoices or a ZATCA device alone no longer stop it, so
  a company that has invoiced without tax templates is set up. Companies 1.5.1 skipped for that reason are set up on this
  migrate. A site that never saved Fatoora Settings counts as automatic setup on. Fatoora Settings > VAT Accounts shows
  each company's state (ready, own setup, not set up, with the reason when it failed) and Set Up Now.
- **1.5.1** The automatic tax setup never touches a company that is set up already: it runs only for a Saudi company with
  no VAT accounts in Fatoora Settings, no sales or purchase tax templates, no tax rules, no ZATCA device and no invoices.
  Any other company is marked as set up and gets a comment saying what it already has; nothing of it is changed. Sites
  already working with ZATCA keep advance and retention fields on their invoices; only new sites start simple.
- **1.5.0** Ready out of the box for simple taxpayers:
  - Seller entered once: name, Arabic name, VAT (Tax ID) and CR come from the Company, the national address from the
    company address. Device seller fields are optional overrides for a branch; the device shows what it will send and
    where each value comes from. Nothing is copied, so a correction on the Company reaches every device. The Company form
    lists what ZATCA still needs. A Tax ID change under a connected device is refused.
  - Automatic tax setup once per Saudi company (new company or after migrate): Output VAT 15% and Input VAT 15%
    accounts (unless mapped already), mapped in Fatoora Settings, and all KSA tax templates with KSA VAT 15% as default.
    Companies that already invoice before this version are left alone. Fatoora Settings > Set Up New Saudi Companies
    Automatically turns it off.
  - Replace a VAT account in Fatoora Settings and our tax templates move to the new account; renames carry over as usual.
  - Simple invoices: advance (386) and retention fields are hidden unless Use Advance Payment Invoices / Use Retention is
    on (switched on automatically where a site already uses them) or the invoice already has them.
  - Defaults: Fatoora print format not forced, credit notes for invoices outside ERPNext allowed.
- **1.4.17** Connect and Renew dialogs on Fatoora Device: Open Fatoora Portal opens fatoora.zatca.gov.sa in a window
  beside the form with the steps for the environment, Paste OTP reads it from the clipboard, the OTP box keeps 6 digits
  (Arabic digits converted), and the dialog shows until when a freshly generated OTP stays valid.
- **1.4.16** ZATCA changes since 2025 checked against the app:
  - Duplicate checks (live since Aug 2025): a clearance answered 208 (already cleared) is taken as cleared and the cleared
    copy ZATCA returns is stored; it was treated as a failure and resent. 409 on reporting stays reported. Both note it.
  - Other Seller/Buyer ID formats: TIN must be 10 digits starting with 3 (others already checked).
  - Invoice type flags 8 (Continuous Supply) and 9 (Government B2G supply) on Sales/POS Invoices; customers can be marked
    Government Entity. A B2G invoice must be standard and carry the Contract Reference (BR-KSA-92). The 9-digit code is
    sent only when one of these is set; other invoices keep the 7-digit code.
  - ZATCA Updates watch: daily, reads ZATCA's developer announcements and its e-invoice specifications, laws and
    regulations, and SDK pages; anything new becomes a Fatoora Update and Fatoora Managers are notified. Changes the
    app already handles are recorded as handled with the version. Fatoora Settings > Updates.
- **1.4.15** Print PDF/A-3 dialog on accepted invoices (form menu and ZATCA > Print PDF/A-3): choose the print format,
  letter head (or none) and language; the PDF carries the accepted e-invoice XML as an embedded file and is attached to
  the invoice (replacing an earlier one) or downloaded. The embedded XML is now declared as text/xml correctly (it was
  written as text#2Fxml, which PDF/A validators flag).
- **1.4.14** The e-invoice XML ZATCA accepted is attached to the invoice as a private file: '<invoice>-zatca-cleared.xml'
  (the XML ZATCA returned) for standard invoices, '<invoice>-zatca-reported.xml' (the signed XML) for simplified ones.
  Resending replaces the earlier copy. Invoice > ZATCA > Attach ZATCA XML re-attaches it; Fatoora Settings > Setup >
  Attach XML To Accepted Invoices does it once for invoices accepted before this version.
- **1.4.13** ZATCA stamp on submitted Sales, POS and self-billed Purchase Invoices: a round stamp at the top right of
  the form shows Cleared or Reported (green, with the date ZATCA accepted it), Not yet sent or Not sent (amber) and
  Rejected (red). Under an amber or red stamp a card gives the reason with a Resend link; an invoice accepted with
  warnings lists them. Click the stamp for the full ZATCA result. The card can be hidden; on phones the stamp sits
  above the fields.
- **1.4.12** Create KSA Tax Templates no longer depends on the site's built scripts: its dialog ships with the Fatoora
  Settings and Company form scripts, which the site always serves current, so it opens even when the site's assets were
  not rebuilt after an update. The built scripts carry the app version, and Fatoora Settings shows a red notice when the
  browser loaded an older copy (invoice buttons depend on it). The VAT account picker in Fatoora Settings lists all ledger
  accounts under liabilities and assets.
- **1.4.11** Works alongside a Phase 1 VAT app that only adds a QR (nothing sent to ZATCA): the Arabic company name is
  copied into that app's field when it is empty, so it no longer refuses new Sales Invoices; once ZATCA has an invoice,
  our Phase 2 QR replaces that app's Phase 1 image in its QR field, so its print formats show the valid QR; the health
  check no longer flags it. Fatoora Settings > Setup > Fix QR Shown By Other VAT App does the same for invoices already
  accepted. Nothing changes on sites without such an app.
- **1.4.10** Create KSA Tax Templates works next to another app's templates: a template with our name that posts to
  other VAT accounts (for example one made by another VAT app) is left unchanged and ours is created as '<name> (ZATCA)'; the
  export tax rule follows it. The VAT accounts used (Fatoora Settings, or the ones chosen) get Account Type Tax when it
  is missing, so item tax templates are no longer refused. The dialog's account pickers list all ledger accounts under
  liabilities and assets, not only those already typed Tax.
- **1.4.9** Each discounted line carries a UNTDID 5189 reason code with its discount. The reason comes from the new Discount
  Reason (ZATCA) field on the item row, else the NeoCharges line reason (when installed), else the invoice discount reason,
  else 95 Discount. Line discounts are worked out from the printed prices so net + discount = gross exactly. Local validation
  refuses unknown line reason codes and warns when quantity x net price differs from the line amount. Check ZATCA lists each
  line's reason and warns about VAT-inclusive rows that cannot split exactly into net + VAT. Two new test-run scenarios
  (per-line reasons; invoice discount across 15% and zero-rated lines), 21 in all.
- **1.4.8** ZATCA fields now have their own 'ZATCA' tab, after the form's last tab, on Sales Invoice, POS Invoice,
  Purchase Invoice, Customer, Supplier and Company, instead of sitting in More Info or other tabs. On invoices the
  tab has sections for invoice type, reason and status; invoice kind; original invoices and advances; retention.
  Existing sites move the fields on the next migrate; no data changes.

- **1.4.7** Testing before Production: 'Run Test Invoices' on a Simulation or Sandbox device sends 19 test invoices,
  one per supported scenario, through the real signing and sending path and records ZATCA's answer per scenario in a
  Fatoora Test Run ('Ready for Production' or ZATCA's codes). Production devices are refused. Site binding: a device
  remembers the site where it was connected, and a Production device sends nothing from any other site, so a
  restored staging copy can never report real invoices ('This Is The Production Site' confirms a genuine move).
  Connect dialog explains each environment's OTP. See 'Neotec Fatoora Simulation Test Plan'.

- **1.4.6** Invoice lock: once an invoice is signed for ZATCA (or issued with its Phase 1 QR) it cannot be cancelled,
  amended or deleted, whatever its sending status, and nothing that appears in the e-invoice can change after
  submit (customer, VAT number, dates, items, quantities, prices, taxes, totals, references, ZATCA fields).
  Corrections go through credit and debit notes, which stay allowed, as do remarks, other custom fields and
  ledger-only changes (income account, cost center, project). A standard invoice ZATCA rejected at clearance can
  still be cancelled. Cancel and Delete are hidden on locked invoices, ZATCA records cannot be deleted, and the lock
  can be switched off in Fatoora Settings (accepted invoices stay locked regardless).

- **1.4.5** Fix: Create KSA Tax Templates was all-or-nothing, so one account, template or rule that ERPNext
  refused (for example an item tax template on a VAT account without account type Tax) rolled back everything and
  nothing was created. Each step now runs on its own; refusals are listed with ERPNext's reason and logged, and the
  rest is created. The dialog previews what will be created and what already exists, flags existing templates that
  use other VAT accounts or have no ZATCA category, and warns about VAT accounts whose type is not Tax.

- **1.4.4** ZATCA Customer Type on every customer (VAT Registered Business, Business Not VAT Registered,
  Individual, Foreign Customer) decides the IDs required and whether invoices are standard (B2B) or simplified
  (B2C): businesses and foreign customers always get tax invoices. Tax ID is mandatory for VAT registered
  businesses, ZATCA Buyer ID Type and Number for businesses that are not, each in its exact format (TIN 10 digits
  added). Customers created without a type (import, till, converted lead) get it from their customer type, VAT
  number and address; older customers are checked at invoice submit and in Check ZATCA. Why not synced: every
  invoice and ZATCA record now carries the reason it is not accepted (sending paused, scheduler off, background
  sending not running, waiting for its batch, ZATCA unreachable, credentials refused, rejected with codes) and the
  next try, with every ZATCA error and warning kept in full. Unexpected failures while sending are recorded on the
  invoice instead of only in the Error Log.

- **1.4.3** Check ZATCA on drafts: a button on draft Sales, POS and self-billed Purchase Invoices runs every check
  that submitting runs, builds and signs the e-invoice in memory with the device's real key and next counter, and
  checks it against ZATCA's business rules. It lists every problem at once (reason, customer VAT, ID and national
  address, supplier details, VAT rows, device and certificate, totals, earlier invoices waiting) and says whether the
  invoice is ready to submit, how it will be sent and what totals ZATCA will receive, with an XML preview to
  download. Nothing is saved or sent and the counter does not move. Optionally runs after every draft save.

- **1.4.2** Exact formats for buyer and seller, checked on save and again before sending: VAT exactly 15 digits
  starting and ending with 3; CR exactly 10 digits; national ID (10, starts with 1), Iqama (10, starts with 2) and
  700 number (10, starts with 7); building and additional numbers exactly 4 digits; postal code exactly 5 digits;
  OTP exactly 6 digits. Only 0-9 count as digits; Arabic-Indic digits and spaces typed in are converted on save.
  Checked on Customer, Supplier, Address and Fatoora Device. The seller ID is mandatory; a self-billing supplier
  needs its CR; simplified invoices that carry a buyer address are checked too. Fix: self-billed invoices now
  include the company's additional number as buyer.

- **1.4.1** Fix: signed XML was damaged by Frappe's HTML clean-up when the ZATCA record was saved, so ZATCA could
  not read it. XML is now written directly and excluded from the clean-up; damaged records are restored on migrate
  and on send, only when the restored invoice's hash equals the hash recorded at signing. Credit and debit notes
  need a real reason ("No Remarks" and similar are refused; POS returns use a reason from settings). Every Saudi
  address needs the full national address, including the 4-digit additional number, which is now sent for the buyer
  too; devices need it as well. The app reads only its own fields; other e-invoicing apps are flagged by the health
  check and Fatoora Tax Invoice becomes the default Sales Invoice print.

- **1.4.0** Self-billed Purchase Invoices cleared with ZATCA, retention on Sales Invoices with journal entry and
  Retention Register, KSA VAT Return report (boxes 1-16 with ledger check), input and output VAT account types,
  several devices per POS profile by cashier, self-billed print format.

- **1.3.0** Ready-made KSA tax setup per company: VAT accounts, 15 sales, 6 purchase and 9 item tax templates with
  ZATCA categories and exemption reasons, reverse charge for imported services, export tax rule. ZATCA fields on
  Purchase Taxes and Charges Template.

- **1.2.0** Invoice scenarios: invoice kinds (export, third party, nominal, summary), supply dates, several original
  invoices on credit and debit notes (also outside ERPNext), advance payment invoices and their deduction, document
  discounts with reasons, charges with reasons, item price discounts, rounding, PO and contract references, Arabic
  buyer name, profit margin scheme. Local validation before sending, B2C batch mode, devices per branch or cost
  center, certificate renewal, data-quality checks on the monitor and health check, new print format.

- **1.1.0** Tax template link: VAT accounts per company, ZATCA category and exemption reason on Sales Taxes and
  Charges Template and Item Tax Template, invoice checks on submit, tax template checks in the health check and the
  monitor.
- **1.0.0** First release: the ZATCA engine from Neotec SaaS Hub 1.2.1 as a standalone app, plus Fatoora Settings,
  Fatoora API Log, health checks, alerts, daily summary, ZATCA Monitor page, three new reports and the ZATCA workspace.
