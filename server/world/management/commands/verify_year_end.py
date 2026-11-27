"""manage.py verify_year_end: check one closed fiscal year of one
association against what the world's two files say its year end should
show."""

from argparse import ArgumentParser
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from ledger.checks import year_end_problems
from ledger.models import Account, FiscalYearClose, JournalLine, PeriodBalance
from tenancy.context import set_company
from world.generator import EVENTS_FILE
from world.loader import ID_MAP_FILE, Json
from world.management.commands import verify_statements as statements_command
from world.management.commands.verify_world import Check
from world.oracle import expected, expected_year_end, read_events
from world.oracle_statements import ExpectedStatements, expected_statements
from world.oracle_statements import budget as oracle_budget
from world.replay import ReplayError, Target, read_target

# The six checks, in the order they are made and printed.
CHECK_NAMES = (
    "year closed",
    "closing entry",
    "year-end problems",
    "next January",
    "December statements",
    "December balances",
)
# The account that holds each fund's balance, by the fund's code. Written
# out here and not taken from the oracle or from the command.
FUND_BALANCE_ROLES = {
    "operating": "operating_fund_balance",
    "reserve": "reserve_fund_balance",
}


@dataclass(frozen=True)
class YearEndExpected:
    """What the two oracles say the year end of one calendar year of one
    association should show."""

    # The lines of the closing entry, as signed cents by account role, a
    # debit positive, with no role whose amount is zero.
    closing_lines: dict[str, int]
    # By fund code: what the fund balance account holds once the year is
    # closed, on its natural side: the first oracle's balance of its role
    # as of the first day of the next year, with the sign turned.
    fund_balances: dict[str, int]
    # The four statements of the year's December, and the oracle's own
    # copy of the budget for the year.
    december: ExpectedStatements
    december_budget: dict[str, int]
    # The first oracle's balance of every account role as of the year's
    # last day, signed with a debit positive.
    december_balances: dict[str, int]


def year_end_expected(
    world: Json, events: list[Json], association_key: str, year: int
) -> YearEndExpected:
    """What both oracles give for the year end of `year`, from world.json
    and the association's events alone. The events are a list, since they
    are read for more than one date. Raises KeyError when world.json holds
    no assessment figures for that year."""
    next_year = expected(world, events, association_key, date(year + 1, 1, 1))
    last_day = expected(world, events, association_key, date(year, 12, 31))
    return YearEndExpected(
        closing_lines=expected_year_end(world, events, association_key, year),
        fund_balances={
            fund: -next_year.balances[role] for fund, role in FUND_BALANCE_ROLES.items()
        },
        december=expected_statements(world, events, association_key, f"{year}-12"),
        december_budget=oracle_budget(world, association_key, year),
        december_balances=last_day.balances,
    )


def _first_difference(wanted: Mapping[str, Any], found: Mapping[str, Any]) -> str:
    """Where two sets of figures by name first differ, in words."""
    different = sorted(
        name for name in {*wanted, *found} if wanted.get(name) != found.get(name)
    )
    first = different[0]
    return (
        f"{first}: {found.get(first, 'absent')} where {wanted.get(first, 'absent')} "
        f"is expected, and {len(different) - 1} more differ"
    )


