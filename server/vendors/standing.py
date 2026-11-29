"""A vendor's standing: one rule, written here once
(docs/specs/v2-vendor-records.md, part 4). The list of the vendors, a
vendor's reading and the bills' reading all ask it here.

The standing is worked out from the vendor's records and a day handed in,
and is stored nowhere. Nothing in this module reads a date of today: a
caller hands the day in, and every test hands in a fixed day. The rule
takes one day from the other and never adds days to a day, in Python and
in SQL alike, so that it answers for every day a date can hold.

Which row stands: of a vendor's certificates of one kind of cover, of its
licenses of one number and of its tax forms, the row recorded last, which
is the one with the greatest id. An id is time-ordered, and no
`created_at` is read. So a newer row stands in the place of an older one
whatever the two days are.
"""

import datetime
from collections.abc import Hashable, Iterable, Sequence
from dataclasses import dataclass
from uuid import UUID

from django.db import connection

from vendors import settings

# The six states, in the order the rule tries them: the first that applies
# is the vendor's.
NO_TAX_FORM = "no_tax_form"
INSURANCE_EXPIRED = "insurance_expired"
LICENSE_EXPIRED = "license_expired"
INSURANCE_EXPIRING = "insurance_expiring"
LICENSE_EXPIRING = "license_expiring"
GOOD = "good"
STANDINGS = (
    NO_TAX_FORM,
    INSURANCE_EXPIRED,
    LICENSE_EXPIRED,
    INSURANCE_EXPIRING,
    LICENSE_EXPIRING,
    GOOD,
)

# The states of a row of a certificate or of a license, and of a tax form.
REPLACED = "replaced"
EXPIRED = "expired"
EXPIRING = "expiring"
IN_FORCE = "in_force"
ON_FILE = "on_file"


@dataclass(frozen=True)
class StandingFacts:
    """The three facts of a vendor, from the rows that stand."""

    # Whether the vendor has a tax form row.
    tax_form_on_file: bool
    # Of the last day of the certificate that stands for each kind of
    # cover, the earliest. None with no certificate.
    insured_through: datetime.date | None
    # Of the last day of the license that stands for each license number,
    # the earliest. None with no license.
    licensed_through: datetime.date | None


def _ended(through: datetime.date | None, on: datetime.date) -> bool:
    """Whether the last day is before `on`. A certificate still counts on
    its last day, and a day that is not there has not ended."""
    return through is not None and through < on


def _ends_soon(through: datetime.date | None, on: datetime.date) -> bool:
    """Whether the days from `on` to the last day are SOON_DAYS or fewer."""
    return through is not None and (through - on).days <= settings.SOON_DAYS


def vendor_standing(facts: StandingFacts, on: datetime.date) -> str:
    """A vendor's standing on the day `on`: the first of the five states
    that are not good that applies, in the order of `STANDINGS`, or
    `good`."""
    if not facts.tax_form_on_file:
        return NO_TAX_FORM
    if _ended(facts.insured_through, on):
        return INSURANCE_EXPIRED
    if _ended(facts.licensed_through, on):
        return LICENSE_EXPIRED
    if _ends_soon(facts.insured_through, on):
        return INSURANCE_EXPIRING
    if _ends_soon(facts.licensed_through, on):
        return LICENSE_EXPIRING
    return GOOD


def record_state(expires_on: datetime.date, stands: bool, on: datetime.date) -> str:
    """The state of one row of a certificate or of a license on the day
    `on`: `replaced` when a row of the same kind or number was recorded
    after it, whatever its day; otherwise `expired`, `expiring` or
    `in_force`, by the two comparisons of the rule above."""
    if not stands:
        return REPLACED
    if _ended(expires_on, on):
        return EXPIRED
    if _ends_soon(expires_on, on):
        return EXPIRING
    return IN_FORCE


def tax_form_state(stands: bool) -> str:
    """The state of one row of a tax form: `on_file` when it stands, and
    `replaced` when a form was recorded after it."""
    return ON_FILE if stands else REPLACED


