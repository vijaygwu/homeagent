"""Every number and list the synthetic-world generator uses.

`generator.py` holds the rules; this file holds what they are applied to.
The lists the database constrains (kinds, board titles, trades, staff roles)
are repeated here so that the generator needs nothing from `django.db`; a
test compares them with the models.

A pair named `..._RANGE` is the two arguments of `randrange`, so the upper
bound is excluded. A table of `(below, value)` rows is read with a draw from
`randrange(100)`: the first row whose bound is above the draw wins.
"""

from dataclasses import dataclass

# The calendar. Dates are day offsets from the first day of FIRST_YEAR, and
# the events cover MONTHS months, which is DAYS days: 2025-01-01 to 2026-12-31.
FIRST_YEAR = 2025
MONTHS = 24
DAYS = 730

EMAIL_DOMAIN = "example.com"
PHONE_PREFIX = "555-01"
PHONE_SUFFIX_RANGE = (0, 100)


@dataclass(frozen=True)
class Scale:
    """What differs between the full world and the small one."""

    # (key, email, role) in creation order.
    staff: tuple[tuple[str, str, str], ...]
    # (value, how many associations get it), laid out in this order and shuffled.
    states: tuple[tuple[str, int], ...]
    kinds: tuple[tuple[str, int], ...]
    frequencies: tuple[tuple[str, int], ...]
    # Association i (from 0) goes to staff-manager-<(i mod managers) + 1>.
    managers: int
    # The first vendors are this many per trade, in trade-list order.
    vendors_per_trade: int
    # The total number of vendors is drawn from this range; None means the
    # per-trade vendors are all there are.
    vendor_total_range: tuple[int, int] | None


FULL = Scale(
    staff=(
        ("staff-admin", "admin@example.com", "admin"),
        ("staff-manager-1", "manager1@example.com", "manager"),
        ("staff-manager-2", "manager2@example.com", "manager"),
        ("staff-manager-3", "manager3@example.com", "manager"),
        ("staff-manager-4", "manager4@example.com", "manager"),
        ("staff-manager-5", "manager5@example.com", "manager"),
        ("staff-manager-6", "manager6@example.com", "manager"),
        ("staff-accountant-1", "accountant1@example.com", "accountant"),
        ("staff-accountant-2", "accountant2@example.com", "accountant"),
        ("staff-readonly", "readonly@example.com", "read_only"),
    ),
    states=(("FL", 20), ("TX", 15), ("CA", 15)),
    kinds=(("hoa", 25), ("condo", 15), ("townhome", 10)),
    frequencies=(("monthly", 35), ("quarterly", 10), ("annual", 5)),
    managers=6,
    vendors_per_trade=5,
    vendor_total_range=(100, 141),
)

SMALL = Scale(
    staff=(
        ("staff-admin", "admin@example.com", "admin"),
        ("staff-manager-1", "manager1@example.com", "manager"),
    ),
    states=(("FL", 1), ("TX", 1), ("CA", 1)),
    kinds=(("hoa", 1), ("condo", 1), ("townhome", 1)),
    frequencies=(("monthly", 1), ("quarterly", 1), ("annual", 1)),
    managers=1,
    vendors_per_trade=2,
    vendor_total_range=None,
)

SCALES = {"full": FULL, "small": SMALL}

# Company and associations.
COMPANY_KEY = "company"
COMPANY_NAME = "Synthetic Management Co. (seed {seed}, {scale})"
KIND_SUFFIX = {
    "hoa": "Homeowners Association",
    "condo": "Condominiums",
    "townhome": "Townhomes",
}
FISCAL_YEAR_START_MONTH = 1

# Units per association at full scale: BASE + (SPREAD * r**4) // DRAW**4 with
# r = randrange(DRAW). All sizes are redrawn together until their total is
# within UNITS_TOTAL_FULL, both ends included.
UNIT_SIZE_DRAW_FULL = 1_000_000
UNIT_SIZE_BASE_FULL = 20
UNIT_SIZE_SPREAD_FULL = 380
UNITS_TOTAL_FULL = (4_800, 5_200)
# Units per association at small scale: BASE + randrange(DRAW).
UNIT_SIZE_BASE_SMALL = 50
UNIT_SIZE_DRAW_SMALL = 101

