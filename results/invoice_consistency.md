# invoice: consistency check (2026-12-17_1448)

Each document was extracted 5 times per model. "Flaky" means right in some runs and wrong in others.

| Model | Always right | Flaky | Never right | Wrong but PASSED (all runs) | Cost of this check |
|---|---|---|---|---|---|
| openai-small | 1/2 | 1 | 0 | 0 | $0.0041 |

## openai-small
- INV-19.pdf (flaky): run 1: right; run 2: invoice_date (expected 2026-10-06, got 2025-10-06), due_date (expected 2026-11-05, got 2025-11-05) -> caught by rules; run 3: invoice_date (expected 2026-10-06, got 2025-10-06), due_date (expected 2026-11-05, got 2025-11-05) -> caught by rules; run 4: right; run 5: invoice_date (expected 2026-10-06, got 2025-10-06), due_date (expected 2026-11-05, got 2025-11-05) -> caught by rules
