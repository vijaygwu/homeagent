"""The agents' commands. Importing this package registers both of them."""

from importlib import import_module

for _module in (
    "receive_invoice_email",
    "log_invoice_coding",
):
    import_module(f"{__name__}.{_module}")
