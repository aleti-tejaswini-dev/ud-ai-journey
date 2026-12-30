"""A small, file-backed expense tracker.

The module exposes a reusable ``ExpenseStore`` as well as a command-line
interface.  Amounts are stored as decimal strings so that totals do not lose
money to binary floating-point rounding.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
import tempfile
from typing import Iterable


DATE_FORMAT = "%Y-%m-%d"


class ExpenseError(ValueError):
    """Raised when an expense or a filter is invalid."""


def parse_date(value: str) -> str:
    """Validate and return an ISO date."""
    try:
        parsed = datetime.strptime(value, DATE_FORMAT).date()
    except (TypeError, ValueError) as exc:
        raise ExpenseError("date must be in YYYY-MM-DD format") from exc
    return parsed.isoformat()


def parse_month(value: str | None) -> str | None:
    """Validate an optional YYYY-MM month filter."""
    if value is None:
        return None
    if not isinstance(value, str) or len(value) != 7 or value[4] != "-":
        raise ExpenseError("month must be in YYYY-MM format")
    try:
        parsed = datetime.strptime(value, "%Y-%m")
    except (TypeError, ValueError) as exc:
        raise ExpenseError("month must be in YYYY-MM format") from exc
    return parsed.strftime("%Y-%m")


def parse_amount(value: str) -> Decimal:
    """Parse a positive amount with no more than two decimal places."""
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError) as exc:
        raise ExpenseError("amount must be a positive number") from exc
    if not amount.is_finite() or amount <= 0:
        raise ExpenseError("amount must be a positive number")
    if amount.as_tuple().exponent < -2:
        raise ExpenseError("amount can have at most two decimal places")
    if amount > Decimal("9999999999999999.99"):
        raise ExpenseError("amount is too large")
    try:
        return amount.quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ExpenseError("amount is too large") from exc


def require_text(value: str, field: str) -> str:
    """Trim and validate a required text field."""
    if not isinstance(value, str):
        raise ExpenseError(f"{field} must be text")
    cleaned = value.strip()
    if not cleaned:
        raise ExpenseError(f"{field} cannot be empty")
    if len(cleaned) > 120:
        raise ExpenseError(f"{field} must be 120 characters or fewer")
    return cleaned


@dataclass(frozen=True)
class Expense:
    """One expense record."""

    date: str
    category: str
    description: str
    amount: Decimal

    def __post_init__(self) -> None:
        object.__setattr__(self, "date", parse_date(self.date))
        object.__setattr__(self, "category", require_text(self.category, "category"))
        object.__setattr__(
            self, "description", require_text(self.description, "description")
        )
        object.__setattr__(self, "amount", parse_amount(str(self.amount)))

    def to_dict(self) -> dict[str, str]:
        """Return a JSON-safe representation."""
        data = asdict(self)
        data["amount"] = format(self.amount, ".2f")
        return data

    @classmethod
    def from_dict(cls, data: object) -> "Expense":
        if not isinstance(data, dict):
            raise ExpenseError("expense records must be JSON objects")
        required = ("date", "category", "description", "amount")
        missing = [name for name in required if name not in data]
        if missing:
            raise ExpenseError(f"expense is missing: {', '.join(missing)}")
        for field in required:
            if not isinstance(data[field], str):
                raise ExpenseError(f"{field} must be text")
        return cls(
            date=data["date"],
            category=data["category"],
            description=data["description"],
            amount=data["amount"],
        )


class ExpenseStore:
    """Read and write expenses in a JSON file."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> list[Expense]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExpenseError(f"could not read {self.path}: {exc}") from exc
        if not isinstance(raw, list):
            raise ExpenseError("expense file must contain a JSON list")
        try:
            return [Expense.from_dict(item) for item in raw]
        except ExpenseError as exc:
            raise ExpenseError(f"invalid expense file: {exc}") from exc

    def save(self, expenses: Iterable[Expense]) -> None:
        payload = [expense.to_dict() for expense in expenses]
        temporary_path: Path | None = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                json.dump(payload, temporary_file, indent=2)
                temporary_file.write("\n")
            temporary_path.replace(self.path)
        except OSError as exc:
            raise ExpenseError(f"could not write {self.path}: {exc}") from exc
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def add(self, expense: Expense) -> None:
        expenses = self.load()
        expenses.append(expense)
        self.save(expenses)

    def find(self, category: str | None = None, month: str | None = None) -> list[Expense]:
        category_filter = require_text(category, "category") if category is not None else None
        month_filter = parse_month(month)
        matches = self.load()
        if category_filter is not None:
            matches = [item for item in matches if item.category.lower() == category_filter.lower()]
        if month_filter:
            matches = [item for item in matches if item.date.startswith(month_filter)]
        return sorted(matches, key=lambda item: (item.date, item.category.lower()))

    def total(self, category: str | None = None, month: str | None = None) -> Decimal:
        total_cents = sum(int(item.amount * 100) for item in self.find(category, month))
        dollars, cents = divmod(total_cents, 100)
        return Decimal(f"{dollars}.{cents:02d}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Track expenses by category and month.")
    parser.add_argument("--file", default="expenses.json", help="JSON data file")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="add one expense")
    add.add_argument("--date", required=True, help="date in YYYY-MM-DD format")
    add.add_argument("--category", required=True)
    add.add_argument("--description", required=True)
    add.add_argument("--amount", required=True, help="positive amount, up to 2 decimals")

    list_cmd = commands.add_parser("list", help="list matching expenses")
    list_cmd.add_argument("--category")
    list_cmd.add_argument("--month", help="month in YYYY-MM format")

    total = commands.add_parser("total", help="show a matching total")
    total.add_argument("--category")
    total.add_argument("--month", help="month in YYYY-MM format")
    return parser


def run(args: argparse.Namespace) -> int:
    store = ExpenseStore(args.file)
    if args.command == "add":
        expense = Expense(args.date, args.category, args.description, args.amount)
        store.add(expense)
        print(f"Added {expense.description}: {expense.amount:.2f}")
        return 0
    if args.command == "list":
        for expense in store.find(args.category, args.month):
            print(f"{expense.date} | {expense.category} | {expense.description} | {expense.amount:.2f}")
        return 0
    if args.command == "total":
        print(f"{store.total(args.category, args.month):.2f}")
        return 0
    raise ExpenseError("choose add, list or total")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        return run(parser.parse_args(argv))
    except ExpenseError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