# Owners and residents, each read with a draw from randrange(100).
ONE_OWNER_BELOW = 80
REUSE_OWNER_BELOW = 3
OWNER_OCCUPIED_BELOW = 85
TENANTS_RANGE = (1, 4)

# The board: this many distinct owners, seated in this order, then directors.
BOARD_SIZE_RANGE = (3, 8)
BOARD_TITLES = ("president", "treasurer", "secretary", "vice_president")
BOARD_TITLE_AFTER = "director"

# Vendor trades, in the order the database's check constraint lists them.
TRADES = (
    "landscaping",
    "pool",
    "roofing",
    "plumbing",
    "electrical",
    "hvac",
    "painting",
    "paving",
    "pest_control",
    "janitorial",
    "tree_service",
    "general_handyman",
)

# Assessments. Amounts are monthly; an event carries one period's worth.
PERIOD_MONTHS = {"monthly": 1, "quarterly": 3, "annual": 12}
ASSESSMENT_2025_UNIT_CENTS = 100
ASSESSMENT_2025_RANGE = (150, 651)
# 2026 is the 2025 amount raised by this many percent, rounded half up.
ASSESSMENT_RAISE_PERCENT_RANGE = (0, 9)

# Each association's money. Every draw here comes from a second stream,
# random.Random(seed + MONEY_SEED_OFFSET), so that no draw of the first
# stream moves. Four draws per association, in this order.
MONEY_SEED_OFFSET = 1_000_003
# The share of the monthly assessment that goes to the reserve fund, in
# percent, rounded half up to a cent.
RESERVE_PERCENT_RANGE = (10, 31)
# A month's operating invoices add up to this percent of the month's
# operating income, rounded down.
OPERATING_SPEND_PERCENT_RANGE = (82, 98)
# Opening cash, in months of the fund's 2025 income from every unit.
OPENING_OPERATING_MONTHS_RANGE = (2, 4)
OPENING_RESERVE_MONTHS_RANGE = (12, 61)

# Payments, per assessment, read with p = randrange(100). From the last bound
# up there is no payment. A payment dated after the last day is dropped.
PAID_EARLY_BELOW = 88
EARLY_DAYS_RANGE = (0, 11)
PAID_LATE_BELOW = 95
LATE_DAYS_RANGE = (1, 31)
PAID_VERY_LATE_BELOW = 98
VERY_LATE_DAYS_RANGE = (31, 121)
PAYMENT_METHODS = ((55, "ach"), (85, "check"), (100, "card"))

# Vendor invoices per association per month:
# min(MAX, max(MIN, BASE + (units + UNITS_ADDED) // UNITS_PER)).
INVOICE_COUNT_BASE = 8
INVOICE_COUNT_UNITS_ADDED = 4
INVOICE_COUNT_UNITS_PER = 8
INVOICE_COUNT_MIN = 10
INVOICE_COUNT_MAX = 60
# One invoice in this many is for a major trade; the rest are for the others.
# The major trades are paid from the reserve fund, the others from the
# operating fund.
MAJOR_TRADE_ONE_IN = 40
MAJOR_TRADES = ("roofing", "painting", "paving")
# Lowest and highest invoice weight, both included. The weight is the draw
# that used to be the amount in cents; the amount is now the weight's share
# of what the association may spend that month.
INVOICE_CENTS = {
    "landscaping": (30_000, 600_000),
    "pool": (30_000, 600_000),
    "janitorial": (30_000, 600_000),
    "pest_control": (30_000, 600_000),
    "plumbing": (15_000, 450_000),
    "electrical": (15_000, 450_000),
    "hvac": (15_000, 450_000),
    "general_handyman": (15_000, 450_000),
    "tree_service": (15_000, 450_000),
    "roofing": (200_000, 9_000_000),
    "painting": (200_000, 9_000_000),
    "paving": (200_000, 9_000_000),
}
# A reserve invoice is weight * (the month's reserve income) // the larger of
# this and the month's total reserve weight. It is the highest reserve
# weight, so one invoice is at most one month of reserve income, and so are
# all of a month's reserve invoices together.
RESERVE_INVOICE_DIVISOR = 9_000_000

