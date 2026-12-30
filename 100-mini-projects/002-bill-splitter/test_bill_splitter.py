import contextlib
import io
import unittest
from decimal import Decimal

from bill_splitter import BillError, BillSplit, Participant, cents_to_decimal, main, parse_people


class ParsingTests(unittest.TestCase):
    def test_people_support_uneven_weights(self) -> None:
        people = parse_people(" Alice=2, Bob=1, Carol=1 ")
        self.assertEqual([(person.name, person.weight) for person in people], [
            ("Alice", 2),
            ("Bob", 1),
            ("Carol", 1),
        ])

    def test_empty_people_is_rejected(self) -> None:
        with self.assertRaisesRegex(BillError, "at least two"):
            parse_people("")

    def test_bad_weight_is_rejected(self) -> None:
        with self.assertRaisesRegex(BillError, "whole number"):
            parse_people("Alice=heavy,Bob=1")

    def test_duplicate_names_are_rejected_case_insensitively(self) -> None:
        with self.assertRaisesRegex(BillError, "duplicate"):
            parse_people("Alice=1,alice=2")


class BillSplitTests(unittest.TestCase):
    def test_tip_and_uneven_shares_sum_to_the_total(self) -> None:
        bill = BillSplit.from_inputs("100.00", "18", "Alice=2,Bob=1,Carol=1")

        self.assertEqual(bill.tip_cents, 1800)
        self.assertEqual(bill.total_cents, 11800)
        self.assertEqual(
            [(person.name, amount) for person, amount in bill.shares()],
            [("Alice", Decimal("59.00")), ("Bob", Decimal("29.50")), ("Carol", Decimal("29.50"))],
        )

    def test_remainder_cent_is_awarded_deterministically(self) -> None:
        bill = BillSplit.from_inputs("10.00", "0", "A=1,B=1,C=1")

        self.assertEqual(bill.shares_cents(), ((Participant("A", 1), 334), (Participant("B", 1), 333), (Participant("C", 1), 333)))
        self.assertEqual(sum(amount for _, amount in bill.shares_cents()), bill.total_cents)

    def test_remainder_cent_goes_to_largest_fractional_remainder(self) -> None:
        bill = BillSplit.from_inputs("1.00", "0", "A=1,B=2")

        self.assertEqual(bill.shares_cents(), ((Participant("A", 1), 33), (Participant("B", 2), 67)))

    def test_zero_amount_is_rejected(self) -> None:
        with self.assertRaisesRegex(BillError, "positive"):
            BillSplit.from_inputs("0", "10", "Alice=1,Bob=1")

    def test_negative_tip_is_rejected(self) -> None:
        with self.assertRaisesRegex(BillError, "non-negative"):
            BillSplit.from_inputs("20.00", "-5", "Alice=1,Bob=1")

    def test_more_than_two_decimal_places_is_rejected(self) -> None:
        with self.assertRaisesRegex(BillError, "two decimal places"):
            BillSplit.from_inputs("20.001", "0", "Alice=1,Bob=1")

    def test_large_tip_rounds_to_the_nearest_cent(self) -> None:
        bill = BillSplit.from_inputs("10.00", "12.5", "Alice=1,Bob=1")
        self.assertEqual(cents_to_decimal(bill.tip_cents), Decimal("1.25"))

    def test_absurd_amount_returns_a_readable_cli_error(self) -> None:
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            result = main(["--amount", "1e999999", "--people", "A=1,B=1"])

        self.assertEqual(result, 2)
        self.assertIn("amount is too large", errors.getvalue())


class CommandLineTests(unittest.TestCase):
    def test_cli_prints_a_readable_breakdown(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = main(["--amount", "100", "--tip", "18", "--people", "Alice=2,Bob=1"])

        self.assertEqual(result, 0)
        self.assertIn("Total: 118.00", output.getvalue())
        self.assertIn("Alice: 78.67 (weight 2)", output.getvalue())
        self.assertIn("Bob: 39.33 (weight 1)", output.getvalue())


if __name__ == "__main__":
    unittest.main()
