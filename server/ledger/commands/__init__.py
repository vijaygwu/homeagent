"""The ledger's commands. Importing this package registers every one of them."""

from importlib import import_module

# The staff roles that may call every ledger command.
ADMIN_ACCOUNTANT = frozenset({"admin", "accountant"})

# Imported after the role set, which the command modules take from here.
for _module in (
    "set_up_ledger",
    "post_journal_entry",
    "reverse_journal_entry",
    "bill_assessment",
    "record_owner_payment",
    "record_vendor_invoice",
    "close_period",
    "approve_vendor_bill",
    "pay_vendor_bill",
    "open_bank_account",
    "import_bank_statement",
    "match_bank_statement",
    "match_bank_line",
    "record_bank_item",
    "transfer_between_funds",
    "reconcile_bank_account",
    "adopt_budget",
    "open_next_year",
    "close_fiscal_year",
    "record_vendor_bill_due_day",
):
    import_module(f"{__name__}.{_module}")
