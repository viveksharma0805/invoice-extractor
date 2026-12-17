# Write-up: LLM invoice extraction with an eval and a safety net

**User and problem.** Accounts payable teams key invoice data in by hand, or maintain template tools that break when a supplier changes layout. An LLM can read any layout, but it can also return a confident wrong number, and in finance a wrong number that looks right is worse than no number.

**What I built.** A small reusable engine: PDF in, validated JSON out, with Claude or OpenAI. Invoices are the first "document pack" (schema, prompt, business rules, test set), so a new document type is a new folder, not a new project. Every result goes through rules (lines add up, subtotal + VAT = total, valid VAT number, believable dates). A pass goes straight through; a fail goes to a person. A small Streamlit page shows it working.
**What I deliberately didn't build:** logins, a database, a review queue or hosting. Those come later, once the core is proven.

**How I measured it.** 28 synthetic invoices with correct answers: 18 clean, and 10 hard ones (phone photo, two pages, credit note, a "balance due" figure next to the real total, a UK "tax point" date, faint 6pt text, EU number formats). Each was scored field by field, then the same hard set was run 5 times per model to check consistency. The key metric is **wrong but PASSED**: errors the rules didn't catch.

| Model | Fully correct (28) | Wrong but PASSED | Cost per invoice |
|---|---|---|---|
| Claude Haiku 5.5 | 28/28, and 50/50 on 5 repeat runs of the hard set | 0 | $0.0005 |
| GPT-6 Luna | 27/28, unstable on the photo | 1 before the date rule | $0.0003 |
| GPT-6.3 Astra | 28/28 | 0 | $0.017 |
| Claude Opus 5.5 | 28/28 | 0 | $0.020 |

**Key trade-offs.** On this task the large models added about 35-40x the cost and no accuracy. The cheapest model was cheaper per call, but it misread the year on the photo in 3 of 5 runs. The rules caught it, but every catch is a person's time, which costs far more than the $0.0003 saved. **Pick: Haiku 5.5**, about 3 s per invoice. Latency was similar across all four.

**Risks and guardrails.** The rules are the guardrail in production, because a live invoice has no answer key. Two misses shaped them. The OpenAI models left the date empty when it was labelled "Tax point", so I changed the prompt. A misread year passed the maths, so I added date plausibility checks. One thing remains open: a wrong description text with correct numbers can't be caught by maths, so a field-level review sample is still needed. Synthetic data only, keys in `.env`, and the app runs locally.

**What I'd do next.** Add a review queue and confidence-based routing, more packs (receipts, purchase orders), a bigger and real-world-like test set, and run the eval as a gate before every prompt or model change. To scale: batch API for cost, and per-supplier stats to spot drift.
