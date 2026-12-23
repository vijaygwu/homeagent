"""The company fence, checked in the database itself."""

from typing import Any
from uuid import UUID

import pytest
from django.db import (
    IntegrityError,
    ProgrammingError,
    connection,
    connections,
    transaction,
)

from accounts.models import StaffUser
from conftest import TwoCompanies
from tenancy.context import set_company
from tenancy.models import Association, Unit
from tenancy.rls import RLS_NOT_FORCED

# Every table listed under "Tables" in the child 1 and child 2 specs, with
# the column its policy compares and the rows two_companies gives each company.
FENCED_TABLES = {
    "company": ("id", 1),
    "staff_user": ("company_id", 1),
    "association": ("company_id", 2),
    "unit": ("company_id", 2),
    "person": ("company_id", 2),
    "ownership": ("company_id", 2),
    "residency": ("company_id", 2),
    "board_seat": ("company_id", 2),
    "vendor": ("company_id", 1),
    "staff_assignment": ("company_id", 2),
    # Child 2. The fixture runs 57 commands per company: each leaves a stored
    # result and an audit entry, and the bootstrap call adds one more entry.
    # M3 piece 1 added the 36th command, `invite_owner`, and one more entry:
    # the owner's password is set outside the action layer, by
    # portal/logins.py, which writes its own.
    # M1 child 8 added the 37th, `adopt_budget`.
    # M3 piece 2 added the 38th, `make_board_packet`: one more stored result
    # and one more audit entry.
    # M2 piece 1 added the 39th and the 40th, the fixture's last: two calls of
    # `record_document`, a declaration and an amendment to it.
    # M1 child 9 added the 41st, `close_fiscal_year`, on the second
    # association, straight after its January is closed.
    # M4 agent 6 added the 42nd, the 43rd and the 44th, the fixture's last:
    # `receive_lender_questionnaire`, `log_questionnaire_draft` and
    # `finalize_lender_questionnaire`, each with a stored result and an audit
    # entry. `main` had 41 and 43 before them.
    # M4 agent 4 added the 45th, the fixture's last: `log_board_report_draft`,
    # with a stored result and an audit entry. `main` had 44 and 46 before it.
    # M4 agent 5, first piece, added the 46th, the fixture's last:
    # `log_close_preparation`, with a stored result and an audit entry.
    # `main` had 45 and 47 before it.
    # The vendors' records added the 47th, the 48th and the 49th, the
    # fixture's last: `record_vendor_tax_form`, `record_vendor_insurance`
    # and `record_vendor_license`, each with a stored result and an audit
    # entry. `main` had 46 and 48 before them.
    # The inbox's next step added the 50th, the 51st and the 52nd, the
    # fixture's last: `receive_invoice_email` for a second email,
    # `mark_emails_different` for the two and `mark_email_set_aside` for
    # the second, each with a stored result and an audit entry. `main` had
    # 49 and 51 before them.
    # The due days added the 53rd, the fixture's last:
    # `record_vendor_bill_due_day` for the first association's one bill,
    # with a stored result and an audit entry. `main` had 52 and 54 before
    # it.
    # Who checked and what was sent added the 54th to the 57th, the
    # fixture's last: `review_bank_reconciliation` for the reconciliation
    # of the second association's one statement, which the system actor
    # now makes where the admin made it, `record_packet_given` and
    # `record_packet_ratified` for the fixture's packet and
    # `record_answer_sheet_sent` for its answer sheet, each with a stored
    # result and an audit entry. `main` had 53 and 55 before them. The
    # fixture gained no staff member.
    "agent": ("company_id", 1),
    "autonomy_setting": ("company_id", 1),
    "spend_cap": ("company_id", 1),
    "proposal": ("company_id", 1),
    "command_result": ("company_id", 57),
    "audit_entry": ("company_id", 59),
    # M1 child 2. Three of those commands are the ledger's: set_up_ledger on
    # the first association (2 funds, 26 accounts, 12 periods and an opening
    # entry of 4 lines), one general entry of 2 lines, and its reversal.
    # M1 child 3 adds three entries to the journal, counted below. M1 child 4
    # sets up a second ledger, on the second association, with no opening
    # entry: 2 more funds, 26 more accounts and 12 more periods. M1 child 6
    # adds the entry of one vendor payment, of 2 lines. M1 child 7 adds the
    # entry of one bank item, of 2 lines, on the second association. M1
    # child 9 adds the entry that closes that association's fiscal year
    # 2024-02, of 2 lines: the interest and the reserve fund's balance.
    "ledger_fund": ("company_id", 4),
    "ledger_account": ("company_id", 52),
    "ledger_period": ("company_id", 24),
    "journal_entry": ("company_id", 9),
    "journal_line": ("company_id", 21),
    # M1 child 3. Three more commands on the first association: an
    # assessment billed with no reserve share (an entry of 2 lines), a
    # payment larger than it (an entry of 3 lines, and one application), and
    # a vendor invoice (an entry of 2 lines).
    "owner_charge": ("company_id", 1),
    "owner_payment": ("company_id", 1),
    "owner_application": ("company_id", 1),
    "vendor_bill": ("company_id", 1),
    # M1 child 4. Two more commands, on the second association: set_up_ledger
    # with no opening cash, and close_period for its January, which stores
    # one balance per account.
    "period_balance": ("company_id", 26),
    # M1 child 6. Two more commands, on the first association: its bill is
    # approved, and then paid by check.
    "vendor_bill_approval": ("company_id", 1),
    "vendor_payment": ("company_id", 1),
    # M1 child 7. Four more commands, on the second association, before its
    # January is closed: a bank account is opened behind its reserve cash,
    # a statement of one line of interest is taken in, the interest is
    # recorded, which matches the line to the entry, and the statement is
    # reconciled.
    "bank_account": ("company_id", 1),
    "bank_statement": ("company_id", 1),
    "bank_line": ("company_id", 1),
    "bank_match": ("company_id", 1),
    "bank_reconciliation": ("company_id", 1),
    # M4 agent 1. Two more commands: one email is taken in, and the coding
    # of it by the fixture's agent is logged. It needs a person, so no
    # proposal comes of it. The inbox's next step takes in a second email,
    # which has no coding, so the company holds two emails and one coding.
    "inbound_email": ("company_id", 2),
    "invoice_coding": ("company_id", 1),
    # M3 piece 1. One more command, and one use of a link: the first person
    # is invited to the owner portal by the admin and sets a password, so
    # each company holds one invite and one login.
    "portal_user": ("company_id", 1),
    "portal_invite": ("company_id", 1),
    # M1 child 8. One more command, on the first
    # association: a budget is adopted for the fiscal year from 2025-01,
    # with two accounts by twelve months.
    "ledger_budget": ("company_id", 1),
    "ledger_budget_line": ("company_id", 24),
    # M3 piece 2. One more command, on the second
    # association: a board packet is made for its closed January.
    "board_packet": ("company_id", 1),
    # M2 piece 1. Two more commands, the fixture's last, on the first
    # association: a declaration of two sections is recorded, and an
    # amendment to it of one section.
    "document": ("company_id", 2),
    "document_section": ("company_id", 3),
    # M1 child 9. One more command, on the second association, whose fiscal
    # year starts in February: its fiscal year 2024-02, which holds the
    # closed January 2025 and nothing else, is closed.
    "ledger_fiscal_year_close": ("company_id", 1),
    # M4 agent 6. Three more commands, the fixture's last, for the unit of
    # the second association: a lender questionnaire of two questions is
    # taken in, the draft of it by the fixture's agent is logged, which
    # needs a person, so no proposal comes of it, and the admin finalizes
    # two answers.
    "lender_questionnaire": ("company_id", 1),
    "questionnaire_draft": ("company_id", 1),
    "questionnaire_answer_sheet": ("company_id", 1),
    # M4 agent 4. One more command, the fixture's last, on the second
    # association: the system logs that the board report agent's draft of
    # its closed January needs a person, so no proposal comes of it.
    "board_report_draft": ("company_id", 1),
    # M4 agent 5, first piece. One more command, the fixture's last, on the
    # second association: the system logs that the close agent's
    # preparation of its open February needs a person, so no proposal
    # comes of it.
    "close_preparation": ("company_id", 1),
    # The vendors' records. Three more commands, the fixture's last, for
    # the company's one vendor: the admin records a tax form, a general
    # liability certificate and a license.
    "vendor_tax_form": ("company_id", 1),
    "vendor_insurance_certificate": ("company_id", 1),
    "vendor_license": ("company_id", 1),
    # The inbox's next step. Three more commands, the fixture's last: a
    # second email is taken in, the admin calls it and the first different
    # invoices, and sets the second aside.
    "email_handling": ("company_id", 1),
    "different_invoices": ("company_id", 1),
    # The due days. One more command, the fixture's last: the admin gives
    # the first association's one bill a due day.
    "vendor_bill_due_day": ("company_id", 1),
    # Who checked and what was sent. Four more commands, the fixture's
    # last: the admin reviews the reconciliation the system made, records
    # that the fixture's packet was given to the board and that its review
    # was ratified, and records that the fixture's answer sheet was sent.
    "reconciliation_review": ("company_id", 1),
    "packet_delivery": ("company_id", 1),
    "packet_ratification": ("company_id", 1),
    "answer_sheet_delivery": ("company_id", 1),
    # Inspections by hand. The fixture gains nothing: no command of the
    # seven is among its 57, so a company holds no row of the ten tables.
    # inspections/tests/test_fence.py holds a row of each for each of two
    # companies and shows that neither reads the other's.
    "inspection_rule": ("company_id", 0),
    "inspection_round": ("company_id", 0),
    "inspection_photograph": ("company_id", 0),
    "inspection_photograph_image": ("company_id", 0),
    "inspection_photograph_withdrawal": ("company_id", 0),
    "violation": ("company_id", 0),
    "violation_closing": ("company_id", 0),
    "inspection_finding": ("company_id", 0),
    "violation_notice": ("company_id", 0),
    "violation_notice_sighting": ("company_id", 0),
    # The agent that reads the photographs. The fixture gains nothing: no
    # command of the three is among its 57, so a company holds no row of
    # the five tables. inspections/tests/test_reading_tables.py holds a
    # row of each for each of two companies and shows that neither reads
    # the other's.
    "photograph_reading": ("company_id", 0),
    "photograph_reading_rule": ("company_id", 0),
    "photograph_reading_proposal": ("company_id", 0),
    "violation_closing_proposal": ("company_id", 0),
    "photograph_look": ("company_id", 0),
    # Owners' emails, answered by hand. The fixture gains nothing: no
    # command of the three is among its 57, so a company holds no row of
    # the three tables. correspondence/tests/test_fence.py holds a row of
    # each for each of two companies and shows that neither reads the
    # other's.
    "owner_email": ("company_id", 0),
    "owner_reply": ("company_id", 0),
    "owner_email_handling": ("company_id", 0),
    # The agent that drafts replies to owners' emails. The fixture gains
    # nothing: `log_owner_reply_draft` is not among its 57, so a company
    # holds no row of the table. correspondence/tests/test_draft_tables.py
    # holds a row for each of two companies and shows that neither reads
    # the other's.
    "owner_reply_draft": ("company_id", 0),
    # Owners' questions asked in the portal. The fixture gains nothing: no
    # command of the six is among its 57, so a company holds no row of
    # the five tables. assistant/tests/test_tables.py holds a row of each for
    # each of two companies and shows that neither reads the other's.
    "owner_question": ("company_id", 0),
    "owner_question_handling": ("company_id", 0),
    "assistant_answer": ("company_id", 0),
    "assistant_reading": ("company_id", 0),
    "person_asked": ("company_id", 0),
    # A vendor's own view. The fixture gains nothing: neither command of
    # the two is among its 57, so a company holds no row of the two tables.
    # vendorportal/tests/test_tables.py holds rows of each for each of two
    # companies and shows that neither reads the other's.
    "vendor_portal_invite": ("company_id", 0),
    "vendor_portal_user": ("company_id", 0),
    # The invoices vendors send. The fixture gains nothing: neither command
    # of the two is among its 57. vendorportal/tests/test_submission_tables.py
    # holds a row of each for each of two companies and shows that neither
    # reads the other's.
    "vendor_submission": ("company_id", 0),
    "vendor_submission_return": ("company_id", 0),
    # Architectural requests. The fixture gains nothing: no command of the
    # four is among its 57. architectural/tests/test_tables.py holds a row
    # of each for each of two companies and shows that neither reads the
    # other's.
    "architectural_request": ("company_id", 0),
    "architectural_decide_by": ("company_id", 0),
    "architectural_decision": ("company_id", 0),
    "architectural_reading": ("company_id", 0),
    # What insurance a vendor must carry, and what stands on a certificate
    # beside its days. The fixture gains nothing: neither command of the
    # two is among its 57, and the certificate it records has no detail.
    # vendors/tests/test_insurance_tables.py holds a row of each for each
    # of two companies and shows that neither reads the other's.
    "liability_requirement": ("company_id", 0),
    "vendor_insurance_detail": ("company_id", 0),
    # An association's rule sheet. The fixture gains nothing: no command of
    # the three is among its 57. onboarding/tests/test_tables.py holds a row
    # of each for each of two companies and shows that neither reads the
    # other's.
    "sheet_request": ("company_id", 0),
    "sheet_reading": ("company_id", 0),
    "association_rule": ("company_id", 0),
    # Reserve plans. The fixture gains nothing: `save_reserve_plan` is not
    # among its 57. reserves/tests/test_tables.py holds a row for each of
    # two companies and shows that neither reads the other's.
    "reserve_plan": ("company_id", 0),
    # The agents' track record. The fixture gains nothing: no command of the
    # three is among its 57. agents/tests/test_invoice_checks_tables.py holds
    # a row of each for each of two companies and shows that neither reads
    # the other's.
    "invoice_check": ("company_id", 0),
    "invoice_check_ruling": ("company_id", 0),
    "invoice_mistake": ("company_id", 0),
}