def standing_rows[G: Hashable](rows: Iterable[tuple[UUID, G]]) -> dict[G, UUID]:
    """Which row stands in each group: of the rows, each an id and what
    groups it (a kind of cover, a license number, or one value for every
    tax form), the id recorded last in its group, which is the greatest."""
    latest: dict[G, UUID] = {}
    for row_id, group in rows:
        if group not in latest or row_id > latest[group]:
            latest[group] = row_id
    return latest


def facts_of_rows(
    tax_forms: int,
    certificates: Sequence[tuple[UUID, str, datetime.date]],
    licenses: Sequence[tuple[UUID, str, datetime.date]],
) -> StandingFacts:
    """The three facts of one vendor from its rows: how many tax forms it
    has, its certificates as (id, kind, last day) and its licenses as (id,
    license number, last day)."""

    def through(
        rows: Sequence[tuple[UUID, str, datetime.date]],
    ) -> datetime.date | None:
        standing = standing_rows((row_id, group) for row_id, group, _ in rows).values()
        days = [day for row_id, _, day in rows if row_id in standing]
        return min(days) if days else None

    return StandingFacts(
        tax_form_on_file=tax_forms > 0,
        insured_through=through(certificates),
        licensed_through=through(licenses),
    )


# --- For a statement ---------------------------------------------------------------

# The three facts, each as an expression of a statement that names the
# vendor `v`. The row with the greatest id of a kind of cover, and of a
# license number, is the one that stands.
TAX_FORM_ON_FILE_SQL = "EXISTS (SELECT 1 FROM vendor_tax_form WHERE vendor_id = v.id)"
INSURED_THROUGH_SQL = """(
  SELECT MIN(standing.expires_on) FROM (
    SELECT DISTINCT ON (kind) expires_on
    FROM vendor_insurance_certificate
    WHERE vendor_id = v.id
    ORDER BY kind, id DESC
  ) standing)"""
LICENSED_THROUGH_SQL = """(
  SELECT MIN(standing.expires_on) FROM (
    SELECT DISTINCT ON (license_number) expires_on
    FROM vendor_license
    WHERE vendor_id = v.id
    ORDER BY license_number, id DESC
  ) standing)"""
# The three as a join of such a statement: it gives one row, `facts`, for
# each vendor, with the three columns of `StandingFacts` in its order.
FACTS_JOIN_SQL = f"""
CROSS JOIN LATERAL (
  SELECT {TAX_FORM_ON_FILE_SQL} AS tax_form_on_file,
         {INSURED_THROUGH_SQL} AS insured_through,
         {LICENSED_THROUGH_SQL} AS licensed_through
) facts
"""
FACTS_COLUMNS_SQL = (
    "facts.tax_form_on_file, facts.insured_through, facts.licensed_through"
)
# The day asked about, as a join of such a statement: it takes the day as
# its one parameter and gives it as `asked.day`.
ASKED_JOIN_SQL = """
CROSS JOIN (SELECT %s::date AS day) asked
"""


def not_good_sql() -> str:
    """The condition "not in good standing" on the day `asked.day`, for a
    statement with the two joins above. It is made of the three facts and
    is `vendor_standing` as a condition: one term for each of the five
    states that are not good, in the rule's order. A fact that is null is
    in no term. `vendors/tests/test_standing.py` holds it to
    `vendor_standing` for vendors in every state."""
    soon = int(settings.SOON_DAYS)
    return (
        "(NOT facts.tax_form_on_file"
        " OR facts.insured_through < asked.day"
        " OR facts.licensed_through < asked.day"
        f" OR (facts.insured_through - asked.day) <= {soon}"
        f" OR (facts.licensed_through - asked.day) <= {soon})"
    )


_FACTS_SQL = f"""
SELECT v.id, {FACTS_COLUMNS_SQL}
FROM vendor v
{FACTS_JOIN_SQL}
WHERE v.id = ANY(%s)
"""


def standing_facts(vendor_ids: Iterable[UUID]) -> dict[UUID, StandingFacts]:
    """The facts of a set of vendors of the company, by one statement
    whatever their number. A vendor that is not the company's has no
    entry."""
    ids = list(dict.fromkeys(vendor_ids))
    if not ids:
        return {}
    with connection.cursor() as cursor:
        cursor.execute(_FACTS_SQL, [ids])
        return {row[0]: StandingFacts(*row[1:]) for row in cursor.fetchall()}
