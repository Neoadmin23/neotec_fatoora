"""v1.5.2: companies that the earlier rule skipped only for having invoices or a ZATCA device, and that have no tax
settings of their own, are set up by the automatic tax setup on this migrate."""


def execute():
	from neotec_fatoora.fatoora.autosetup import repair_skipped

	repair_skipped()