# The references between fenced tables that child 1 and the ledger create.
SAME_COMPANY_REFERENCES = {
    ("unit", "association_id", "association"),
    ("ownership", "unit_id", "unit"),
    ("ownership", "person_id", "person"),
    ("residency", "unit_id", "unit"),
    ("residency", "person_id", "person"),
    ("board_seat", "association_id", "association"),
    ("board_seat", "person_id", "person"),
    ("staff_assignment", "association_id", "association"),
    ("staff_assignment", "staff_user_id", "staff_user"),
    # M1 child 2: every reference the ledger's five tables make.
    ("ledger_fund", "association_id", "association"),
    ("ledger_account", "association_id", "association"),
    ("ledger_account", "fund_id", "ledger_fund"),
    ("ledger_period", "association_id", "association"),
    ("journal_entry", "association_id", "association"),
    ("journal_entry", "period_id", "ledger_period"),
    ("journal_entry", "reverses_entry_id", "journal_entry"),
    ("journal_line", "association_id", "association"),
    ("journal_line", "entry_id", "journal_entry"),
    ("journal_line", "account_id", "ledger_account"),
    ("journal_line", "fund_id", "ledger_fund"),
    ("journal_line", "unit_id", "unit"),
    ("journal_line", "vendor_id", "vendor"),
    # M1 child 3: every reference the four document tables make.
    ("owner_charge", "association_id", "association"),
    ("owner_charge", "unit_id", "unit"),
    ("owner_charge", "entry_id", "journal_entry"),
    ("owner_payment", "association_id", "association"),
    ("owner_payment", "unit_id", "unit"),
    ("owner_payment", "entry_id", "journal_entry"),
    ("owner_application", "association_id", "association"),
    ("owner_application", "unit_id", "unit"),
    ("owner_application", "charge_id", "owner_charge"),
    ("owner_application", "payment_id", "owner_payment"),
    ("owner_application", "entry_id", "journal_entry"),
    ("vendor_bill", "association_id", "association"),
    ("vendor_bill", "vendor_id", "vendor"),
    ("vendor_bill", "expense_account_id", "ledger_account"),
    ("vendor_bill", "entry_id", "journal_entry"),
    # M1 child 4: every reference the stored balances make.
    ("period_balance", "association_id", "association"),
    ("period_balance", "period_id", "ledger_period"),
    ("period_balance", "account_id", "ledger_account"),
    # M1 child 6: every reference an approval and a payment of a bill make.
    ("vendor_bill_approval", "association_id", "association"),
    ("vendor_bill_approval", "bill_id", "vendor_bill"),
    ("vendor_payment", "association_id", "association"),
    ("vendor_payment", "bill_id", "vendor_bill"),
    ("vendor_payment", "vendor_id", "vendor"),
    ("vendor_payment", "cash_account_id", "ledger_account"),
    ("vendor_payment", "entry_id", "journal_entry"),
    # M1 child 7: every reference the five bank tables make.
    ("bank_account", "association_id", "association"),
    ("bank_account", "cash_account_id", "ledger_account"),
    ("bank_statement", "association_id", "association"),
    ("bank_statement", "bank_account_id", "bank_account"),
    ("bank_statement", "period_id", "ledger_period"),
    ("bank_line", "association_id", "association"),
    ("bank_line", "statement_id", "bank_statement"),
    ("bank_match", "association_id", "association"),
    ("bank_match", "bank_line_id", "bank_line"),
    ("bank_match", "journal_line_id", "journal_line"),
    ("bank_reconciliation", "association_id", "association"),
    ("bank_reconciliation", "statement_id", "bank_statement"),
    # M4 agent 1: every reference a coding of an invoice email makes.
    ("invoice_coding", "email_id", "inbound_email"),
    ("invoice_coding", "agent_id", "agent"),
    ("invoice_coding", "proposal_id", "proposal"),
    # M3 piece 1: every reference the two portal tables make.
    ("portal_invite", "person_id", "person"),
    ("portal_invite", "invited_by_id", "staff_user"),
    ("portal_user", "person_id", "person"),
    ("portal_user", "password_invite_id", "portal_invite"),
    # M1 child 8: every reference the two budget tables make.
    ("ledger_budget", "association_id", "association"),
    ("ledger_budget_line", "association_id", "association"),
    ("ledger_budget_line", "budget_id", "ledger_budget"),
    ("ledger_budget_line", "account_id", "ledger_account"),
    # M3 piece 2: the two references a board packet makes.
    ("board_packet", "association_id", "association"),
    ("board_packet", "period_id", "ledger_period"),
    # M2 piece 1: every reference the two document tables make.
    ("document", "association_id", "association"),
    ("document", "amends_id", "document"),
    ("document_section", "association_id", "association"),
    ("document_section", "document_id", "document"),
    # M1 child 9: every reference a closed fiscal year makes.
    ("ledger_fiscal_year_close", "association_id", "association"),
    ("ledger_fiscal_year_close", "closing_entry_id", "journal_entry"),
    # M4 agent 6: every reference the three questionnaire tables make.
    ("lender_questionnaire", "association_id", "association"),
    ("lender_questionnaire", "unit_id", "unit"),
    ("questionnaire_draft", "questionnaire_id", "lender_questionnaire"),
    ("questionnaire_draft", "agent_id", "agent"),
    ("questionnaire_draft", "as_of_period_id", "ledger_period"),
    ("questionnaire_draft", "proposal_id", "proposal"),
    ("questionnaire_answer_sheet", "questionnaire_id", "lender_questionnaire"),
    ("questionnaire_answer_sheet", "as_of_period_id", "ledger_period"),
    # M4 agent 4: every reference a draft of a board report makes.
    ("board_report_draft", "association_id", "association"),
    ("board_report_draft", "period_id", "ledger_period"),
    ("board_report_draft", "proposal_id", "proposal"),
    # M4 agent 5, first piece: the two references a preparation of a close
    # makes. Its steps name their proposals in a list, not by a column.
    ("close_preparation", "association_id", "association"),
    ("close_preparation", "period_id", "ledger_period"),
    # The vendors' records: the one reference each of the three tables
    # makes.
    ("vendor_tax_form", "vendor_id", "vendor"),
    ("vendor_insurance_certificate", "vendor_id", "vendor"),
    ("vendor_license", "vendor_id", "vendor"),
    # The inbox's next step: every reference its two tables make. What a
    # person did with an email names the email, the bill where one was
    # recorded by hand, and the person; a pair that was called different
    # names its two emails and the person.
    ("email_handling", "email_id", "inbound_email"),
    ("email_handling", "bill_id", "vendor_bill"),
    ("email_handling", "staff_user_id", "staff_user"),
    ("different_invoices", "first_email_id", "inbound_email"),
    ("different_invoices", "second_email_id", "inbound_email"),
    ("different_invoices", "staff_user_id", "staff_user"),
    # The due days: the two references a bill's due day makes, its
    # association and its bill.
    ("vendor_bill_due_day", "association_id", "association"),
    ("vendor_bill_due_day", "bill_id", "vendor_bill"),
    # Who checked and what was sent: the two references each of the four
    # tables makes, to what the record is of and to the person who
    # recorded it.
    ("reconciliation_review", "reconciliation_id", "bank_reconciliation"),
    ("reconciliation_review", "reviewed_by_id", "staff_user"),
    ("packet_delivery", "packet_id", "board_packet"),
    ("packet_delivery", "recorded_by_id", "staff_user"),
    ("packet_ratification", "packet_id", "board_packet"),
    ("packet_ratification", "recorded_by_id", "staff_user"),
    ("answer_sheet_delivery", "answer_sheet_id", "questionnaire_answer_sheet"),
    ("answer_sheet_delivery", "recorded_by_id", "staff_user"),
    # Inspections by hand: every reference of one column the ten tables
    # make. The four references of several columns, a photograph's bytes to
    # the photograph and its SHA-256, a violation to the closing before it,
    # a closing to its violation and a finding to its violation, are held
    # by inspections/tests/test_database_rules.py and test_tables.py.
    ("inspection_rule", "association_id", "association"),
    ("inspection_rule", "document_id", "document"),
    ("inspection_round", "association_id", "association"),
    ("inspection_photograph", "round_id", "inspection_round"),
    ("inspection_photograph", "unit_id", "unit"),
    ("inspection_photograph_image", "photograph_id", "inspection_photograph"),
    ("inspection_photograph_withdrawal", "photograph_id", "inspection_photograph"),
    ("violation", "association_id", "association"),
    ("violation", "unit_id", "unit"),
    ("violation", "previous_closing_id", "violation_closing"),
    ("violation_closing", "violation_id", "violation"),
    ("violation_closing", "unit_id", "unit"),
    ("violation_closing", "photograph_id", "inspection_photograph"),
    ("inspection_finding", "photograph_id", "inspection_photograph"),
    ("inspection_finding", "rule_id", "inspection_rule"),
    ("inspection_finding", "violation_id", "violation"),
    ("violation_notice", "violation_id", "violation"),
    ("violation_notice", "rule_id", "inspection_rule"),
    ("violation_notice", "photograph_id", "inspection_photograph"),
    ("violation_notice_sighting", "notice_id", "violation_notice"),
    ("violation_notice_sighting", "finding_id", "inspection_finding"),
    # The agent that reads the photographs: every reference the five
    # tables make, each of one column.
    ("photograph_reading", "photograph_id", "inspection_photograph"),
    ("photograph_reading", "agent_id", "agent"),
    ("photograph_reading_rule", "reading_id", "photograph_reading"),
    ("photograph_reading_rule", "rule_id", "inspection_rule"),
    ("photograph_reading_proposal", "reading_id", "photograph_reading"),
    ("photograph_reading_proposal", "proposal_id", "proposal"),
    ("violation_closing_proposal", "violation_id", "violation"),
    ("violation_closing_proposal", "photograph_id", "inspection_photograph"),
    ("violation_closing_proposal", "agent_id", "agent"),
    ("violation_closing_proposal", "proposal_id", "proposal"),
    ("photograph_look", "photograph_id", "inspection_photograph"),
    ("photograph_look", "staff_user_id", "staff_user"),
    # Owners' emails, answered by hand: every reference its three tables
    # make, each of one column. A reply names its email, the association
    # whose documents it may cite, the home whose account it may cite and
    # the person who finalized it; what finished an email names the
    # email, the reply where there is one, and the person. An email names
    # no row.
    ("owner_reply", "email_id", "owner_email"),
    ("owner_reply", "association_id", "association"),
    ("owner_reply", "unit_id", "unit"),
    ("owner_reply", "staff_user_id", "staff_user"),
    ("owner_email_handling", "email_id", "owner_email"),
    ("owner_email_handling", "reply_id", "owner_reply"),
    ("owner_email_handling", "staff_user_id", "staff_user"),
    # The agent that drafts replies to owners' emails: every reference its
    # one table makes, each of one column. A draft names its email, the
    # agent, the association whose sections were sent, the home whose sheet
    # was sent where one was, and the proposal it waits as where it is
    # proposed.
    ("owner_reply_draft", "email_id", "owner_email"),
    ("owner_reply_draft", "agent_id", "agent"),
    ("owner_reply_draft", "association_id", "association"),
    ("owner_reply_draft", "unit_id", "unit"),
    ("owner_reply_draft", "proposal_id", "proposal"),
    # Owners' questions: every reference the five tables make. A question's
    # home is held to its association by a third key.
    ("owner_question", "portal_user_id", "portal_user"),
    ("owner_question", "association_id", "association"),
    ("owner_question", "unit_id", "unit"),
    ("owner_question_handling", "question_id", "owner_question"),
    ("owner_question_handling", "staff_user_id", "staff_user"),
    ("assistant_answer", "question_id", "owner_question"),
    ("assistant_answer", "staff_user_id", "staff_user"),
    ("assistant_answer", "agent_id", "agent"),
    ("assistant_reading", "question_id", "owner_question"),
    ("assistant_reading", "agent_id", "agent"),
    ("assistant_reading", "proposal_id", "proposal"),
    ("assistant_reading", "answer_id", "assistant_answer"),
    ("person_asked", "question_id", "owner_question"),
    # A vendor's own view: every reference the two tables of the vendor's
    # portal make, as the owner's portal's two make them, with a vendor in
    # a person's place.
    ("vendor_portal_invite", "vendor_id", "vendor"),
    ("vendor_portal_invite", "invited_by_id", "staff_user"),
    ("vendor_portal_user", "vendor_id", "vendor"),
    ("vendor_portal_user", "password_invite_id", "vendor_portal_invite"),
    # The invoices vendors send: every reference the two tables make.
    ("vendor_submission", "login_id", "vendor_portal_user"),
    ("vendor_submission", "vendor_id", "vendor"),
    ("vendor_submission", "association_id", "association"),
    ("vendor_submission_return", "submission_id", "vendor_submission"),
    ("vendor_submission_return", "staff_user_id", "staff_user"),
    # Architectural requests: every reference the four tables make.
    ("architectural_request", "portal_user_id", "portal_user"),
    ("architectural_request", "association_id", "association"),
    ("architectural_request", "unit_id", "unit"),
    ("architectural_request", "follows_id", "architectural_request"),
    ("architectural_decide_by", "request_id", "architectural_request"),
    ("architectural_decide_by", "association_id", "association"),
    ("architectural_decide_by", "staff_user_id", "staff_user"),
    ("architectural_decision", "request_id", "architectural_request"),
    ("architectural_decision", "association_id", "association"),
    ("architectural_decision", "replaces_id", "architectural_decision"),
    ("architectural_decision", "document_id", "document"),
    ("architectural_decision", "staff_user_id", "staff_user"),
    ("architectural_reading", "request_id", "architectural_request"),
    ("architectural_reading", "association_id", "association"),
    ("architectural_reading", "agent_id", "agent"),
    ("architectural_reading", "proposal_id", "proposal"),
    # What stands on a certificate names its certificate, and what is
    # required names nothing but its company.
    ("vendor_insurance_detail", "certificate_id", "vendor_insurance_certificate"),
    ("sheet_request", "association_id", "association"),
    ("sheet_request", "staff_user_id", "staff_user"),
    ("sheet_reading", "request_id", "sheet_request"),
    ("sheet_reading", "association_id", "association"),
    ("sheet_reading", "agent_id", "agent"),
    ("association_rule", "association_id", "association"),
    ("association_rule", "document_id", "document"),
    ("association_rule", "reading_id", "sheet_reading"),
    ("association_rule", "staff_user_id", "staff_user"),
    # Reserve plans: every reference the table makes.
    ("reserve_plan", "association_id", "association"),
    ("reserve_plan", "period_id", "ledger_period"),
    # The agents' track record: every reference the three tables make.
    ("invoice_check", "email_id", "inbound_email"),
    ("invoice_check", "coding_id", "invoice_coding"),
    ("invoice_check", "association_id", "association"),
    ("invoice_check", "vendor_id", "vendor"),
    ("invoice_check", "expense_account_id", "ledger_account"),
    ("invoice_check", "staff_user_id", "staff_user"),
    ("invoice_check_ruling", "check_id", "invoice_check"),
    ("invoice_check_ruling", "staff_user_id", "staff_user"),
    ("invoice_mistake", "email_id", "inbound_email"),
    ("invoice_mistake", "staff_user_id", "staff_user"),
}


