"""The standard chart of accounts, as data.

`set_up_ledger` creates these two funds and 26 accounts for an association.
The table is the one in docs/specs/m1-ledger.md, derived from the balance
sheets of the statements in docs/decision-logs/0010, with the two accounts
of docs/specs/m1-7-bank-reconciliation.md for what a bank charges and pays:
bank fees in the operating fund and interest income in the reserve fund.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ChartFund:
    code: str
    name: str


@dataclass(frozen=True)
class ChartAccount:
    fund: str
    code: str
    # The fixed name the commands find the account by.
    role: str
    name: str
    type: str
    subledger: str


FUNDS = (
    ChartFund("operating", "Operating fund"),
    ChartFund("reserve", "Reserve fund"),
)

ACCOUNTS = (
    ChartAccount(
        "operating", "1000", "operating_cash", "Operating cash", "asset", "none"
    ),
    ChartAccount(
        "operating",
        "1200",
        "assessments_receivable",
        "Assessments receivable",
        "asset",
        "owner",
    ),
    ChartAccount(
        "operating",
        "2000",
        "operating_payable",
        "Accounts payable",
        "liability",
        "vendor",
    ),
    ChartAccount(
        "operating",
        "2100",
        "prepaid_assessments",
        "Prepaid assessments",
        "liability",
        "owner",
    ),
    ChartAccount(
        "operating",
        "2900",
        "due_to_reserve",
        "Due to (from) reserve fund",
        "liability",
        "none",
    ),
    ChartAccount(
        "operating",
        "3000",
        "operating_fund_balance",
        "Operating fund balance",
        "equity",
        "none",
    ),
    ChartAccount(
        "operating",
        "4000",
        "operating_assessment_revenue",
        "Assessments",
        "revenue",
        "none",
    ),
    ChartAccount(
        "operating", "6100", "expense_landscaping", "Landscaping", "expense", "none"
    ),
    ChartAccount("operating", "6110", "expense_pool", "Pool", "expense", "none"),
    ChartAccount(
        "operating", "6120", "expense_janitorial", "Janitorial", "expense", "none"
    ),
    ChartAccount(
        "operating", "6130", "expense_pest_control", "Pest control", "expense", "none"
    ),
    ChartAccount(
        "operating", "6200", "expense_plumbing", "Plumbing", "expense", "none"
    ),
    ChartAccount(
        "operating", "6210", "expense_electrical", "Electrical", "expense", "none"
    ),
    ChartAccount(
        "operating", "6220", "expense_hvac", "Heating and cooling", "expense", "none"
    ),
    ChartAccount(
        "operating",
        "6230",
        "expense_general_handyman",
        "General repairs",
        "expense",
        "none",
    ),
    ChartAccount(
        "operating", "6240", "expense_tree_service", "Tree service", "expense", "none"
    ),
    ChartAccount(
        "operating", "6300", "expense_bank_fees", "Bank fees", "expense", "none"
    ),
    ChartAccount("reserve", "1500", "reserve_cash", "Reserve cash", "asset", "none"),
    ChartAccount(
        "reserve",
        "1900",
        "due_from_operating",
        "Due from (to) operating fund",
        "asset",
        "none",
    ),
    ChartAccount(
        "reserve",
        "2500",
        "reserve_payable",
        "Accounts payable, reserve",
        "liability",
        "vendor",
    ),
    ChartAccount(
        "reserve",
        "3500",
        "reserve_fund_balance",
        "Replacement fund balance",
        "equity",
        "none",
    ),
    ChartAccount(
        "reserve",
        "4500",
        "reserve_assessment_revenue",
        "Reserve assessments",
        "revenue",
        "none",
    ),
    ChartAccount(
        "reserve",
        "4600",
        "reserve_interest_income",
        "Interest income",
        "revenue",
        "none",
    ),
    ChartAccount("reserve", "7100", "expense_roofing", "Roofing", "expense", "none"),
    ChartAccount("reserve", "7200", "expense_painting", "Painting", "expense", "none"),
    ChartAccount("reserve", "7300", "expense_paving", "Paving", "expense", "none"),
)

# The two accounts that hold what the operating fund owes the reserve fund.
# They move together: post_entry refuses an entry in which they do not.
INTERFUND_ROLES = frozenset({"due_to_reserve", "due_from_operating"})
