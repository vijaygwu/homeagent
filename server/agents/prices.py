"""What a model call costs: prices per model, and the arithmetic on them.

The prices are a table in code, which can fall out of date; the provider's
bill is the authority. Every amount here is in whole millionths of a
dollar, rounded up, and no floating point is used.

Checked on 2026-11-26 against the provider's published prices
(https://platform.claude.com/docs/en/about-claude/pricing): the row for
Claude Opus 5.5 reads $4 per million base input tokens, $5 per million
tokens written to the five-minute cache, $0.20 per million tokens read from
cache and $20 per million output tokens. A write to the one-hour cache is
$8 per million; the invoice agent never asks for that cache, and the spend
guard's worst case for a request, every byte at the cache-write price,
would not hold if it did.
"""

import datetime
from dataclasses import dataclass
from decimal import Decimal

MICRO = 1_000_000


@dataclass(frozen=True)
class Price:
    """One model's prices, each in millionths of a dollar per million
    tokens, and the day they were written down."""

    input: int
    output: int
    cache_read: int
    cache_write: int
    as_of: datetime.date


def per_million(dollars: str) -> int:
    """A price written in dollars per million tokens, `0.20`, as whole
    millionths of a dollar per million tokens."""
    micro = Decimal(dollars) * MICRO
    if micro != micro.to_integral_value():
        raise ValueError(f"{dollars} is not a whole number of millionths of a dollar")
    return int(micro)


# Dollars per million tokens: input, output, cache read, cache write (the
# five-minute cache). A model that is not here cannot be called.
PRICES: dict[str, Price] = {
    "claude-opus-5-5": Price(
        input=per_million("4.00"),
        output=per_million("20.00"),
        cache_read=per_million("0.20"),
        cache_write=per_million("5.00"),
        as_of=datetime.date(2026, 11, 26),
    ),
}


class UnknownPrice(Exception):
    """The price table has no usable row for this model."""

    def __init__(self, model: str, reason: str) -> None:
        super().__init__(f"{model}: {reason}")
        self.model = model
        self.reason = reason


def price_of(model: str, table: dict[str, Price] | None = None) -> Price:
    """The row for `model`. A model with no row, or a row without all four
    prices above zero and a date, cannot be called."""
    rows = PRICES if table is None else table
    price = rows.get(model)
    if price is None:
        raise UnknownPrice(model, "the price table has no row for this model")
    figures = (price.input, price.output, price.cache_read, price.cache_write)
    if not all(isinstance(figure, int) and figure > 0 for figure in figures):
        raise UnknownPrice(model, "its row needs all four prices above zero")
    if not isinstance(price.as_of, datetime.date):
        raise UnknownPrice(model, "its row has no date")
    return price


def round_up_micro(price_times_tokens: int) -> int:
    """A sum of (tokens times price per million tokens) as whole millionths
    of a dollar, rounded up."""
    return -(-price_times_tokens // MICRO)


def worst_case_micro(price: Price, body_bytes: int, max_tokens: int) -> int:
    """The most one attempt can cost: every byte of the request body as one
    token at the cache-write price, which is the dearest input price, and
    `max_tokens` at the output price."""
    return round_up_micro(body_bytes * price.cache_write + max_tokens * price.output)


def cost_micro(
    price: Price,
    *,
    input_tokens: int,
    output_tokens: int,
    cache_read_tokens: int,
    cache_write_tokens: int,
) -> int:
    """What the tokens the API reported cost."""
    return round_up_micro(
        input_tokens * price.input
        + output_tokens * price.output
        + cache_read_tokens * price.cache_read
        + cache_write_tokens * price.cache_write
    )


def dollars_to_micro(dollars: str) -> int:
    """An amount written in dollars, `30` or `12.50`, in millionths of a
    dollar. Anything finer than a millionth, or not a number, is refused."""
    try:
        amount = Decimal(dollars)
    except ArithmeticError as exc:
        raise ValueError(f"{dollars!r} is not an amount in dollars") from exc
    if not amount.is_finite() or amount < 0:
        raise ValueError(f"{dollars!r} is not an amount in dollars")
    micro = amount * MICRO
    if micro != micro.to_integral_value():
        raise ValueError(f"{dollars!r} is not an amount in dollars")
    return int(micro)


def micro_to_dollars(micro: int) -> str:
    """Millionths of a dollar as dollars with six decimals: `12.345678`."""
    sign = "-" if micro < 0 else ""
    whole, part = divmod(abs(micro), MICRO)
    return f"{sign}{whole}.{part:06d}"