# The bank, and the paying of vendor invoices. Every draw here comes from a
# third stream, random.Random(seed + BANK_SEED_OFFSET), so that no draw of
# the first two streams moves.
BANK_SEED_OFFSET = 2_000_003
# Two draws per association, in this order: what the bank charges on the
# operating account each month, in whole dollars, and what it pays on the
# reserve account each year, in basis points (hundredths of a percent).
BANK_FEE_DOLLARS_RANGE = (10, 36)
INTEREST_BPS_RANGE = (50, 451)
# Five draws per invoice, always all five, in this order: the days from the
# invoice date to its approval; the days from the approval to the payment;
# the method, read with randrange(100): ach below ACH_PERCENT, otherwise
# check; the days an ACH payment takes to reach the bank; the days a check
# takes.
APPROVAL_LAG_DAYS_RANGE = (1, 6)
PAYMENT_LAG_DAYS_RANGE = (3, 26)
ACH_PERCENT = 60
ACH_CLEAR_DAYS_RANGE = (1, 3)
CHECK_CLEAR_DAYS_RANGE = (3, 21)
# The owners' payments received on one day by one method are deposited
# together, and reach the bank this many days later. On a day when more than
# one deposit arrives, the bank lists them in the order written here.
DEPOSIT_LAG_DAYS = {"ach": 1, "card": 2, "check": 2}
# The day of each month on which the reserve share billed so far is moved
# from the operating account to the reserve account.
TRANSFER_DAY = 25
# The first check written on each account.
FIRST_CHECK_NUMBER = {"operating": 1001, "reserve": 5001}

# Invoices as emails, and the golden set of the invoice agent (world/mail.py).
# Every draw there comes from a fourth stream,
# random.Random(seed + MAIL_SEED_OFFSET), so that no draw of the first three
# streams moves, and world.json and events.jsonl stay what they were.
MAIL_SEED_OFFSET = 3_000_003
# Six vendors that are not in the world, as (name, address), in the order a
# draw from randrange(6) reads them. An email from one of them is from a
# vendor that is not on file.
UNKNOWN_VENDORS = (
    ("Northgate Services Co.", "northgate-billing@example.com"),
    ("Bluewater Maintenance", "bluewater-accounts@example.com"),
    ("Tri-County Contractors", "tricounty-invoices@example.com"),
    ("Evergreen Property Care", "evergreen-ar@example.com"),
    ("Summit Facility Group", "summit-billing@example.com"),
    ("Harborview Trades", "harborview-office@example.com"),
)

# Service requests.
SERVICE_REQUESTS_PER_MONTH = 6
# One request in this many names no unit.
NO_UNIT_ONE_IN = 5
CHANNELS = ((50, "email"), (80, "portal"), (100, "phone"))
SERVICE_CATEGORIES = (
    (40, "maintenance"),
    (65, "billing"),
    (80, "rules"),
    (90, "amenity"),
    (100, "other"),
)

# Violations and architectural requests, per association over all the months.
VIOLATIONS_PER_ASSOCIATION = 13
VIOLATION_CATEGORIES = (
    "landscaping",
    "trash",
    "parking",
    "exterior",
    "pets",
    "noise",
)
ARC_REQUESTS_PER_ASSOCIATION = 10
ARC_PROJECT_TYPES = ("paint", "fence", "roof", "solar", "landscaping", "addition")

# Template files hold at least this many texts each.
SERVICE_REQUEST_TEMPLATE_MIN = 8
OTHER_TEMPLATE_MIN = 3

# The governing documents of every association and their answer key
# (world/documents.py). Every draw there comes from a fifth stream,
# random.Random(seed + DOCUMENTS_SEED_OFFSET), so that no draw of the first
# four streams moves, and world.json, events.jsonl and the invoice agent's
# golden set stay what they were.
DOCUMENTS_SEED_OFFSET = 4_000_003

# The lender questionnaires and the golden set of the lender questionnaire
# agent (world/questions.py). Every draw there comes from a sixth stream,
# random.Random(seed + QUESTIONS_SEED_OFFSET), so that no draw of the first
# five streams moves, and world.json, events.jsonl, the invoice agent's
# golden set and the governing documents stay what they were.
QUESTIONS_SEED_OFFSET = 5_000_003
# The eight lenders a questionnaire can come from, in the order a draw from
# randrange(8) reads them. All are made up: none is in the world, and none
# is a lender the founder's session could find on 2026-11-26.
LENDERS = (
    "Larkmoor Home Loans",
    "Tessway Mortgage",
    "Quillhaven Lending",
    "Brackenfield Bank",
    "Odell Ridge Mortgage",
    "Pennerly Home Finance",
    "Santry Vale Lending",
    "Wexcombe Mortgage",
)

