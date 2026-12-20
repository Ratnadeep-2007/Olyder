# SecondLook — Invoice CSV demo

**SecondLook tests the work. Olyder runs the checks.**

This is a small demo of what SecondLook sells.

- A client needs a CSV file with two invoices.
- SecondLook writes down what “correct” means before any fix.
- Olyder runs the checks and saves the proof.

## What “correct” means here

- The CSV columns are `invoice_id` and `amount_paise`, in that order.
- Each invoice appears once, in the order it was given.
- The amounts stay the same. The two sample amounts add up to 32500 paise.

The rules live in [olyder.json](olyder.json). The check IDs are `csv-headers`, `csv-rows`, and `csv-total`. They do not change between the first run and the retest.

## What happened

- **First run:** the file had the right columns, but it dropped the second invoice. The total was wrong. Olyder marked the run as failed.
- **Fix:** the exporter was changed to write every invoice it gets.
- **Retest:** the same three checks ran again. All three passed. The total was 32500 paise.

So the client does not have to trust a promise. The client sees the failed run, the fix, and the passing retest.

## Files

| File | What it is |
| --- | --- |
| [invoice_csv.py](invoice_csv.py) | The exporter under test |
| [test_invoice_csv.py](test_invoice_csv.py) | The three checks |
| [olyder.json](olyder.json) | The agreed rules and check IDs |

## Run it yourself

```powershell
python -m unittest -v test_invoice_csv
olyder verify --allow-exec
```

Run these commands from this folder. Review the checks in `olyder.json` before you allow execution.

*SecondLook sample. Powered by Olyder. This demo uses sample data only.*