def year_end_checks(target: Target, year: int, want: YearEndExpected) -> list[Check]:
    """The six checks of the year end of `year` of the association, for the
    company that is set, in the order of `CHECK_NAMES`. A check whose row,
    entry, period, statement or stored balances are not there fails; none
    raises for books that are not ready."""
    association_id = UUID(target.association_id)
    name = dict(zip(range(1, 7), CHECK_NAMES, strict=True))
    first_month = date(year, 1, 1)
    next_first_day = date(year + 1, 1, 1)
    checks: list[Check] = []

    # 1. One row for the year, closed by the system actor.
    row = (
        FiscalYearClose.objects.filter(
            association_id=association_id, first_month=first_month
        )
        .select_related("closing_entry")
        .first()
    )
    closed_by = (
        "no closed year"
        if row is None
        else f"closed by {row.closed_by_type}:{row.closed_by_id}"
    )
    checks.append(
        Check(
            name[1],
            row is not None
            and (row.closed_by_type, row.closed_by_id) == ("system", None),
            "closed by system:None",
            closed_by,
        )
    )

    # 2. Its closing entry: dated the first day of the next year, of the
    # kind `year_end`, with exactly the lines the oracle gives, by role.
    wanted_lines = sorted(want.closing_lines.items())
    wanted_entry = (
        f"dated {next_first_day}, year_end, {len(wanted_lines)} lines"
        if wanted_lines
        else "no closing entry"
    )
    if row is None:
        checks.append(Check(name[2], False, wanted_entry, "no closed year"))
    elif row.closing_entry is None:
        checks.append(
            Check(name[2], not wanted_lines, wanted_entry, "no closing entry")
        )
    else:
        entry = row.closing_entry
        lines = sorted(
            JournalLine.objects.filter(entry_id=entry.id).values_list(
                "account__role", "amount_cents"
            )
        )
        found_entry = f"dated {entry.entry_date}, {entry.kind}, {len(lines)} lines"
        if lines != wanted_lines:
            # A role with two lines is not what the oracle gives, whatever
            # they add up to: it is shown with both.
            by_role: dict[str, list[int]] = {}
            for role, cents in lines:
                by_role.setdefault(role, []).append(cents)
            found_entry += ", " + _first_difference(
                dict(wanted_lines),
                {
                    role: amounts[0] if len(amounts) == 1 else amounts
                    for role, amounts in by_role.items()
                },
            )
        checks.append(
            Check(
                name[2],
                entry.entry_date == next_first_day
                and entry.kind == "year_end"
                and lines == wanted_lines,
                wanted_entry,
                found_entry,
            )
        )

    # 3. The ledger's own check of its closed years reports nothing.
    problems = year_end_problems(association_id)
    checks.append(
        Check(
            name[3],
            not problems,
            "no problem",
            f"{len(problems)} reported, the first: {problems[0]}"
            if problems
            else "no problem",
        )
    )

    # 4. The balance sheet of the next January: nothing is left as a result
    # of earlier years, and each fund balance account holds the first
    # oracle's balance of its role.
    role_of = {
        code: role
        for role, code in Account.objects.filter(
            association_id=association_id
        ).values_list("role", "code")
    }
    balance_sheet = dict(statements_command.STATEMENTS)["balance sheet"]
    wanted_january: dict[str, Any] = {
        fund: (0, {role: want.fund_balances[fund]})
        for fund, role in FUND_BALANCE_ROLES.items()
    }
    january = balance_sheet(association_id, next_first_day)
    if january is None:
        checks.append(
            Check(
                name[4],
                False,
                str(wanted_january),
                f"no period for {next_first_day.isoformat()[:7]}",
            )
        )
    else:
        found_january = {
            fund["code"]: (
                fund["fund_balance"]["prior_years_net_cents"],
                {
                    role_of.get(account["code"], account["code"]): account[
                        "amount_cents"
                    ]
                    for account in fund["fund_balance"]["accounts"]
                },
            )
            for fund in january["funds"]
        }
        checks.append(
            Check(
                name[4],
                found_january == wanted_january,
                str(wanted_january),
                str(found_january),
            )
        )

    # 5. The four statements of December, read now, after the close, still
    # hold every check of `verify_statements`, and December's balance sheet
    # shows each fund ending at what its balance account holds once the
    # year is closed: closing the year changed no statement of its last
    # month, and the total did not move.
    december = f"{year}-12"
    statement_checks, _ = statements_command.statement_checks(
        target, december, want.december, want.december_budget
    )
    failed = [check for check in statement_checks if not check.holds]
    sheet = balance_sheet(association_id, date(year, 12, 1))
    ends = (
        None
        if sheet is None
        else {
            fund["code"]: fund["fund_balance"]["end_cents"] for fund in sheet["funds"]
        }
    )
    if failed:
        found_december = (
            f"{len(failed)} of {len(statement_checks)} statement checks failed, "
            f"the first: {failed[0].line()}"
        )
    elif ends is None:
        found_december = f"no period for {december}"
    else:
        found_december = (
            f"all {len(statement_checks)} statement checks hold and each fund "
            f"ends at {ends}"
        )
    checks.append(
        Check(
            name[5],
            not failed and ends == want.fund_balances,
            f"all {len(statement_checks)} statement checks hold and each fund "
            f"ends at {want.fund_balances}",
            found_december,
        )
    )

    # 6. The balances stored when December was closed are the first
    # oracle's balances as of the year's last day: closing the year changed
    # nothing in a closed month.
    stored = dict(
        PeriodBalance.objects.filter(
            association_id=association_id, period__first_day=date(year, 12, 1)
        ).values_list("account__role", "closing_cents")
    )
    if not stored:
        found_stored = f"no stored balances of {december}"
    elif stored == want.december_balances:
        found_stored = f"{len(stored)} closing balances agree"
    else:
        found_stored = _first_difference(want.december_balances, stored)
    checks.append(
        Check(
            name[6],
            stored == want.december_balances,
            f"{len(want.december_balances)} closing balances",
            found_stored,
        )
    )
    return checks


class Command(BaseCommand):
    help = (
        "Check the year end of one calendar year of one association of the "
        "world in a folder: the year is closed by the system actor; its "
        "closing entry is dated the first day of the next year, is of the "
        "kind year_end and has exactly the lines world.json and "
        "events.jsonl alone give; the ledger's check of its closed years "
        "reports nothing; the balance sheet of the next January shows no "
        "result of earlier years and each fund balance account at what the "
        "same two files give; the four statements of December still agree "
        "with them, figure by figure, and end where the fund balance "
        "accounts now stand; and the balances stored for December are "
        "theirs. Prints one line for each of the six checks and exits 1 if "
        "one fails."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--year", type=int, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        year: int = options["year"]
        if not 2000 <= year <= 2098:
            raise CommandError(f"{year} is not a year from 2000 to 2098")
        events_path = folder / EVENTS_FILE
        try:
            target = read_target(folder, options["association"])
        except ReplayError as exc:
            raise CommandError(exc.reason) from exc
        if not events_path.exists():
            raise CommandError(f"{events_path} does not exist; run generate_world")

        try:
            # A list, and only this association's events: the oracles read
            # them for more than one date.
            events = [
                event
                for event in read_events(events_path)
                if event["association"] == target.association_key
            ]
            want = year_end_expected(target.world, events, target.association_key, year)
        except ValueError as exc:
            raise CommandError(f"{events_path} does not parse: {exc}") from exc
        except KeyError as exc:
            raise CommandError(
                f"{folder} holds no {exc.args[0]} for {target.association_key}: the "
                f"year end of {year} cannot be worked out"
            ) from exc
        try:
            with transaction.atomic():
                set_company(target.company_id)
                checks = year_end_checks(target, year, want)
        except KeyError as exc:
            # A unit or a vendor of the events that the loader never made.
            raise CommandError(
                f"{exc.args[0]} is not in {folder / ID_MAP_FILE}; run load_world"
            ) from exc

        for check in checks:
            self.stdout.write(check.line())
        failed = sum(1 for check in checks if not check.holds)
        name = f"{target.association_key} {year}"
        if failed:
            raise CommandError(f"{name}: {failed} of {len(checks)} checks failed")
        self.stdout.write(f"{name}: all {len(checks)} checks hold")