# The golden set of the board report agent (world/reports.py). Every draw
# there comes from a seventh stream, random.Random(seed +
# REPORTS_SEED_OFFSET), so that no draw of the first six streams moves, and
# world.json, events.jsonl, the two agents' golden sets and the governing
# documents stay what they were.
REPORTS_SEED_OFFSET = 6_000_003

# The inspections of the world: a rule line of each kind for every
# association, and two rounds of photographs of one association with what
# the made-up company found (world/inspections.py). Every draw there comes
# from a ninth stream, random.Random(seed + INSPECTIONS_SEED_OFFSET), so
# that no draw of the first eight streams moves, and world.json,
# events.jsonl, the three agents' golden sets, the governing documents and
# the vendors' records stay what they were. It stands above the eighth
# stream's offset and not under it: a test of the vendors' records holds
# that offset to the last line of this file.
INSPECTIONS_SEED_OFFSET = 8_000_003

# The golden file of the agent that reads the photographs
# (world/inspection_cases.py). Every draw there comes from a tenth stream,
# random.Random(seed + INSPECTION_CASES_SEED_OFFSET), so that no draw of
# the first nine streams moves, and world.json, events.jsonl, the three
# older golden sets, the governing documents, the vendors' records and the
# world's inspections stay what they were. It stands above the eighth
# stream's offset too, as the ninth does: a test of the vendors' records
# holds that offset to the last line of this file.
INSPECTION_CASES_SEED_OFFSET = 9_000_003

# The owners' emails of the world, with the replies of the made-up company
# and the one email it set aside (world/owner_mail.py). Every draw there
# comes from an eleventh stream, random.Random(seed +
# OWNER_MAIL_SEED_OFFSET), so that no draw of the first ten streams moves,
# and world.json, events.jsonl, the four golden sets, the governing
# documents, the vendors' records and the world's inspections stay what
# they were. It stands above the eighth stream's offset too, as the ninth
# and the tenth do: a test of the vendors' records holds that offset to the
# last line of this file.
OWNER_MAIL_SEED_OFFSET = 10_000_003

# The world's second files: the standards of upkeep of every association
# whose owners keep their lots, with a rule line for weeds, mildew and
# mailboxes, and one more round of photographs of one association
# (world/upkeep.py, docs/specs/m4-7-3-three-more-kinds.md). Every draw there
# comes from a twelfth stream, random.Random(seed + UPKEEP_SEED_OFFSET), so
# that no draw of the first eleven streams moves, and world.json,
# events.jsonl, the four golden sets, the governing documents, the vendors'
# records, the world's inspections and the owners' emails stay what they
# were. It stands above the eighth stream's offset too, as the three before
# it do: a test of the vendors' records holds that offset to the last line
# of this file.
UPKEEP_SEED_OFFSET = 11_000_003

# The second golden file of the agent that reads the photographs, of the
# six kinds and the second drawing (world/inspection_cases.py). Every draw
# there comes from a thirteenth stream, random.Random(seed +
# INSPECTION_CASES_2_SEED_OFFSET), so that no draw of the first twelve
# streams moves, and the first golden file of that agent, the world's
# second files and everything before them stay what they were. It stands
# above the eighth stream's offset too.
INSPECTION_CASES_2_SEED_OFFSET = 12_000_003

# The golden file of the agent that drafts replies to owners' emails
# (world/reply_cases.py, docs/specs/m4-2-2-owner-reply-agent.md). Every
# draw there comes from a fourteenth stream, random.Random(seed +
# OWNER_REPLY_CASES_SEED_OFFSET), so that no draw of the first thirteen
# streams moves, and the golden files before it, the world's files and
# everything else stay what they were. It stands above the eighth stream's
# offset too.
OWNER_REPLY_CASES_SEED_OFFSET = 13_000_003

