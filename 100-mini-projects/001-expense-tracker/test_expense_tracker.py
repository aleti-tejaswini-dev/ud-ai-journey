import contextlib
import io
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from expense_tracker import Expense, ExpenseError, ExpenseStore, main


class ExpenseStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_file = Path(self.temp_dir.name) / "expenses.json"
        self.store = ExpenseStore(self.data_file)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_add_list_and_total_filter_by_category_and_month(self) -> None:
        self.store.add(Expense("2026-01-03", "Food", "Lunch", "12.50"))
        self.store.add(Expense("2026-01-20", "Food", "Groceries", "31.25"))
        self.store.add(Expense("2026-02-01", "Travel", "Bus", "5.00"))

        results = self.store.find(category="food", month="2026-01")

        self.assertEqual([item.description for item in results], ["Lunch", "Groceries"])
        self.assertEqual(self.store.total(category="Food", month="2026-01"), Decimal("43.75"))
        self.assertEqual(self.store.total(category="Travel"), Decimal("5.00"))

    def test_missing_file_is_an_empty_store(self) -> None:
        self.assertEqual(self.store.load(), [])
        self.assertEqual(self.store.total(), Decimal("0.00"))

    def test_saved_amount_is_a_string(self) -> None:
        self.store.add(Expense("2026-01-03", "Food", "Lunch", "12.50"))
        saved = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual(saved[0]["amount"], "12.50")


class ValidationTests(unittest.TestCase):
    def test_bad_date_is_rejected(self) -> None:
        with self.assertRaisesRegex(ExpenseError, "YYYY-MM-DD"):
            Expense("03/01/2026", "Food", "Lunch", "12.50")

    def test_non_positive_amount_is_rejected(self) -> None:
        with self.assertRaisesRegex(ExpenseError, "positive"):
            Expense("2026-01-03", "Food", "Lunch", "0")

    def test_bad_month_filter_is_rejected(self) -> None:
        store = ExpenseStore(":memory:")
        with self.assertRaisesRegex(ExpenseError, "YYYY-MM"):
            store.find(month="January")

    def test_empty_category_is_rejected(self) -> None:
        with self.assertRaisesRegex(ExpenseError, "category"):
            Expense("2026-01-03", " ", "Lunch", "12.50")


class CommandLineTests(unittest.TestCase):
    def test_commands_add_list_and_total(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            data_file = str(Path(directory) / "expenses.json")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(
                    main(
                        [
                            "--file",
                            data_file,
                            "add",
                            "--date",
                            "2026-03-04",
                            "--category",
                            "Home",
                            "--description",
                            "Light bulb",
                            "--amount",
                            "4.99",
                        ]
                    ),
                    0,
                )
                self.assertEqual(main(["--file", data_file, "total", "--month", "2026-03"]), 0)
            self.assertIn("Added Light bulb", output.getvalue())
            self.assertTrue(output.getvalue().strip().endswith("4.99"))


if __name__ == "__main__":
    unittest.main()
