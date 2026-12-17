# Eval data: 28 synthetic invoices (18 core + 10 hard)

All suppliers, VAT numbers, IBANs and amounts are made up. No client data.

| Folder | What it holds |
|---|---|
| `invoices/` | The PDFs the extractor reads |
| `ground_truth/` | The correct answer for each PDF (what is printed on it) |
| `generate_invoices.py` | Script that creates both. Fixed seed, so re-running gives the same answers. Needs `pip install reportlab pypdfium2` (only this script uses them) |

## What's in the set and why

| Layout | Invoices | Tests |
|---|---|---|
| Classic (labelled fields, table) | 01–06, 18 | The easy case |
| Modern (dark banner, "Net / Amount due") | 07–12 | Different labels and date format ("09 November 2026") |
| Messy (plain text, per-line VAT %) | 13–17 | "Bill Ref", dates like 30.09.26, mixed VAT rates |

Edge cases:
- **06, 12 scanned**: image only, no text layer. Plain text extraction returns nothing, so the model must read the image.
- **10 arithmetic error**: printed total is €10 too high. Extraction should copy it faithfully; **validation** should flag it.
- **16 zero-rated**: VAT is 0.
- **17 missing VAT number**: a required field is absent. The model should return `null`, not invent one.
- **18 long**: 14 line items.

`expected_validation` in each ground-truth file says whether a correct validator should pass or fail that invoice.

## Hard set (INV-19 to INV-28), added 2026-12-17

All four models scored 100% on the core 18, so the test was too easy to tell them apart (a ceiling effect). These 10 are built to find where models differ. Each ground-truth file has `"set": "hard"` and a `what_makes_it_hard` note.

| Invoice | What makes it hard |
|---|---|
| 19 | Phone photo: tilted, blurred, grainy, uneven light |
| 20 | 30 lines over 2 pages; totals only on page 2 |
| 21 | Negative discount line reduces the subtotal |
| 22 | Credit note: all amounts negative, no due date, mentions another invoice number |
| 23 | UK supplier: pounds, 20% VAT, GB VAT number |
| 24 | Distractor totals: previous balance, payment received and "balance due" differ from the invoice total |
| 25 | Ambiguous date: 03/04/2026 is 3 April (day first), not 4 March |
| 26 | Customer's VAT number printed big at the top; supplier name and VAT number only in small footer text |
| 27 | 6-point grey text, low contrast |
| 28 | European number format (1.234,56) and German labels |

The generator only creates PDFs that don't exist yet, so re-running it never changes the existing files (use `--force` to rebuild all).
