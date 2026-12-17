# Eval results: invoice

Run: 2026-12-17_1245 · 28 test documents

| Model | Field accuracy | Docs 100% correct | Wrong but PASSED | Routed correctly | Errors | Avg cost / doc | Avg time |
|---|---|---|---|---|---|---|---|
| claude-small | 100.0% | 28/28 | 0 | 28/28 | 0 | $0.00052 | 3.1 s |
| claude-large | 100.0% | 28/28 | 0 | 28/28 | 0 | $0.01962 | 3.2 s |
| openai-small | 99.3% | 27/28 | 1 | 27/28 | 0 | $0.00025 | 3.7 s |
| openai-large | 100.0% | 28/28 | 0 | 28/28 | 0 | $0.01692 | 4.8 s |

## Documents fully correct, by test set

| Model | core | hard |
|---|---|---|
| claude-small | 18/18 | 10/10 |
| claude-large | 18/18 | 10/10 |
| openai-small | 18/18 | 9/10 |
| openai-large | 18/18 | 10/10 |

## Accuracy per field

| Field | claude-small | claude-large | openai-small | openai-large |
|---|---|---|---|---|
| supplier_name | 100% | 100% | 100% | 100% |
| supplier_vat_number | 100% | 100% | 100% | 100% |
| invoice_number | 100% | 100% | 100% | 100% |
| invoice_date | 100% | 100% | 96% | 100% |
| due_date | 100% | 100% | 96% | 100% |
| currency | 100% | 100% | 100% | 100% |
| line_items | 100% | 100% | 100% | 100% |
| subtotal | 100% | 100% | 100% | 100% |
| vat_amount | 100% | 100% | 100% | 100% |
| total | 100% | 100% | 100% | 100% |

## Every miss (what to explain)

- **openai-small · INV-19.pdf · invoice_date**: expected `"2026-10-06"`, got `"2025-10-06"`
- **openai-small · INV-19.pdf · due_date**: expected `"2026-11-05"`, got `"2025-11-05"`
- **openai-small · INV-19.pdf**: ⚠️ wrong but PASSED validation (silent error)
