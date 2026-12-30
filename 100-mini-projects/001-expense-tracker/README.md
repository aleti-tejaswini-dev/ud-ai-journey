# Expense Tracker

`expense_tracker.py` is a standard-library command-line tool for adding,
listing and totaling expenses by category and month. Data is kept in a small
JSON file, and amounts are calculated with `Decimal` for predictable currency
totals.

## Run it

```bash
cd 100-mini-projects/001-expense-tracker
python3 expense_tracker.py --file expenses.json add \
  --date 2026-03-04 --category Food --description Lunch --amount 12.50
python3 expense_tracker.py --file expenses.json list --month 2026-03
python3 expense_tracker.py --file expenses.json total --category Food
```

If the data file does not exist, it starts empty. Invalid dates, months,
amounts and blank text produce a readable error instead of a traceback.

## Test it

```bash
python3 -m unittest -v
```

Example output:

```text
Added Lunch: 12.50
2026-03-04 | Food | Lunch | 12.50
12.50
```
