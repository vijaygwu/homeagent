"""The inspections' commands. Importing this package registers the seven
there are."""

from importlib import import_module

for _module in (
    "add_inspection_photograph",
    "close_violation",
    "make_violation_notice",
    "record_inspection_finding",
    "record_inspection_rule",
    "start_inspection_round",
    "withdraw_inspection_photograph",
):
    import_module(f"{__name__}.{_module}")