def _rows(
    sql: str, params: list[Any] | None = None, using: str = "default"
) -> list[tuple[Any, ...]]:
    with connections[using].cursor() as cursor:
        cursor.execute(sql, params or [])
        return list(cursor.fetchall())


def _tables_with_company_id() -> set[str]:
    return {
        str(table)
        for (table,) in _rows(
            "SELECT table_name FROM information_schema.columns "
            "WHERE table_schema = 'public' AND column_name = 'company_id'"
        )
    }


@pytest.mark.django_db
def test_rls_every_fenced_table() -> None:
    """protects=every company table is fenced in the database;
    fails_when=a fenced table lacks RLS, the policy, or FORCE where required;
    no_claim=does not prove the policy expression is right;
    `test_cross_company_raw_sql` covers that.
    """
    fenced = _tables_with_company_id() | {"company"}
    # The listing must not be empty by accident: child 1's tables are in it.
    assert set(FENCED_TABLES) <= fenced

    flags = {
        str(name): (bool(enabled), bool(forced))
        for name, enabled, forced in _rows(
            "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity "
            "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND c.relkind = 'r'"
        )
    }
    policies = {
        str(table)
        for (table,) in _rows(
            "SELECT tablename FROM pg_policies "
            "WHERE schemaname = 'public' AND policyname = 'tenant_isolation'"
        )
    }
    problems = []
    for table in sorted(fenced):
        enabled, forced = flags[table]
        if not enabled:
            problems.append(f"{table}: row-level security is not enabled")
        if table not in policies:
            problems.append(f"{table}: no policy named tenant_isolation")
        if table not in RLS_NOT_FORCED and not forced:
            problems.append(f"{table}: row-level security is not forced")
    assert problems == []
    assert RLS_NOT_FORCED == {"staff_user"}


