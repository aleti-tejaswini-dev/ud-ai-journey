"""Split a bill among people using weighted shares and a tip percentage."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


class BillError(ValueError):
    """Raised when bill or participant input is invalid."""


MAX_CENTS = 10**15
MAX_AMOUNT = Decimal("10000000000000.00")
MAX_TIP_PERCENT = Decimal("1000")


def cents_to_decimal(cents: int) -> Decimal:
    """Convert integer cents to a two-decimal Decimal without rounding."""
    dollars, remainder = divmod(cents, 100)
    return Decimal(f"{dollars}.{remainder:02d}")


def parse_money(value: str, field: str, *, allow_zero: bool = False) -> int:
    """Parse a currency value into cents."""
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise BillError(f"{field} must be a valid amount") from exc
    if not amount.is_finite():
        raise BillError(f"{field} must be a valid amount")
    if amount < 0 or (amount == 0 and not allow_zero):
        requirement = "non-negative" if allow_zero else "positive"
        raise BillError(f"{field} must be {requirement}")
    if amount.as_tuple().exponent < -2:
        raise BillError(f"{field} can have at most two decimal places")
    if amount > MAX_AMOUNT:
        raise BillError(f"{field} is too large")
    cents = int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))
    return cents


def parse_tip(value: str) -> Decimal:
    """Parse a non-negative percentage with at most two decimal places."""
    try:
        tip = Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise BillError("tip must be a non-negative percentage") from exc
    if not tip.is_finite() or tip < 0:
        raise BillError("tip must be a non-negative percentage")
    if tip > MAX_TIP_PERCENT:
        raise BillError("tip must be between 0 and 1000 percent")
    if tip.as_tuple().exponent < -2:
        raise BillError("tip can have at most two decimal places")
    return tip


def parse_name(value: str) -> str:
    """Normalize and validate one participant name."""
    if not isinstance(value, str):
        raise BillError("participant names must be text")
    name = value.strip()
    if not name:
        raise BillError("participant names cannot be empty")
    if len(name) > 60:
        raise BillError("participant names must be 60 characters or fewer")
    return name


@dataclass(frozen=True)
class Participant:
    """A person and their relative share weight."""

    name: str
    weight: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", parse_name(self.name))
        if isinstance(self.weight, bool) or not isinstance(self.weight, int):
            raise BillError("participant weight must be a whole number")
        if self.weight <= 0:
            raise BillError("participant weight must be positive")


def parse_people(value: str) -> tuple[Participant, ...]:
    """Parse ``Name=weight`` entries separated by commas."""
    if not isinstance(value, str) or not value.strip():
        raise BillError("people must contain at least two Name=weight entries")
    participants: list[Participant] = []
    seen: set[str] = set()
    for entry in value.split(","):
        if "=" not in entry:
            raise BillError("each participant must use Name=weight")
        name_text, weight_text = entry.split("=", 1)
        name = parse_name(name_text)
        key = name.casefold()
        if key in seen:
            raise BillError(f"duplicate participant: {name}")
        try:
            weight = int(weight_text.strip())
        except (TypeError, ValueError) as exc:
            raise BillError(f"weight for {name} must be a whole number") from exc
        participants.append(Participant(name, weight))
        seen.add(key)
    if len(participants) < 2:
        raise BillError("people must contain at least two participants")
    return tuple(participants)


@dataclass(frozen=True)
class BillSplit:
    """A bill with its calculated tip and weighted allocations."""

    subtotal_cents: int
    tip_percent: Decimal
    participants: tuple[Participant, ...]

    @classmethod
    def from_inputs(cls, amount: str, tip: str, people: str) -> "BillSplit":
        return cls(parse_money(amount, "amount"), parse_tip(tip), parse_people(people))

    @property
    def tip_cents(self) -> int:
        tip = Decimal(self.subtotal_cents) * self.tip_percent / Decimal("100")
        return int(tip.to_integral_value(rounding=ROUND_HALF_UP))

    @property
    def total_cents(self) -> int:
        return self.subtotal_cents + self.tip_cents

    def shares_cents(self) -> tuple[tuple[Participant, int], ...]:
        """Allocate cents by largest remainder, breaking ties by input order."""
        total_weight = sum(person.weight for person in self.participants)
        numerators = [self.total_cents * person.weight for person in self.participants]
        allocations = [numerator // total_weight for numerator in numerators]
        remainders = [numerator % total_weight for numerator in numerators]
        remaining = self.total_cents - sum(allocations)
        largest_remainder_order = sorted(
            range(len(self.participants)),
            key=lambda index: (-remainders[index], index),
        )
        for index in largest_remainder_order[:remaining]:
            allocations[index] += 1
        return tuple(zip(self.participants, allocations))

    def shares(self) -> tuple[tuple[Participant, Decimal], ...]:
        return tuple(
            (person, cents_to_decimal(cents)) for person, cents in self.shares_cents()
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Split a bill by weighted shares.")
    parser.add_argument("--amount", required=True, help="bill subtotal, for example 120.00")
    parser.add_argument("--tip", default="0", help="tip percentage, for example 18")
    parser.add_argument(
        "--people",
        required=True,
        help="comma-separated weighted shares, for example Alice=2,Bob=1",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        bill = BillSplit.from_inputs(args.amount, args.tip, args.people)
        print(f"Subtotal: {cents_to_decimal(bill.subtotal_cents):.2f}")
        print(f"Tip ({bill.tip_percent:.2f}%): {cents_to_decimal(bill.tip_cents):.2f}")
        print(f"Total: {cents_to_decimal(bill.total_cents):.2f}")
        for person, amount in bill.shares():
            print(f"{person.name}: {amount:.2f} (weight {person.weight})")
        return 0
    except BillError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
