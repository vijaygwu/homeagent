"""Writes the synthetic management company and 24 months of its events.

The output is byte-identical for a given seed, scale, uv.lock and Python
3.13. That rests on rules this file keeps:

- one random.Random and one Faker, both seeded with the seed, a second
  random.Random for money and a third for the bank, each seeded with the
  seed plus a fixed offset of its own;
- integer arithmetic only, and no random call but randrange, choice, shuffle
  and sample, always on lists; the money and bank streams use only randrange;
- no set is ever built, so nothing depends on the hash seed;
- dates are integer day offsets from 2025-01-01, and no clock is read;
- nothing here touches the database or the network.

The order of the draws is part of the output: moving one draw changes every
world. Each function below states the order it draws in.

Money (each association's reserve share, spend percent and opening cash) is
drawn from the second stream so that nothing drawn from the first one moves:
people, units, vendors, dates and payments are what they were before money
was added, and an invoice's old amount is kept as its `weight`.

The bank (each association's monthly fee and interest rate, and when and how
each invoice is approved, paid and cleared) is drawn from the third stream,
for the same reason. Its five event types are made after the six older ones
and from them, so every older event and every older field is what it was
before the bank was added.
"""

import json
import random
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from faker import Faker

from world import params

Json = dict[str, Any]

WORLD_FILE = "world.json"
EVENTS_FILE = "events.jsonl"
# Written by the loader. A new world makes them stale, so they are deleted.
LOADER_FILES = ("id-map.json", "load-report.json")
# Everything written beside a world once it is loaded: the loader's two
# files and the report of the event replay. A new world deletes them all.
SIDE_FILES = (*LOADER_FILES, "replay-report.json")
TEMPLATE_DIR = Path(__file__).parent / "templates"

# The two funds an invoice can be paid from.
OPERATING_FUND = "operating"
RESERVE_FUND = "reserve"
# One bank account stands behind each fund and carries its name. Statements
# are made in this order.
BANK_ACCOUNTS = (OPERATING_FUND, RESERVE_FUND)

# The bank's fee is drawn in whole dollars.
CENTS_PER_DOLLAR = 100
# A month's interest is the balance times the yearly rate in basis points,
# divided by this: 10,000 basis points to the whole, 12 months to the year.
INTEREST_DIVISOR = 120_000

_FIRST_DAY = date(params.FIRST_YEAR, 1, 1)


# Dates


def day_string(offset: int) -> str:
    """The date `offset` days after 2025-01-01, as YYYY-MM-DD."""
    return (_FIRST_DAY + timedelta(days=offset)).isoformat()