# The tuning sets `tune` and `check` of the agent that reads the
# photographs, of the first golden file's kinds of case and the first
# drawing (world/inspection_tune.py, docs/specs/t2-a-tuning-harness.md).
# Every draw there comes from a stream of its own, random.Random(seed +
# INSPECTION_TUNE_SEED_OFFSET), so that no draw of another stream moves,
# no pinned file gains a line, and the golden files, the world's files and
# everything else stay what they were. It stands above the eighth stream's
# offset too. The three offsets from here on stand in the order of their
# numbers: this one, the repair cases' of the Owner reply agent, and the
# second tuning file's.
INSPECTION_TUNE_SEED_OFFSET = 14_000_003

# The file of made-up first replies of the Owner reply agent's repair loop
# (agents/owner_reply_repair_cases.py,
# docs/specs/m4-2-3-owner-reply-repair.md). Its emails are drawn afresh by
# the golden file's own writer, world/reply_cases.py, from a stream of
# their own, random.Random(seed + OWNER_REPLY_REPAIR_CASES_SEED_OFFSET), so
# that no draw of the streams before it moves, and the golden files, the
# world's files and everything else stay what they were. The number is the
# spec's: the piece built beside this one takes 14_000_003 and 19_000_003,
# the second settled on 2026-12-03. It stands above the eighth stream's
# offset too.
OWNER_REPLY_REPAIR_CASES_SEED_OFFSET = 15_000_003

# The tuning sets `tune-2` and `check-2` of the agent that reads the
# photographs, of the second golden file's kinds of case and the second
# drawing (world/inspection_tune.py). Every draw there comes from a stream
# of its own as well, random.Random(seed + INSPECTION_TUNE_2_SEED_OFFSET),
# so that no draw of another stream moves. The offsets between the first
# tuning file's and this one are not taken here: 15,000,003 is the repair
# cases', above, and 17,000,003 is kept for that piece; and at 16,000,003
# and at 18,000,003 the second file's generator raises for seed 1 at full
# scale, which the founder's session settled on 2026-12-03
# (docs/decision-logs/0081-t2-choices.md). It stands above the eighth
# stream's offset too.
INSPECTION_TUNE_2_SEED_OFFSET = 19_000_003

# The golden file of the homeowner assistant (world/question_cases.py,
# docs/specs/m4-3-homeowner-assistant.md). Every draw there comes from a
# stream of its own, random.Random(seed +
# HOMEOWNER_ASSISTANT_CASES_SEED_OFFSET), so that no draw of another stream
# moves, and every file before it stays what it was. The number is the
# spec's, the first tried: it fills every kind for seed 1 at full scale. It
# stands above the eighth stream's offset too.
HOMEOWNER_ASSISTANT_CASES_SEED_OFFSET = 20_000_003

# The golden file of the architectural request agent
# (world/architectural_cases.py,
# docs/specs/m4-8-architectural-request-agent.md). Every draw there comes
# from a stream of its own, random.Random(seed +
# ARCHITECTURAL_CASES_SEED_OFFSET), so that no draw of another stream moves,
# and every file before it stays what it was. The number stands below the
# homeowner assistant's, which a test of that file holds to be the largest,
# and the line stands above the eighth stream's offset too.
ARCHITECTURAL_CASES_SEED_OFFSET = 18_000_003

# The second golden file of the architectural request agent
# (world/architectural_cases_2.py). Every draw there comes from a stream of
# its own as well, random.Random(seed + ARCHITECTURAL_CASES_2_SEED_OFFSET),
# so that no draw of another stream moves, and the first file stays what it
# was. The number is one that no stream takes: it stands below the homeowner
# assistant's, which a test of that file holds to be the largest, and it is
# not 17,000,003, which is kept for the repair cases' piece.
ARCHITECTURAL_CASES_2_SEED_OFFSET = 16_000_003

# What is on file for every vendor: a tax form, insurance certificates and
# licenses (world/vendor_records.py). Every draw there comes from an eighth
# stream, random.Random(seed + VENDOR_RECORDS_SEED_OFFSET), so that no draw
# of the first seven streams moves, and world.json, events.jsonl, the three
# agents' golden sets and the governing documents stay what they were.
VENDOR_RECORDS_SEED_OFFSET = 7_000_003
