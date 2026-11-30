"""The agents' commands. Importing this package registers all ten of
them: the two of the invoice agent, the three of the lender
questionnaire agent, the one of the board report agent, the one of
the close agent, and the three of the inbox's next step, which only a
person carries out."""

from importlib import import_module

for _module in (
    "receive_invoice_email",
    "log_invoice_coding",
    "receive_lender_questionnaire",
    "finalize_lender_questionnaire",
    "log_questionnaire_draft",
    "log_board_report_draft",
    "log_close_preparation",
    "mark_email_recorded",
    "mark_email_set_aside",
    "mark_emails_different",
):
    import_module(f"{__name__}.{_module}")
