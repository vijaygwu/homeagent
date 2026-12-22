"""The figures the assistant may show, in three groups of two
(docs/specs/m4-3-homeowner-assistant.md, "What the model is sent").

A group is shown whole. The names are those of `correspondence/sheet.py`,
which gives each figure its text and its value."""

FIGURE_GROUPS: dict[str, tuple[str, str]] = {
    "balance": ("owed", "paid_ahead"),
    "latest_payment": ("latest_payment", "latest_payment_day"),
    "latest_charge": ("latest_charge", "latest_charge_day"),
}
