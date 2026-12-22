"""A vendor's standing: one rule, written here once
(docs/specs/v2-vendor-records.md, part 4, and
docs/specs/v3-insurance-required.md, "The rule"). The list of the vendors,
a vendor's reading, the bills' reading, the vendors' submissions and the
form of a bill recorded by hand all ask it here.

The standing is worked out from the vendor's records, what the company
requires of every vendor and a day handed in, and is stored nowhere.
Nothing in this module reads a date of today: a caller hands the day in,
and every test hands in a fixed day. The rule takes one day from the other
and never adds days to a day, in Python and in SQL alike, so that it
answers for every day a date can hold.

Which row stands: of a vendor's certificates of one kind of cover, of its
licenses of one number and of its tax forms, the row recorded last, which
is the one with the greatest id. An id is time-ordered, and no
`created_at` is read. So a newer row stands in the place of an older one
whatever the two days are. What the company requires is the row recorded
last too: the one that stands now, whatever day is asked about.
"""

import datetime
from collections.abc import Hashable, Iterable, Sequence
from dataclasses import dataclass
from uuid import UUID

from django.db import connection

from vendors import settings
from vendors.models import LIABILITY

# The eight states, in the order the rule tries them: the first that applies
# is the vendor's. What is not there or has ended comes before what is too
# low, and that before what will end.
NO_TAX_FORM = "no_tax_form"
INSURANCE_MISSING = "insurance_missing"
INSURANCE_EXPIRED = "insurance_expired"
LICENSE_EXPIRED = "license_expired"
INSURANCE_BELOW = "insurance_below"
INSURANCE_EXPIRING = "insurance_expiring"
LICENSE_EXPIRING = "license_expiring"
GOOD = "good"
STANDINGS = (
    NO_TAX_FORM,
    INSURANCE_MISSING,
    INSURANCE_EXPIRED,
    LICENSE_EXPIRED,
    INSURANCE_BELOW,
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
class Requirement:
    """What the company requires of every vendor, for general liability
    alone. An amount that is None is not asked."""

    certificate_required: bool
    least_each_cents: int | None
    least_total_cents: int | None


@dataclass(frozen=True)
class CertificateFacts:
    """What the rule reads of one certificate. The two amounts are None
    where nobody recorded them."""

    id: UUID
    kind: str
    expires_on: datetime.date
    each_occurrence_cents: int | None
    total_cents: int | None


@dataclass(frozen=True)
class StandingFacts:
    """The five facts of a vendor, from the rows that stand. None has a
    default, so that no reading can forget one."""

    # Whether the vendor has a tax form row.
    tax_form_on_file: bool
    # Of the last day of the certificate that stands for each kind of
    # cover, the earliest. None with no certificate.
    insured_through: datetime.date | None
    # Of the last day of the license that stands for each license number,
    # the earliest. None with no license.
    licensed_through: datetime.date | None
    # Whether a certificate is required and the vendor has none of general
    # liability.
    insurance_missing: bool
    # Whether an amount of the general liability certificate that stands is
    # recorded and is below the one required.
    insurance_below: bool


def _ended(through: datetime.date | None, on: datetime.date) -> bool:
    """Whether the last day is before `on`. A certificate still counts on
    its last day, and a day that is not there has not ended."""
    return through is not None and through < on


def _ends_soon(through: datetime.date | None, on: datetime.date) -> bool:
    """Whether the days from `on` to the last day are SOON_DAYS or fewer."""
    return through is not None and (through - on).days <= settings.SOON_DAYS


def vendor_standing(facts: StandingFacts, on: datetime.date) -> str:
    """A vendor's standing on the day `on`: the first of the seven states
    that are not good that applies, in the order of `STANDINGS`, or
    `good`."""
    if not facts.tax_form_on_file:
        return NO_TAX_FORM
    if facts.insurance_missing:
        return INSURANCE_MISSING
    if _ended(facts.insured_through, on):
        return INSURANCE_EXPIRED
    if _ended(facts.licensed_through, on):
        return LICENSE_EXPIRED
    if facts.insurance_below:
        return INSURANCE_BELOW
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


def _is_below(recorded: int | None, least: int | None) -> bool:
    """Whether an amount is recorded, one is asked, and the first is below
    the second. An amount that is None on either side is not compared."""
    return recorded is not None and least is not None and recorded < least


def facts_of_rows(
    tax_forms: int,
    certificates: Sequence[CertificateFacts],
    licenses: Sequence[tuple[UUID, str, datetime.date]],
    requirement: Requirement | None,
) -> StandingFacts:
    """The five facts of one vendor from its rows and from what the company
    requires: how many tax forms it has, its certificates, its licenses as
    (id, license number, last day), and the requirement that stands, or
    None where none was ever set."""

    def through(
        rows: Sequence[tuple[UUID, str, datetime.date]],
    ) -> datetime.date | None:
        standing = standing_rows((row_id, group) for row_id, group, _ in rows).values()
        days = [day for row_id, _, day in rows if row_id in standing]
        return min(days) if days else None

    latest = standing_rows((row.id, row.kind) for row in certificates).get(LIABILITY)
    cover = next((row for row in certificates if row.id == latest), None)
    return StandingFacts(
        tax_form_on_file=tax_forms > 0,
        insured_through=through(
            [(row.id, row.kind, row.expires_on) for row in certificates]
        ),
        licensed_through=through(licenses),
        insurance_missing=(
            requirement is not None
            and requirement.certificate_required
            and cover is None
        ),
        insurance_below=(
            requirement is not None
            and cover is not None
            and (
                _is_below(cover.each_occurrence_cents, requirement.least_each_cents)
                or _is_below(cover.total_cents, requirement.least_total_cents)
            )
        ),
    )


# --- For a statement ---------------------------------------------------------------

# The five facts, each as an expression of a statement that names the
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
# The requirement that stands: one row, or none where none was ever set. It
# is found by the fence, as every row of the company is.
REQUIREMENT_SQL = """
  SELECT certificate_required, least_each_cents, least_total_cents
  FROM liability_requirement
  ORDER BY id DESC
  LIMIT 1"""
# The general liability certificate that stands for the vendor `v`, with its
# amounts, which are null where it has no detail: one row, or none.
LIABILITY_COVER_SQL = f"""
  SELECT certificate.id, detail.each_occurrence_cents, detail.total_cents
  FROM vendor_insurance_certificate certificate
  LEFT JOIN vendor_insurance_detail detail
    ON detail.certificate_id = certificate.id
  WHERE certificate.vendor_id = v.id AND certificate.kind = '{LIABILITY}'
  ORDER BY certificate.id DESC
  LIMIT 1"""
# Whether an amount of `cover` is below the one of `required`. It is null
# where nothing is below and an amount is not there, so it stands only
# where null is as false: in a WHERE or a WHEN.
COVER_BELOW_SQL = (
    "(cover.each_occurrence_cents < required.least_each_cents"
    " OR cover.total_cents < required.least_total_cents)"
)
# Each of the two is an EXISTS, or two of them, and so true or false and
# never null, also where no requirement was ever set.
INSURANCE_MISSING_SQL = f"""(
  EXISTS (
    SELECT 1 FROM ({REQUIREMENT_SQL}) required WHERE required.certificate_required)
  AND NOT EXISTS (
    SELECT 1 FROM vendor_insurance_certificate
    WHERE vendor_id = v.id AND kind = '{LIABILITY}'))"""
INSURANCE_BELOW_SQL = f"""EXISTS (
  SELECT 1
  FROM ({LIABILITY_COVER_SQL}) cover
  CROSS JOIN ({REQUIREMENT_SQL}) required
  WHERE {COVER_BELOW_SQL})"""
# The five as a join of such a statement: it gives one row, `facts`, for
# each vendor, with the five columns of `StandingFacts` in its order.
FACTS_JOIN_SQL = f"""
CROSS JOIN LATERAL (
  SELECT {TAX_FORM_ON_FILE_SQL} AS tax_form_on_file,
         {INSURED_THROUGH_SQL} AS insured_through,
         {LICENSED_THROUGH_SQL} AS licensed_through,
         {INSURANCE_MISSING_SQL} AS insurance_missing,
         {INSURANCE_BELOW_SQL} AS insurance_below
) facts
"""
FACTS_COLUMNS_SQL = (
    "facts.tax_form_on_file, facts.insured_through, facts.licensed_through,"
    " facts.insurance_missing, facts.insurance_below"
)
# The day asked about, as a join of such a statement: it takes the day as
# its one parameter and gives it as `asked.day`.
ASKED_JOIN_SQL = """
CROSS JOIN (SELECT %s::date AS day) asked
"""


def not_good_sql() -> str:
    """The condition "not in good standing" on the day `asked.day`, for a
    statement with the two joins above. It is made of the five facts and
    is `vendor_standing` as a condition: one term for each of the seven
    states that are not good, in the rule's order. A day that is null is in
    no term, and the condition is true or false and never null.
    `vendors/tests/test_standing.py` holds it to `vendor_standing` for
    every set of facts and for vendors in every state."""
    soon = int(settings.SOON_DAYS)
    return (
        "COALESCE(NOT facts.tax_form_on_file"
        " OR facts.insurance_missing"
        " OR facts.insured_through < asked.day"
        " OR facts.licensed_through < asked.day"
        " OR facts.insurance_below"
        f" OR (facts.insured_through - asked.day) <= {soon}"
        f" OR (facts.licensed_through - asked.day) <= {soon}, false)"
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