@pytest.mark.django_db(databases=["default", "owner"])
def test_same_company_fk_everywhere(two_companies: TwoCompanies) -> None:
    """protects=no row can reference another company's row;
    fails_when=a qualifying foreign key has no composite constraint, or a
    cross-company insert succeeds;
    no_claim=covers foreign keys present in the schema at test time.
    """
    foreign_keys = _foreign_keys()
    with_company_id = _tables_with_company_id()
    qualifying = {
        (child, columns[0], parent)
        for child, columns, parent, _ in foreign_keys
        if len(columns) == 1 and child in with_company_id and parent in with_company_id
    }
    # The listing must not be empty by accident: child 1's references are in it.
    assert SAME_COMPANY_REFERENCES <= qualifying
    missing = [
        (child, column, parent)
        for child, column, parent in sorted(qualifying)
        if (child, ("company_id", column), parent, ("company_id", "id"))
        not in foreign_keys
    ]
    assert missing == []

    # As the app role: a unit of company A pointing at an association of B.
    a, b = two_companies.a, two_companies.b
    set_company(a.id)
    with pytest.raises(IntegrityError) as app_error, transaction.atomic():
        Unit.objects.create(
            company_id=a.id,
            association_id=b.association_ids[0],
            label="cross",
            street="1 Cross Way",
            city="Springfield",
            postal_code="00000",
        )
    assert _constraint(app_error.value) == "unit_association_id_same_company"

    # As the owner role, which the fixture's uncommitted rows are invisible to:
    # make two companies and one association through the owner alias.
    owner_a = UUID("01960000-0000-7000-8000-00000000000a")
    owner_b = UUID("01960000-0000-7000-8000-00000000000b")
    association_ids = {}
    for company_id, name in ((owner_a, "Owner A"), (owner_b, "Owner B")):
        set_company(company_id, using="owner")
        _rows(
            "INSERT INTO company (id, name) VALUES (%s, %s) RETURNING id",
            [company_id, name],
            using="owner",
        )
        association_ids[company_id] = _rows(
            "INSERT INTO association (company_id, name, kind, state) "
            "VALUES (%s, %s, 'hoa', 'TX') RETURNING id",
            [company_id, f"{name} Association"],
            using="owner",
        )[0][0]
    assert _rows("SELECT current_user", using="owner") == [("homeagent_owner",)]
    set_company(owner_a, using="owner")
    insert_unit = (
        "INSERT INTO unit (company_id, association_id, label, street, city, postal_code) "
        "VALUES (%s, %s, 'cross', '1 Cross Way', 'Springfield', '00000') RETURNING id"
    )
    with (
        pytest.raises(IntegrityError) as owner_error,
        transaction.atomic(using="owner"),
    ):
        _rows(insert_unit, [owner_a, association_ids[owner_b]], using="owner")
    assert _constraint(owner_error.value) == "unit_association_id_same_company"
    # The same insert with the company's own association is accepted, so the
    # rejection above is the cross-company reference and nothing else.
    assert (
        len(_rows(insert_unit, [owner_a, association_ids[owner_a]], using="owner")) == 1
    )


