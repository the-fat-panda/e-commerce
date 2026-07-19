"""Money handling.

Amounts are stored as an integer number of *minor units* (cents for USD, pence
for GBP, and so on) together with an ISO-4217 currency code. Working in integer
minor units avoids binary floating point representation errors; conversions
from decimals go through :func:`round_half_up` so that half-cent values round
in the conventional retail direction.

The :class:`Money` type is immutable and only supports arithmetic between
matching currencies.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, List, Union

Number = Union[int, Decimal, str]

# Number of minor units in one major unit, keyed by currency. Currencies not
# listed default to 100 (two decimal places), which covers the vast majority of
# real-world money.
_MINOR_UNITS = {
    "USD": 100,
    "EUR": 100,
    "GBP": 100,
    "CAD": 100,
    "AUD": 100,
    "JPY": 1,
    "INR": 100,
}

_SYMBOLS = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "CAD": "$",
    "AUD": "$",
    "JPY": "¥",
    "INR": "₹",
}


def minor_units(currency: str) -> int:
    """Return the number of minor units in one major unit of *currency*."""
    return _MINOR_UNITS.get(currency.upper(), 100)


def round_half_up(value: Decimal) -> int:
    """Round a :class:`~decimal.Decimal` to the nearest integer, half away from
    zero. This is the rounding convention shoppers expect at a till.
    """
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


class Money:
    """An immutable monetary amount in a single currency."""

    __slots__ = ("_minor", "_currency")

    def __init__(self, amount_minor: int, currency: str = "USD") -> None:
        if not isinstance(amount_minor, int):
            raise TypeError("amount_minor must be an int number of minor units")
        self._minor = amount_minor
        self._currency = currency.upper()

    # -- constructors ----------------------------------------------------
    @classmethod
    def zero(cls, currency: str = "USD") -> "Money":
        return cls(0, currency)

    @classmethod
    def of(cls, major: Number, currency: str = "USD") -> "Money":
        """Build a Money value from a major-unit amount (e.g. ``19.99``)."""
        scale = minor_units(currency)
        value = Decimal(str(major)) * scale
        return cls(round_half_up(value), currency)

    # -- accessors -------------------------------------------------------
    @property
    def minor(self) -> int:
        return self._minor

    @property
    def currency(self) -> str:
        return self._currency

    @property
    def major(self) -> Decimal:
        """The amount expressed in major units as a Decimal."""
        return Decimal(self._minor) / Decimal(minor_units(self._currency))

    def is_zero(self) -> bool:
        return self._minor == 0

    def is_positive(self) -> bool:
        return self._minor > 0

    # -- internal helpers ------------------------------------------------
    def _check(self, other: "Money") -> None:
        if not isinstance(other, Money):
            raise TypeError(f"Expected Money, got {type(other).__name__}")
        if other._currency != self._currency:
            raise ValueError(
                f"Currency mismatch: {self._currency} vs {other._currency}"
            )

    # -- arithmetic ------------------------------------------------------
    def __add__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self._minor + other._minor, self._currency)

    def __sub__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self._minor - other._minor, self._currency)

    def __mul__(self, qty: int) -> "Money":
        if not isinstance(qty, int):
            raise TypeError("Money can only be multiplied by an int quantity")
        return Money(self._minor * qty, self._currency)

    __rmul__ = __mul__

    def __neg__(self) -> "Money":
        return Money(-self._minor, self._currency)

    def scale(self, rate: Number) -> "Money":
        """Multiply by a fractional rate (e.g. a tax rate) and round.

        Unlike :meth:`__mul__`, which is for whole quantities, this is for
        applying a percentage or fractional factor and always rounds to the
        nearest minor unit.
        """
        value = Decimal(self._minor) * Decimal(str(rate))
        return Money(round_half_up(value), self._currency)

    def allocate(self, ratios: Iterable[int]) -> List["Money"]:
        """Split this amount across buckets proportional to *ratios*.

        The returned amounts always sum exactly to the original; any rounding
        remainder is distributed one minor unit at a time to the earliest
        buckets. This is the standard way to split a discount or a shipping fee
        across order lines without losing or inventing a cent.
        """
        ratios = list(ratios)
        total_ratio = sum(ratios)
        if total_ratio <= 0:
            raise ValueError("allocate requires at least one positive ratio")
        remainder = self._minor
        results: List[int] = []
        for ratio in ratios:
            share = self._minor * ratio // total_ratio
            results.append(share)
            remainder -= share
        # Hand out the leftover minor units, largest-ratio buckets first would
        # be fairer, but earliest-first keeps allocation deterministic.
        i = 0
        while remainder > 0:
            results[i] += 1
            remainder -= 1
            i = (i + 1) % len(results)
        return [Money(m, self._currency) for m in results]

    # -- comparisons -----------------------------------------------------
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        return self._minor == other._minor and self._currency == other._currency

    def __lt__(self, other: "Money") -> bool:
        self._check(other)
        return self._minor < other._minor

    def __le__(self, other: "Money") -> bool:
        self._check(other)
        return self._minor <= other._minor

    def __gt__(self, other: "Money") -> bool:
        self._check(other)
        return self._minor > other._minor

    def __ge__(self, other: "Money") -> bool:
        self._check(other)
        return self._minor >= other._minor

    def __hash__(self) -> int:
        return hash((self._minor, self._currency))

    # -- formatting ------------------------------------------------------
    def format(self) -> str:
        symbol = _SYMBOLS.get(self._currency, "")
        places = 0 if minor_units(self._currency) == 1 else 2
        amount = f"{self.major:.{places}f}"
        return f"{symbol}{amount}"

    def __str__(self) -> str:
        return f"{self.format()} {self._currency}"

    def __repr__(self) -> str:
        return f"Money({self._minor!r}, {self._currency!r})"