def month_start(month: int) -> int:
    """The day offset of the first day of month `month`, counted from 0."""
    first = date(params.FIRST_YEAR + month // 12, month % 12 + 1, 1)
    return (first - _FIRST_DAY).days


def days_in_month(month: int) -> int:
    """How many days month `month`, counted from 0, has."""
    return month_start(month + 1) - month_start(month)


def day_offset(day: str) -> int:
    """How many days after 2025-01-01 the date `day`, written YYYY-MM-DD,
    falls: what day_string was given to write it."""
    return (date.fromisoformat(day) - _FIRST_DAY).days


def month_label(month: int) -> str:
    """Month `month`, counted from 0, as YYYY-MM."""
    return f"{params.FIRST_YEAR + month // 12}-{month % 12 + 1:02d}"


def periods(frequency: str) -> list[tuple[str, int, int]]:
    """Every billing period as (label, month it starts in, months it covers)."""
    step = params.PERIOD_MONTHS[frequency]
    result = []
    for month in range(0, params.MONTHS, step):
        year = params.FIRST_YEAR + month // 12
        if frequency == "monthly":
            label = f"{year}-{month % 12 + 1:02d}"
        elif frequency == "quarterly":
            label = f"{year}-Q{month % 12 // 3 + 1}"
        else:
            label = f"{year}"
        result.append((label, month, step))
    return result


# Keys and other formats


def association_key(number: int) -> str:
    return f"assoc-{number:03d}"


def unit_label(number: int) -> str:
    return f"{number:04d}"


def unit_key(association_number: int, number: int) -> str:
    return f"unit-{association_number:03d}-{unit_label(number)}"


def person_key(number: int) -> str:
    return f"person-{number:06d}"


def vendor_key(number: int) -> str:
    return f"vendor-{number:03d}"


def invoice_number(vendor: str, count: int) -> str:
    return f"INV-{vendor}-{count:05d}"


def email_for(key: str) -> str:
    return f"{key}@{params.EMAIL_DOMAIN}"


def numbered(name: str, seen: dict[str, int]) -> str:
    """`name` on its first use, then `name 2`, `name 3` and so on."""
    count = seen.get(name, 0) + 1
    seen[name] = count
    return name if count == 1 else f"{name} {count}"


def dump_line(value: Any) -> str:
    """One JSON value as one line: sorted keys, no spaces, ASCII only."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text + "\n"


def event_sort_key(event: Json) -> tuple[str, str, str, int]:
    """Date, type and association as plain strings, then seq as a number."""
    return (event["date"], event["type"], event["association"], event["seq"])


# Sampling: pure functions of a draw


def unit_size_full(r: int) -> int:
    """An association's unit count at full scale, from r = randrange(10**6)."""
    spread = params.UNIT_SIZE_SPREAD_FULL * r**4
    return params.UNIT_SIZE_BASE_FULL + spread // params.UNIT_SIZE_DRAW_FULL**4


def pick(draw: int, table: tuple[tuple[int, str], ...]) -> str:
    """The value of the first row of `table` whose bound is above `draw`."""
    for below, value in table:
        if draw < below:
            return value
    raise ValueError(f"draw {draw} is past the last bound of the table")


def board_title(position: int) -> str:
    """The title of the board member sampled at `position`, counted from 0."""
    if position < len(params.BOARD_TITLES):
        return params.BOARD_TITLES[position]
    return params.BOARD_TITLE_AFTER


def invoice_count(units: int) -> int:
    """How many vendor invoices an association of `units` units gets a month."""
    by_size = params.INVOICE_COUNT_BASE + (
        (units + params.INVOICE_COUNT_UNITS_ADDED) // params.INVOICE_COUNT_UNITS_PER
    )
    return min(params.INVOICE_COUNT_MAX, max(params.INVOICE_COUNT_MIN, by_size))


def assessment_2026(cents_2025: int, raise_percent: int) -> int:
    """The 2025 monthly amount raised by `raise_percent`, rounded half up."""
    return (cents_2025 * (100 + raise_percent) + 50) // 100


def reserve_share(assessment_cents: int, reserve_percent: int) -> int:
    """The part of a monthly assessment that goes to the reserve fund:
    `reserve_percent` of it, rounded half up to a cent."""
    return (assessment_cents * reserve_percent + 50) // 100


def opening_operating_cash(
    units: int, cents_2025: int, reserve_2025: int, months: int
) -> int:
    """Operating cash on 2025-01-01: `months` months of the operating share
    of every unit's 2025 assessment."""
    return units * (cents_2025 - reserve_2025) * months


def opening_reserve_cash(units: int, reserve_2025: int, months: int) -> int:
    """Reserve cash on 2025-01-01: `months` months of every unit's 2025
    reserve share."""
    return units * reserve_2025 * months


def invoice_fund(trade: str) -> str:
    """The fund that pays an invoice of `trade`: the reserve fund for the
    major trades, the operating fund for the rest."""
    return RESERVE_FUND if trade in params.MAJOR_TRADES else OPERATING_FUND


def month_budget(association: Json, units: int, year: int) -> tuple[int, int]:
    """What an association of `units` units may be invoiced in one month of
    `year`, as (operating target, reserve income).

    The operating target is its spend percent of the month's operating
    income, rounded down. The reserve income is every unit's reserve share.
    """
    reserve = association[f"reserve_cents_{year}"]
    operating_income = units * (association[f"assessment_cents_{year}"] - reserve)
    target = operating_income * association["operating_spend_percent"] // 100
    return target, units * reserve


def invoice_amounts(
    invoices: list[tuple[str, int]], target: int, reserve_income: int
) -> list[int]:
    """The cents of one association's invoices for one month, each given as
    (fund, weight), in the order given.

    An operating invoice is its weight's share of `target`. A reserve
    invoice is its weight's share of `reserve_income`, where the whole is
    the month's reserve weight or RESERVE_INVOICE_DIVISOR, whichever is
    larger. Both round down, so neither fund is invoiced more than its
    figure. A month with no invoice of a fund divides nothing for it.
    """
    operating_weight = sum(w for fund, w in invoices if fund == OPERATING_FUND)
    reserve_weight = sum(w for fund, w in invoices if fund == RESERVE_FUND)
    reserve_divisor = max(reserve_weight, params.RESERVE_INVOICE_DIVISOR)
    amounts = []
    for fund, weight in invoices:
        if fund == RESERVE_FUND:
            amounts.append(weight * reserve_income // reserve_divisor)
        else:
            amounts.append(weight * target // operating_weight)
    return amounts


def bill_payers(staff: list[Json]) -> list[str]:
    """The keys of the staff who pay vendors, sorted: the accountants, or,
    in a world with no accountant, the admins. Association i, counted from
    0, is paid for by the one at i modulo their number."""
    for role in ("accountant", "admin"):
        keys = sorted(member["key"] for member in staff if member["role"] == role)
        if keys:
            return keys
    raise ValueError("the world has neither an accountant nor an admin")


def monthly_interest(balance_cents: int, yearly_bps: int) -> int:
    """One month of interest on a balance at a yearly rate in basis points,
    rounded down to a cent."""
    return balance_cents * yearly_bps // INTEREST_DIVISOR


# Draws: each takes the stream it draws from, which is the one rng for all
# but the money plan, the bank's terms and the bill plan, and states the
# order it draws in


def draw_sizes(rng: random.Random, scale: str, count: int) -> list[int]:
    """Unit counts for `count` associations, one draw each, in key order."""
    if scale == "small":
        return [
            params.UNIT_SIZE_BASE_SMALL + rng.randrange(params.UNIT_SIZE_DRAW_SMALL)
            for _ in range(count)
        ]
    low, high = params.UNITS_TOTAL_FULL
    while True:
        sizes = [
            unit_size_full(rng.randrange(params.UNIT_SIZE_DRAW_FULL))
            for _ in range(count)
        ]
        if low <= sum(sizes) <= high:
            return sizes


def draw_phone(rng: random.Random) -> str:
    return f"{params.PHONE_PREFIX}{rng.randrange(*params.PHONE_SUFFIX_RANGE):02d}"


@dataclass(frozen=True)
class UnitPlan:
    """Who owns and lives in one unit, before any new person exists."""

    owners: int
    # An earlier owner in the same association who is this unit's first owner.
    reused_owner: str | None
    # 0 means the owners live in the unit.
    tenants: int


def draw_unit_plan(rng: random.Random, association_owners: list[str]) -> UnitPlan:
    """Draws, in order: one or two owners; reuse; the reused owner if reuse
    applies; owner-occupied; the tenant count if rented.

    The reuse draw is made even when the association has no owner yet.
    """
    owners = 1 if rng.randrange(100) < params.ONE_OWNER_BELOW else 2
    reuse_draw = rng.randrange(100)
    reused_owner = None
    if reuse_draw < params.REUSE_OWNER_BELOW and association_owners:
        reused_owner = rng.choice(association_owners)
    tenants = 0
    if rng.randrange(100) >= params.OWNER_OCCUPIED_BELOW:
        tenants = rng.randrange(*params.TENANTS_RANGE)
    return UnitPlan(owners=owners, reused_owner=reused_owner, tenants=tenants)


@dataclass(frozen=True)
class MoneyPlan:
    """The four numbers drawn for one association's money."""

    reserve_percent: int
    operating_spend_percent: int
    opening_operating_months: int
    opening_reserve_months: int


def draw_money_plan(money: random.Random) -> MoneyPlan:
    """Draws from the money stream, in order: reserve percent; operating
    spend percent; opening operating months; opening reserve months."""
    reserve_percent = money.randrange(*params.RESERVE_PERCENT_RANGE)
    operating_spend_percent = money.randrange(*params.OPERATING_SPEND_PERCENT_RANGE)
    opening_operating_months = money.randrange(*params.OPENING_OPERATING_MONTHS_RANGE)
    opening_reserve_months = money.randrange(*params.OPENING_RESERVE_MONTHS_RANGE)
    return MoneyPlan(
        reserve_percent=reserve_percent,
        operating_spend_percent=operating_spend_percent,
        opening_operating_months=opening_operating_months,
        opening_reserve_months=opening_reserve_months,
    )


def draw_bank_terms(bank: random.Random) -> tuple[int, int]:
    """One association's (monthly fee on the operating account in cents,
    yearly interest on the reserve account in basis points).

    Draws from the bank stream, in order: the fee in whole dollars; the
    interest rate.
    """
    fee_cents = CENTS_PER_DOLLAR * bank.randrange(*params.BANK_FEE_DOLLARS_RANGE)
    interest_bps = bank.randrange(*params.INTEREST_BPS_RANGE)
    return fee_cents, interest_bps


@dataclass(frozen=True)
class BillPlan:
    """The five numbers drawn for one invoice. Only one of the two clearing
    counts is used, the one of the method drawn."""

    # Approved this many days after the invoice date.
    approval_lag: int
    # Payment issued this many days after the approval.
    payment_lag: int
    # "ach" or "check".
    method: str
    # An ACH payment, or a check, reaches the bank this many days after it
    # is issued.
    ach_clear_days: int
    check_clear_days: int


def draw_bill_plan(bank: random.Random) -> BillPlan:
    """Draws from the bank stream, in order: approval lag; payment lag;
    method; ACH clearing days; check clearing days. All five are drawn for
    every invoice, whatever the method and whether or not it is ever paid."""
    approval_lag = bank.randrange(*params.APPROVAL_LAG_DAYS_RANGE)
    payment_lag = bank.randrange(*params.PAYMENT_LAG_DAYS_RANGE)
    method = "ach" if bank.randrange(100) < params.ACH_PERCENT else "check"
    ach_clear_days = bank.randrange(*params.ACH_CLEAR_DAYS_RANGE)
    check_clear_days = bank.randrange(*params.CHECK_CLEAR_DAYS_RANGE)
    return BillPlan(
        approval_lag=approval_lag,
        payment_lag=payment_lag,
        method=method,
        ach_clear_days=ach_clear_days,
        check_clear_days=check_clear_days,
    )


def draw_payment(rng: random.Random, due: int) -> tuple[int, str] | None:
    """The (day offset, method) of the payment for an assessment due on day
    `due`, or None when there is none.

    Draws, in order: p; the day count of p's branch; the method. A "no
    payment" p draws nothing more. A payment that would fall after the last
    day still draws its method and is then dropped.
    """
    p = rng.randrange(100)
    if p < params.PAID_EARLY_BELOW:
        day = max(0, due - rng.randrange(*params.EARLY_DAYS_RANGE))
    elif p < params.PAID_LATE_BELOW:
        day = due + rng.randrange(*params.LATE_DAYS_RANGE)
    elif p < params.PAID_VERY_LATE_BELOW:
        day = due + rng.randrange(*params.VERY_LATE_DAYS_RANGE)
    else:
        return None
    method = pick(rng.randrange(100), params.PAYMENT_METHODS)
    if day >= params.DAYS:
        return None
    return day, method


def draw_invoice(
    rng: random.Random,
    month: int,
    major_trades: list[str],
    routine_trades: list[str],
    vendors_by_trade: dict[str, list[str]],
    texts: dict[str, list[str]],
) -> tuple[int, str, int, str, str]:
    """One invoice as (day offset, trade, weight, vendor key, description).

    Draws, in order: day; the major-trade draw; trade; weight; vendor;
    description. The weight is drawn from the trade's range in
    INVOICE_CENTS; the invoice's amount is worked out from it once the
    month's other invoices are known.
    """
    day = month_start(month) + rng.randrange(days_in_month(month))
    if rng.randrange(params.MAJOR_TRADE_ONE_IN) == 0:
        trade = rng.choice(major_trades)
    else:
        trade = rng.choice(routine_trades)
    lowest, highest = params.INVOICE_CENTS[trade]
    weight = rng.randrange(lowest, highest + 1)
    vendor = rng.choice(vendors_by_trade[trade])
    description = rng.choice(texts[f"invoice_{trade}"])
    return day, trade, weight, vendor, description


def draw_service_request(
    rng: random.Random, month: int, units: list[str], texts: dict[str, list[str]]
) -> tuple[int, str | None, str, str, str]:
    """One request as (day offset, unit key or None, channel, category, text).

    Draws, in order: day; the no-unit draw; the unit unless there is none;
    channel; category; text.
    """
    day = month_start(month) + rng.randrange(days_in_month(month))
    unit = None
    if rng.randrange(params.NO_UNIT_ONE_IN) != 0:
        unit = rng.choice(units)
    channel = pick(rng.randrange(100), params.CHANNELS)
    category = pick(rng.randrange(100), params.SERVICE_CATEGORIES)
    text = rng.choice(texts[f"service_request_{category}"])
    return day, unit, channel, category, text


def draw_dated_pick(
    rng: random.Random,
    units: list[str],
    values: list[str],
    template: str,
    texts: dict[str, list[str]],
) -> tuple[int, str, str, str]:
    """A violation or an architectural request as (day offset, unit key,
    category or project type, text).

    Draws, in order: day offset over the whole calendar; unit; value; text.
    """
    day = rng.randrange(params.DAYS)
    unit = rng.choice(units)
    value = rng.choice(values)
    text = rng.choice(texts[f"{template}_{value}"])
    return day, unit, value, text


# The world


def _spread(counts: tuple[tuple[str, int], ...]) -> list[str]:
    """Each value repeated its count of times, in the order given."""
    return [value for value, count in counts for _ in range(count)]


def _associations(
    rng: random.Random,
    money: random.Random,
    bank: random.Random,
    fake: Faker,
    scale: str,
) -> tuple[list[Json], list[int]]:
    """The associations and their unit counts, both in key order.

    One column at a time: states, kinds, frequencies, sizes, names, city and
    postal code, amounts. Then, from the money stream, each association's
    money plan in key order. Then, from the bank stream, each association's
    bank terms in key order.
    """
    rules = params.SCALES[scale]
    states = _spread(rules.states)
    rng.shuffle(states)
    kinds = _spread(rules.kinds)
    rng.shuffle(kinds)
    frequencies = _spread(rules.frequencies)
    rng.shuffle(frequencies)
    count = len(states)
    sizes = draw_sizes(rng, scale, count)

    seen: dict[str, int] = {}
    names = []
    for kind in kinds:
        names.append(numbered(f"{fake.last_name()} {params.KIND_SUFFIX[kind]}", seen))
    places = []
    for state in states:
        city = fake.city()
        places.append((city, fake.postcode_in_state(state)))

    associations: list[Json] = []
    for index in range(count):
        cents_2025 = params.ASSESSMENT_2025_UNIT_CENTS * rng.randrange(
            *params.ASSESSMENT_2025_RANGE
        )
        cents_2026 = assessment_2026(
            cents_2025, rng.randrange(*params.ASSESSMENT_RAISE_PERCENT_RANGE)
        )
        city, postal_code = places[index]
        associations.append(
            {
                "key": association_key(index + 1),
                "name": names[index],
                "kind": kinds[index],
                "state": states[index],
                "city": city,
                "postal_code": postal_code,
                "fiscal_year_start_month": params.FISCAL_YEAR_START_MONTH,
                "assessment_frequency": frequencies[index],
                "assessment_cents_2025": cents_2025,
                "assessment_cents_2026": cents_2026,
            }
        )

    # Money comes last and from its own stream, so no draw above moves. The
    # reserve share is part of the assessment, not added to it.
    for association, units in zip(associations, sizes, strict=True):
        plan = draw_money_plan(money)
        cents_2025 = association["assessment_cents_2025"]
        reserve_2025 = reserve_share(cents_2025, plan.reserve_percent)
        association["reserve_cents_2025"] = reserve_2025
        association["reserve_cents_2026"] = reserve_share(
            association["assessment_cents_2026"], plan.reserve_percent
        )
        association["operating_spend_percent"] = plan.operating_spend_percent
        association["opening_operating_cash_cents"] = opening_operating_cash(
            units, cents_2025, reserve_2025, plan.opening_operating_months
        )
        association["opening_reserve_cash_cents"] = opening_reserve_cash(
            units, reserve_2025, plan.opening_reserve_months
        )

    # The bank's terms come after the money and from the third stream, so no
    # draw of the first two moves.
    for association in associations:
        fee_cents, interest_bps = draw_bank_terms(bank)
        association["operating_bank_fee_cents"] = fee_cents
        association["reserve_interest_bps"] = interest_bps
    return associations, sizes


def _vendors(rng: random.Random, fake: Faker, scale: str) -> list[Json]:
    """The vendors in key order.

    Draws: the total, at full scale; then per vendor its trade if it is past
    the per-trade block, its name, and its phone.
    """
    rules = params.SCALES[scale]
    trades = list(params.TRADES)
    in_block = rules.vendors_per_trade * len(trades)
    total = in_block
    if rules.vendor_total_range is not None:
        total = rng.randrange(*rules.vendor_total_range)
    seen: dict[str, int] = {}
    vendors: list[Json] = []
    for index in range(total):
        if index < in_block:
            trade = trades[index // rules.vendors_per_trade]
        else:
            trade = rng.choice(trades)
        key = vendor_key(index + 1)
        vendors.append(
            {
                "key": key,
                "name": numbered(fake.company(), seen),
                "trade": trade,
                "email": email_for(key),
                "phone": draw_phone(rng),
            }
        )
    return vendors


def build_world(
    rng: random.Random,
    money: random.Random,
    bank: random.Random,
    fake: Faker,
    seed: int,
    scale: str,
) -> Json:
    """The company as the object written to world.json.

    Order: staff; associations; then per association its units, per unit its
    owners and residents, and its board; then vendors; then staff assignments.
    `money` is the second stream, and only the associations' money draws
    from it. `bank` is the third, and here only the associations' bank terms
    draw from it.
    """
    rules = params.SCALES[scale]
    start_date = day_string(0)
    staff = [
        {"key": key, "email": email, "role": role} for key, email, role in rules.staff
    ]
    associations, sizes = _associations(rng, money, bank, fake, scale)

    units: list[Json] = []
    persons: list[Json] = []
    ownerships: list[Json] = []
    residencies: list[Json] = []
    board_seats: list[Json] = []

    def new_person() -> str:
        key = person_key(len(persons) + 1)
        persons.append(
            {
                "key": key,
                "full_name": fake.name(),
                "email": email_for(key),
                "phone": draw_phone(rng),
            }
        )
        return key

    for index, association in enumerate(associations):
        unit_keys = []
        for number in range(1, sizes[index] + 1):
            key = unit_key(index + 1, number)
            unit_keys.append(key)
            units.append(
                {
                    "key": key,
                    "association": association["key"],
                    "label": unit_label(number),
                    "street": fake.street_address(),
                }
            )

        # The association's owners, each once, in the order first seen.
        owners: list[str] = []
        for key in unit_keys:
            plan = draw_unit_plan(rng, owners)
            # New persons are made only after the unit's draws, owners first.
            unit_owners = []
            if plan.reused_owner is not None:
                unit_owners.append(plan.reused_owner)
            while len(unit_owners) < plan.owners:
                unit_owners.append(new_person())
            if plan.tenants == 0:
                residents = list(unit_owners)
            else:
                residents = [new_person() for _ in range(plan.tenants)]
            for owner in unit_owners:
                if owner not in owners:
                    owners.append(owner)
            ownerships.append(
                {"unit": key, "persons": unit_owners, "start_date": start_date}
            )
            residencies.append(
                {"unit": key, "persons": residents, "start_date": start_date}
            )

        members = rng.sample(owners, rng.randrange(*params.BOARD_SIZE_RANGE))
        for position, person in enumerate(members):
            board_seats.append(
                {
                    "association": association["key"],
                    "person": person,
                    "title": board_title(position),
                    "start_date": start_date,
                }
            )

    vendors = _vendors(rng, fake, scale)
    staff_assignments = [
        {
            "association": association["key"],
            "staff": f"staff-manager-{index % rules.managers + 1}",
        }
        for index, association in enumerate(associations)
    ]
    return {
        "seed": seed,
        "scale": scale,
        "company": {
            "key": params.COMPANY_KEY,
            "name": params.COMPANY_NAME.format(seed=seed, scale=scale),
        },
        "staff": staff,
        "associations": associations,
        "units": units,
        "persons": persons,
        "ownerships": ownerships,
        "residencies": residencies,
        "board_seats": board_seats,
        "vendors": vendors,
        "staff_assignments": staff_assignments,
    }


# Events


def load_templates() -> dict[str, list[str]]:
    """The texts of every template file, keyed by file name without ".txt".

    Files are named from the parameter lists, never listed from the folder,
    so the order the file system returns them in cannot matter.
    """
    names = [f"service_request_{value}" for _, value in params.SERVICE_CATEGORIES]
    names += [f"invoice_{trade}" for trade in params.TRADES]
    names += [f"violation_{value}" for value in params.VIOLATION_CATEGORIES]
    names += [f"arc_{value}" for value in params.ARC_PROJECT_TYPES]
    texts: dict[str, list[str]] = {}
    for name in names:
        path = TEMPLATE_DIR / f"{name}.txt"
        texts[name] = path.read_text(encoding="ascii").splitlines()
    return texts


def _assessments(
    world: Json, units: dict[str, list[str]]
) -> tuple[list[Json], list[int]]:
    """One assessment per unit per period, and the day offset each is due on.

    Associations in key order, then periods ascending, then units in key
    order. Nothing is drawn. `reserve_cents` is the part of `amount_cents`
    billed for the reserve fund: the monthly reserve share times the months
    in the period.
    """
    events: list[Json] = []
    due_days: list[int] = []
    for association in world["associations"]:
        for label, month, months in periods(association["assessment_frequency"]):
            year = params.FIRST_YEAR + month // 12
            due_day = month_start(month)
            due_date = day_string(due_day)
            cents = association[f"assessment_cents_{year}"] * months
            reserve_cents = association[f"reserve_cents_{year}"] * months
            for unit in units[association["key"]]:
                due_days.append(due_day)
                events.append(
                    {
                        "type": "assessment_due",
                        "seq": len(events) + 1,
                        "date": due_date,
                        "association": association["key"],
                        "unit": unit,
                        "due_date": due_date,
                        "period": label,
                        "amount_cents": cents,
                        "reserve_cents": reserve_cents,
                    }
                )
    return events, due_days


def _payments(
    rng: random.Random, assessments: list[Json], due_days: list[int]
) -> list[Json]:
    """At most one payment per assessment, walked in assessment order."""
    events: list[Json] = []
    for assessment, due_day in zip(assessments, due_days, strict=True):
        payment = draw_payment(rng, due_day)
        if payment is None:
            continue
        day, method = payment
        events.append(
            {
                "type": "payment_received",
                "seq": len(events) + 1,
                "date": day_string(day),
                "association": assessment["association"],
                "unit": assessment["unit"],
                "amount_cents": assessment["amount_cents"],
                "method": method,
                "applies_to_period": assessment["period"],
            }
        )
    return events


def _invoices(
    rng: random.Random,
    world: Json,
    units: dict[str, list[str]],
    texts: dict[str, list[str]],
) -> list[Json]:
    """Vendor invoices: associations in key order, then months ascending.

    Only the first stream draws here, exactly as before money was added.
    Once all of an association's invoices for a month are drawn, their
    weights are turned into amounts that fit the month's budget.
    """
    major_trades = list(params.MAJOR_TRADES)
    routine_trades = [t for t in params.TRADES if t not in params.MAJOR_TRADES]
    vendors_by_trade: dict[str, list[str]] = {trade: [] for trade in params.TRADES}
    for vendor in world["vendors"]:
        vendors_by_trade[vendor["trade"]].append(vendor["key"])
    invoices_of: dict[str, int] = {}
    events: list[Json] = []
    for association in world["associations"]:
        unit_count = len(units[association["key"]])
        count = invoice_count(unit_count)
        for month in range(params.MONTHS):
            in_month: list[Json] = []
            for _ in range(count):
                day, trade, weight, vendor, description = draw_invoice(
                    rng, month, major_trades, routine_trades, vendors_by_trade, texts
                )
                invoices_of[vendor] = invoices_of.get(vendor, 0) + 1
                in_month.append(
                    {
                        "type": "vendor_invoice_received",
                        "seq": len(events) + len(in_month) + 1,
                        "date": day_string(day),
                        "association": association["key"],
                        "vendor": vendor,
                        "invoice_number": invoice_number(vendor, invoices_of[vendor]),
                        "trade": trade,
                        "fund": invoice_fund(trade),
                        "weight": weight,
                        "description": description,
                    }
                )
            target, reserve_income = month_budget(
                association, unit_count, params.FIRST_YEAR + month // 12
            )
            amounts = invoice_amounts(
                [(event["fund"], event["weight"]) for event in in_month],
                target,
                reserve_income,
            )
            for event, cents in zip(in_month, amounts, strict=True):
                event["amount_cents"] = cents
            events += in_month
    return events


def _service_requests(
    rng: random.Random,
    world: Json,
    units: dict[str, list[str]],
    texts: dict[str, list[str]],
) -> list[Json]:
    """Service requests: associations in key order, then months ascending."""
    events: list[Json] = []
    for association in world["associations"]:
        for month in range(params.MONTHS):
            for _ in range(params.SERVICE_REQUESTS_PER_MONTH):
                day, unit, channel, category, text = draw_service_request(
                    rng, month, units[association["key"]], texts
                )
                events.append(
                    {
                        "type": "service_request",
                        "seq": len(events) + 1,
                        "date": day_string(day),
                        "association": association["key"],
                        "unit": unit,
                        "channel": channel,
                        "category": category,
                        "text": text,
                    }
                )
    return events


def _dated_picks(
    rng: random.Random,
    world: Json,
    units: dict[str, list[str]],
    texts: dict[str, list[str]],
    event_type: str,
    per_association: int,
    values: list[str],
    template: str,
    value_field: str,
    text_field: str,
) -> list[Json]:
    """Violations or architectural requests: associations in key order."""
    events: list[Json] = []
    for association in world["associations"]:
        for _ in range(per_association):
            day, unit, value, text = draw_dated_pick(
                rng, units[association["key"]], values, template, texts
            )
            events.append(
                {
                    "type": event_type,
                    "seq": len(events) + 1,
                    "date": day_string(day),
                    "association": association["key"],
                    "unit": unit,
                    value_field: value,
                    text_field: text,
                }
            )
    return events


def _bank_walk(
    association: Json,
    approver: str,
    payer: str,
    assessments: list[Json],
    receipts: list[Json],
    bills: list[tuple[Json, BillPlan]],
    months: int,
) -> list[Json]:
    """One association's approvals, vendor payments, reserve transfers, bank
    lines and bank statements over its first `months` months, in the order
    they are made and without `seq`. Nothing is drawn.

    `assessments` and `receipts` are the association's assessments and its
    owners' payments, and `bills` its invoices in ascending `seq`, each with
    its plan. `approver` approves its bills; `payer` pays them and makes its
    transfers.

    Two balances are kept for each account. `at_bank` is what the bank
    shows. `available` is what may still be spent: what the bank holds, less
    the payments issued that have not reached it, and never counting
    interest. Every step that lowers `available` checks it first, so neither
    balance can go below zero. `owed` is the reserve share billed and not
    yet moved to the reserve account.

    Each day, in this order:

    1. Receipts. `owed` rises by the reserve share of the day's assessments.
       The day's payments from owners wait in one deposit per method.
    2. Transfer, on TRANSFER_DAY: what is owed, or what the operating
       account can spare if that is less.
    3. Approvals, in ascending invoice `seq`.
    4. Payments, in ascending invoice `seq`. An invoice the account cannot
       cover in full on its day is never paid.
    5. The bank's lines: the deposits that arrive, by method; the payments
       that arrive, in the order they were issued; the two sides of the
       day's transfer.
    6. On a month's last day: the fee, if the operating account can spare
       it; the interest on the reserve account, if it comes to a cent; and
       the two statements.

    Whatever would fall after the last day does not exist.
    """
    key = association["key"]
    fee = association["operating_bank_fee_cents"]
    interest_bps = association["reserve_interest_bps"]
    days = month_start(months)

    # What the older events put on each day: the reserve share billed, what
    # was received by each method, and the bills to approve and to pay.
    reserve_billed = [0] * days
    for assessment in assessments:
        reserve_billed[day_offset(assessment["date"])] += assessment["reserve_cents"]
    received: list[dict[str, int]] = [{} for _ in range(days)]
    for receipt in receipts:
        batch = received[day_offset(receipt["date"])]
        method = receipt["method"]
        batch[method] = batch.get(method, 0) + receipt["amount_cents"]
    to_approve: list[list[Json]] = [[] for _ in range(days)]
    to_pay: list[list[tuple[Json, BillPlan]]] = [[] for _ in range(days)]
    for invoice, plan in bills:
        approval_day = day_offset(invoice["date"]) + plan.approval_lag
        payment_day = approval_day + plan.payment_lag
        if approval_day < days:
            to_approve[approval_day].append(invoice)
        if payment_day < days:
            to_pay[payment_day].append((invoice, plan))

    opening = {
        OPERATING_FUND: association["opening_operating_cash_cents"],
        RESERVE_FUND: association["opening_reserve_cash_cents"],
    }
    available = dict(opening)
    at_bank = dict(opening)
    owed = 0
    next_check = dict(params.FIRST_CHECK_NUMBER)
    next_ach = 1
    # The payments on their way to the bank, by the day they reach it. Each
    # day's list is in the order the payments were issued.
    to_clear: list[list[Json]] = [[] for _ in range(days)]
    # How many lines the bank has made on each account this month.
    lines = dict.fromkeys(BANK_ACCOUNTS, 0)
    made: list[Json] = []

    def bank_line(
        today: str,
        account: str,
        kind: str,
        direction: str,
        cents: int,
        reference: str,
        description: str,
    ) -> None:
        """One line on the bank's side, which moves the bank's balance."""
        made.append(
            {
                "type": "bank_transaction",
                "date": today,
                "association": key,
                "account": account,
                "kind": kind,
                "direction": direction,
                "amount_cents": cents,
                "reference": reference,
                "description": description,
            }
        )
        at_bank[account] += cents if direction == "in" else -cents
        lines[account] += 1

    for month in range(months):
        label = month_label(month)
        first_day = month_start(month)
        last_day = month_start(month + 1) - 1
        month_opening = dict(at_bank)
        for account in BANK_ACCOUNTS:
            lines[account] = 0
        for day in range(first_day, last_day + 1):
            today = day_string(day)

            # 1. Receipts. The deposits themselves are made when they arrive.
            owed += reserve_billed[day]

            # 2. Transfer.
            transfer = 0
            if day - first_day + 1 == params.TRANSFER_DAY:
                transfer = min(owed, available[OPERATING_FUND])
            if transfer > 0:
                made.append(
                    {
                        "type": "reserve_transfer",
                        "date": today,
                        "association": key,
                        "amount_cents": transfer,
                        "made_by": payer,
                    }
                )
                available[OPERATING_FUND] -= transfer
                available[RESERVE_FUND] += transfer
                owed -= transfer

            # 3. Approvals.
            for invoice in to_approve[day]:
                made.append(
                    {
                        "type": "vendor_bill_approved",
                        "date": today,
                        "association": key,
                        "vendor": invoice["vendor"],
                        "invoice_number": invoice["invoice_number"],
                        "approved_by": approver,
                    }
                )

            # 4. Payments.
            for invoice, plan in to_pay[day]:
                account = invoice["fund"]
                cents = invoice["amount_cents"]
                if available[account] < cents:
                    continue
                available[account] -= cents
                check_number = None
                reference = None
                if plan.method == "check":
                    check_number = next_check[account]
                    next_check[account] += 1
                    clear_day = day + plan.check_clear_days
                else:
                    reference = f"ACH-{next_ach:06d}"
                    next_ach += 1
                    clear_day = day + plan.ach_clear_days
                payment = {
                    "type": "vendor_payment_issued",
                    "date": today,
                    "association": key,
                    "vendor": invoice["vendor"],
                    "invoice_number": invoice["invoice_number"],
                    "account": account,
                    "amount_cents": cents,
                    "method": plan.method,
                    "check_number": check_number,
                    "reference": reference,
                    "paid_by": payer,
                }
                made.append(payment)
                if clear_day < days:
                    to_clear[clear_day].append(payment)

            # 5. The bank's lines of the day. Each method has one lag, so at
            # most one deposit of each method arrives on a day.
            for method, lag in params.DEPOSIT_LAG_DAYS.items():
                received_day = day - lag
                if received_day < 0 or method not in received[received_day]:
                    continue
                cents = received[received_day][method]
                received_date = day_string(received_day)
                bank_line(
                    today,
                    OPERATING_FUND,
                    "deposit",
                    "in",
                    cents,
                    f"DEP-{method}-{received_date}",
                    f"Deposit of {method} payments received {received_date}",
                )
                available[OPERATING_FUND] += cents
            for payment in to_clear[day]:
                if payment["method"] == "check":
                    reference = f"{payment['check_number']}"
                    description = f"Check {reference}"
                else:
                    reference = payment["reference"]
                    description = f"ACH payment {reference}"
                bank_line(
                    today,
                    payment["account"],
                    payment["method"],
                    "out",
                    payment["amount_cents"],
                    reference,
                    description,
                )
            if transfer > 0:
                bank_line(
                    today,
                    OPERATING_FUND,
                    "transfer",
                    "out",
                    transfer,
                    f"TRF-{label}",
                    "Transfer to reserve account",
                )
                bank_line(
                    today,
                    RESERVE_FUND,
                    "transfer",
                    "in",
                    transfer,
                    f"TRF-{label}",
                    "Transfer from operating account",
                )

            # 6. Month end.
            if day < last_day:
                continue
            if available[OPERATING_FUND] >= fee:
                bank_line(
                    today,
                    OPERATING_FUND,
                    "fee",
                    "out",
                    fee,
                    f"FEE-{label}",
                    "Monthly service fee",
                )
                available[OPERATING_FUND] -= fee
            interest = monthly_interest(at_bank[RESERVE_FUND], interest_bps)
            if interest > 0:
                bank_line(
                    today,
                    RESERVE_FUND,
                    "interest",
                    "in",
                    interest,
                    f"INT-{label}",
                    "Interest",
                )
            for account in BANK_ACCOUNTS:
                made.append(
                    {
                        "type": "bank_statement",
                        "date": today,
                        "association": key,
                        "account": account,
                        "period": label,
                        "opening_balance_cents": month_opening[account],
                        "closing_balance_cents": at_bank[account],
                        "line_count": lines[account],
                    }
                )
    return made


def build_bank_events(
    bank: random.Random,
    world: Json,
    events: list[Json],
    months: int = params.MONTHS,
) -> list[Json]:
    """The events of the five bank types, in the order they are made:
    vendor_bill_approved, vendor_payment_issued, reserve_transfer,
    bank_transaction and bank_statement.

    `events` holds the six older types, of which the assessments, the
    owners' payments and the invoices are read and none is changed.

    Draws from the bank stream one plan for each invoice, in ascending
    `seq`, and nothing after that. Then each association is walked in key
    order, day by day, over the first `months` months. `seq` counts each new
    type from 1 in the order the walk makes its events.

    A bill is approved by the staff member assigned to its association, and
    paid by one of the bill payers, who also makes the association's
    transfers. The two are never the same person.
    """
    invoices = sorted(
        [event for event in events if event["type"] == "vendor_invoice_received"],
        key=lambda event: event["seq"],
    )
    plans = [draw_bill_plan(bank) for _ in invoices]

    keys = [association["key"] for association in world["associations"]]
    assessments: dict[str, list[Json]] = {key: [] for key in keys}
    receipts: dict[str, list[Json]] = {key: [] for key in keys}
    bills: dict[str, list[tuple[Json, BillPlan]]] = {key: [] for key in keys}
    for event in events:
        if event["type"] == "assessment_due":
            assessments[event["association"]].append(event)
        elif event["type"] == "payment_received":
            receipts[event["association"]].append(event)
    for invoice, plan in zip(invoices, plans, strict=True):
        bills[invoice["association"]].append((invoice, plan))

    approver_of = {
        row["association"]: row["staff"] for row in world["staff_assignments"]
    }
    payers = bill_payers(world["staff"])
    made: list[Json] = []
    last_seq: dict[str, int] = {}
    for index, association in enumerate(world["associations"]):
        key = association["key"]
        for event in _bank_walk(
            association,
            approver_of[key],
            payers[index % len(payers)],
            assessments[key],
            receipts[key],
            bills[key],
            months,
        ):
            last_seq[event["type"]] = last_seq.get(event["type"], 0) + 1
            event["seq"] = last_seq[event["type"]]
            made.append(event)
    return made


def build_events(rng: random.Random, bank: random.Random, world: Json) -> list[Json]:
    """Every event, sorted as events.jsonl lists them.

    One type at a time, in the order of the spec's events table, and then
    the five bank types, which are made from the others. `seq` counts a
    type's events in the order they are made, before the sort. `bank` is the
    third stream, and only the bill plans draw from it here.
    """
    texts = load_templates()
    units: dict[str, list[str]] = {a["key"]: [] for a in world["associations"]}
    for unit in world["units"]:
        units[unit["association"]].append(unit["key"])

    assessments, due_days = _assessments(world, units)
    events = list(assessments)
    events += _payments(rng, assessments, due_days)
    events += _invoices(rng, world, units, texts)
    events += _service_requests(rng, world, units, texts)
    events += _dated_picks(
        rng,
        world,
        units,
        texts,
        event_type="violation_observed",
        per_association=params.VIOLATIONS_PER_ASSOCIATION,
        values=list(params.VIOLATION_CATEGORIES),
        template="violation",
        value_field="category",
        text_field="note",
    )
    events += _dated_picks(
        rng,
        world,
        units,
        texts,
        event_type="arc_request_submitted",
        per_association=params.ARC_REQUESTS_PER_ASSOCIATION,
        values=list(params.ARC_PROJECT_TYPES),
        template="arc",
        value_field="project_type",
        text_field="description",
    )
    events += build_bank_events(bank, world, events)
    events.sort(key=event_sort_key)
    return events


# Entry points


def generate(seed: int, scale: str) -> tuple[Json, list[Json]]:
    """The world and its sorted events for one seed and scale."""
    if scale not in params.SCALES:
        raise ValueError(f"unknown scale {scale!r}")
    rng = random.Random(seed)
    money = random.Random(seed + params.MONEY_SEED_OFFSET)
    bank = random.Random(seed + params.BANK_SEED_OFFSET)
    fake = Faker("en_US")
    fake.seed_instance(seed)
    world = build_world(rng, money, bank, fake, seed, scale)
    return world, build_events(rng, bank, world)


def write_world(out_dir: Path, seed: int, scale: str) -> tuple[Json, list[Json]]:
    """Write world.json and events.jsonl into `out_dir`, creating it if needed,
    and delete the loader's files and the replay's report there. Returns
    what was written."""
    world, events = generate(seed, scale)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in SIDE_FILES:
        (out_dir / name).unlink(missing_ok=True)
    (out_dir / WORLD_FILE).write_text(dump_line(world), encoding="ascii", newline="\n")
    with (out_dir / EVENTS_FILE).open("w", encoding="ascii", newline="\n") as file:
        for event in events:
            file.write(dump_line(event))
    return world, events
