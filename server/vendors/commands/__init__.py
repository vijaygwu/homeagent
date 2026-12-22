"""The vendors' commands. Importing this package registers the five there
are."""

from importlib import import_module

for _module in (
    "record_insurance_certificate",
    "record_vendor_insurance",
    "record_vendor_license",
    "record_vendor_tax_form",
    "set_liability_requirement",
):
    import_module(f"{__name__}.{_module}")
