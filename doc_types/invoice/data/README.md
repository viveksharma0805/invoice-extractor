# Eval data: 18 synthetic invoices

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
