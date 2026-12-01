"""A violation's status and a photograph's state: one rule each, written
here once (docs/specs/m4-7-1-inspections.md). Both are worked out when
they are read and stored nowhere, and neither reads a clock.

A violation is `to_notice` while it is not closed and has no notice,
`noticed` while it is not closed and has one, and `cured` or `withdrawn`
by its closing.

A finding whose violation was closed as withdrawn was taken back: it
stays, and counts for nothing here. A photograph is `finding_recorded`
when it holds a finding that was not taken back, and `no_finding`
otherwise. A withdrawn photograph has no state: no list holds it.

Past its day is no status: it is a mark a page gives by its own day.
"""

from inspections.models import CURED, WITHDRAWN

TO_NOTICE = "to_notice"
NOTICED = "noticed"
# In the order a page lists them.
VIOLATION_STATUSES = (TO_NOTICE, NOTICED, CURED, WITHDRAWN)

FINDING_RECORDED = "finding_recorded"
NO_FINDING = "no_finding"
PHOTOGRAPH_STATES = (FINDING_RECORDED, NO_FINDING)


def violation_status(closed_as: str | None, notices: int) -> str:
    """A violation's status, from the reason of its closing, or None where
    it is not closed, and from how many notices it has."""
    if closed_as is not None:
        return closed_as
    return NOTICED if notices else TO_NOTICE


# The same rule as a condition of a statement, for where violations are
# counted or a page of them is filtered. It is added to a statement that
# reads `violation v` with the two joins below, so `closing` is the
# violation's closing and `latest` its notice of the greatest number, each
# null when there is none. `inspections/tests/test_status.py` holds it to
# `violation_status` for violations of every status.
VIOLATION_STATUS_JOINS = """
LEFT JOIN violation_closing closing ON closing.violation_id = v.id
LEFT JOIN LATERAL (
    SELECT notice.id, notice.number, notice.notice_date, notice.cure_by
    FROM violation_notice notice
    WHERE notice.violation_id = v.id
    ORDER BY notice.number DESC
    LIMIT 1
) latest ON TRUE
"""
VIOLATION_STATUS_SQL = {
    TO_NOTICE: " AND closing.id IS NULL AND latest.id IS NULL",
    NOTICED: " AND closing.id IS NULL AND latest.id IS NOT NULL",
    CURED: f" AND closing.reason = '{CURED}'",
    WITHDRAWN: f" AND closing.reason = '{WITHDRAWN}'",
}
# A violation that waits for a person: one that needs a notice. It is the
# fragment above and has no condition of its own, so that whoever changes
# what needs a notice changes what waits with it.
VIOLATION_WAITING_SQL = VIOLATION_STATUS_SQL[TO_NOTICE]


def taken_back(closed_as: str | None) -> bool:
    """Whether a finding was taken back, from the reason its violation was
    closed with, or None where it is not closed."""
    return closed_as == WITHDRAWN


def photograph_state(findings_that_stand: int) -> str:
    """A photograph's state, from how many findings it holds that were not
    taken back."""
    return FINDING_RECORDED if findings_that_stand else NO_FINDING


def finding_stands_sql(finding: str) -> str:
    """For a statement: the condition that the row `finding` of
    `inspection_finding` was not taken back."""
    return (
        "NOT EXISTS (SELECT 1 FROM violation_closing taken "
        f"WHERE taken.violation_id = {finding}.violation_id "
        f"AND taken.reason = '{WITHDRAWN}')"
    )


def not_withdrawn_sql(photograph: str) -> str:
    """For a statement: the condition that the row `photograph` of
    `inspection_photograph` was not withdrawn."""
    return (
        "NOT EXISTS (SELECT 1 FROM inspection_photograph_withdrawal gone "
        f"WHERE gone.photograph_id = {photograph}.id)"
    )


def _holds_a_finding_sql(photograph: str) -> str:
    return (
        "EXISTS (SELECT 1 FROM inspection_finding held "
        f"WHERE held.photograph_id = {photograph}.id AND "
        f"{finding_stands_sql('held')})"
    )


# The photograph's rule as a condition of a statement that reads
# `inspection_photograph p`. The same test holds it to `photograph_state`.
PHOTOGRAPH_STATE_SQL = {
    FINDING_RECORDED: f" AND {_holds_a_finding_sql('p')}",
    NO_FINDING: f" AND NOT {_holds_a_finding_sql('p')}",
}
