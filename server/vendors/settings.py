"""The settings of the vendors' records (docs/specs/v2-vendor-records.md):
the reporting thresholds, the tax classifications and the days that count
as soon. Each is written here once, with the name of what it was read in,
and no table of the database holds one. This module gives no tax advice.
"""

from typing import NamedTuple


class ReportingThreshold(NamedTuple):
    """What an association's payments to a vendor in a calendar year are
    held against, and the name of the instructions it was read in."""

    cents: int
    read_in: str


# Each row is a setting to be checked against the IRS's own text. The key
# is the calendar year a payment is made in. A year with no row has no
# threshold. The instructions of December 2026 say that the amount may be
# adjusted for inflation beginning in calendar year 2027, so no year after
# 2026 has a row until a person has read its figure.
REPORTING_THRESHOLDS: dict[int, ReportingThreshold] = {
    2025: ReportingThreshold(
        60_000,
        "IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. April 2025)",
    ),
    2026: ReportingThreshold(
        200_000,
        "IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. December 2026)",
    ),
}

# The seven tax classifications a vendor can give, in the order of the
# boxes they were read in. The database's check lists the same seven, so a
# change to them is a migration.
TAX_CLASSIFICATIONS = (
    "individual",
    "c_corporation",
    "s_corporation",
    "partnership",
    "trust_or_estate",
    "limited_liability_company",
    "other",
)
TAX_CLASSIFICATIONS_READ_IN = "IRS, Form W-9 (Rev. March 2024), line 3a"

# A certificate or a license expires soon when it ends this many days from
# the day asked about, or fewer.
SOON_DAYS = 30