def _foreign_keys() -> set[tuple[str, tuple[str, ...], str, tuple[str, ...]]]:
    """Every foreign key in the schema: (child, columns, parent, parent columns)."""
    columns_sql = (
        "(SELECT array_agg(a.attname::text ORDER BY k.ord) "
        "FROM unnest({key}) WITH ORDINALITY AS k(attnum, ord) "
        "JOIN pg_attribute a ON a.attrelid = {rel} AND a.attnum = k.attnum)"
    )
    rows = _rows(
        "SELECT c.conrelid::regclass::text, "
        + columns_sql.format(key="c.conkey", rel="c.conrelid")
        + ", c.confrelid::regclass::text, "
        + columns_sql.format(key="c.confkey", rel="c.confrelid")
        + " FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace "
        "WHERE c.contype = 'f' AND n.nspname = 'public'"
    )
    return {
        (str(child), tuple(columns), str(parent), tuple(parent_columns))
        for child, columns, parent, parent_columns in rows
    }


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


@pytest.mark.django_db
def test_cross_company_raw_sql(two_companies: TwoCompanies) -> None:
    """protects=company A's connection reads none of B's rows;
    fails_when=any fenced table returns a row of B, or any row with the
    setting empty;
    no_claim=two small companies from a fixture.
    """
    assert _rows("SELECT current_user") == [("homeagent_app",)]
    # The check is over every fenced table there is, not a list that could
    # fall behind the schema.
    assert set(FENCED_TABLES) == _tables_with_company_id() | {"company"}
    for company, other in (
        (two_companies.a, two_companies.b),
        (two_companies.b, two_companies.a),
    ):
        set_company(company.id)
        for table, (column, expected_rows) in FENCED_TABLES.items():
            seen = [row[0] for row in _rows(f"SELECT {column} FROM {table}")]
            assert seen == [company.id] * expected_rows, table
            # Asking for the other company's rows by id finds nothing either.
            assert (
                _rows(f"SELECT 1 FROM {table} WHERE {column} = %s", [other.id]) == []
            ), table

    set_company(None)
    for table in FENCED_TABLES:
        assert _rows(f"SELECT 1 FROM {table}") == [], table


