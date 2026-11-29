"""The agents' commands. Importing this package registers all seven of
them: the two of the invoice agent, the three of the lender
questionnaire agent, the one of the board report agent and the one of
the close agent."""

from importlib import import_module

for _module in (
    "receive_invoice_email",
    "log_invoice_coding",
    "receive_lender_questionnaire",
    "finalize_lender_questionnaire",
    "log_questionnaire_draft",
    "log_board_report_draft",
    "log_close_preparation",
):
    import_module(f"{__name__}.{_module}")
