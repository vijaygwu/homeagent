"""The vendors' commands. Importing this package registers the three there
are."""

from importlib import import_module

for _module in (
    "record_vendor_insurance",
    "record_vendor_license",
    "record_vendor_tax_form",
):
    import_module(f"{__name__}.{_module}")
