"""Payload types the ledger's commands share."""

from typing import Annotated

from pydantic import Field

# An amount that must be above zero. One that may be zero uses
# actions.registry.Cents.
PositiveCents = Annotated[int, Field(strict=True, ge=1, le=10**12)]

# A period, written YYYY-MM: a year from 2000 to 2099 and a month from 01 to 12.
Month = Annotated[str, Field(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$")]
