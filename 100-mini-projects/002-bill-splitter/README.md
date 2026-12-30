# Bill Splitter

`bill_splitter.py` divides a bill among two or more people using relative
weights. It calculates a percentage tip first, then allocates every cent so
the printed shares always add up to the final total.

## Run it

```bash
cd 100-mini-projects/002-bill-splitter
python3 bill_splitter.py --amount 100.00 --tip 18 --people Alice=2,Bob=1,Carol=1
```

Example output:

```text
Subtotal: 100.00
Tip (18.00%): 18.00
Total: 118.00
Alice: 59.00 (weight 2)
Bob: 29.50 (weight 1)
Carol: 29.50 (weight 1)
```

Use a larger weight for someone who should pay a larger share. Amounts and tips
accept at most two decimal places. Invalid amounts, tips and participant lists
produce a readable error instead of a traceback.

## Test it

```bash
python3 -m unittest -v
```
