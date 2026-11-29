"""The shipped settings of the vendors' records, held to the spec (V2-19).

The values are written out here and none is taken from the code. The
founder's session read the two thresholds and the seven classifications in
the IRS's own text on 2026-11-29; this test pins them and checks nothing
against that text.
"""

from vendors import settings


def test_the_settings_are_the_specs() -> None:
    """protects=the thresholds, the classifications and the days that count
    as soon are the ones the spec writes, each with the name of what it was
    read in, letter for letter;
    fails_when=an amount, a year, a name, a classification or the number
    of days is another, or a year after 2026 has a row;
    no_claim=that a setting is right: whoever changes one holds it against
    the IRS's own text first.
    """
    assert settings.REPORTING_THRESHOLDS == {
        2025: (
            60_000,
            "IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. April 2025)",
        ),
        2026: (
            200_000,
            "IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. December 2026)",
        ),
    }
    assert list(settings.REPORTING_THRESHOLDS) == [2025, 2026]
    assert max(settings.REPORTING_THRESHOLDS) == 2026
    for year, threshold in settings.REPORTING_THRESHOLDS.items():
        assert isinstance(year, int) and not isinstance(year, bool)
        # Integer cents, by name as by place.
        assert (threshold.cents, threshold.read_in) == tuple(threshold)
        assert type(threshold.cents) is int
    assert settings.REPORTING_THRESHOLDS[2025].cents == 60_000
    assert settings.REPORTING_THRESHOLDS[2026].cents == 200_000
    assert settings.TAX_CLASSIFICATIONS == (
        "individual",
        "c_corporation",
        "s_corporation",
        "partnership",
        "trust_or_estate",
        "limited_liability_company",
        "other",
    )
    assert settings.TAX_CLASSIFICATIONS_READ_IN == (
        "IRS, Form W-9 (Rev. March 2024), line 3a"
    )
    assert settings.SOON_DAYS == 30 and type(settings.SOON_DAYS) is int