@pytest.mark.django_db
def test_app_role_cannot_write_another_companys_rows(
    two_companies: TwoCompanies,
) -> None:
    """With A set, B's rows cannot be inserted, updated, moved into or deleted."""
    a, b = two_companies.a, two_companies.b
    set_company(a.id)

    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        Association.objects.create(
            company_id=b.id, name="Planted", kind="hoa", state="TX"
        )
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        Association.objects.filter(pk=a.association_ids[0]).update(company_id=b.id)

    assert (
        Association.objects.filter(pk__in=b.association_ids).update(name="Renamed") == 0
    )
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM vendor WHERE id = %s", [b.vendor_id])
        assert cursor.rowcount == 0

    set_company(b.id)
    names = set(Association.objects.values_list("name", flat=True))
    assert names == {"Birch Association 1", "Birch Association 2"}
    assert _rows("SELECT count(*) FROM vendor") == [(1,)]


@pytest.mark.django_db
def test_staff_lookup_is_the_only_way_past_the_fence(
    two_companies: TwoCompanies,
) -> None:
    """With no company set the app role sees no staff, yet staff_lookup finds
    an active user by email in any capitalization, and only id and company."""
    a = two_companies.a
    set_company(None)
    assert _rows("SELECT 1 FROM staff_user") == []
    expected = [(a.admin_id, a.id)]
    assert _rows("SELECT * FROM staff_lookup(%s)", [a.admin_email]) == expected
    assert _rows("SELECT * FROM staff_lookup(%s)", [a.admin_email.upper()]) == expected
    assert _rows("SELECT * FROM staff_lookup(%s)", ["nobody@example.com"]) == []

    set_company(a.id)
    StaffUser.objects.filter(pk=a.admin_id).update(is_active=False)
    set_company(None)
    assert _rows("SELECT * FROM staff_lookup(%s)", [a.admin_email]) == []
