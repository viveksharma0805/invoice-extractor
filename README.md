# Invoice Extractor: a reusable document extraction engine

Turn a PDF into validated JSON with **Claude** or **OpenAI**, and measure which model is good enough at what cost.
Invoices are the first **document pack**. The engine itself knows nothing about invoices, so a new document type (receipts, purchase orders, claim forms, lease agreements) is a new folder, not a new project.

Part of my AI Builder Track, Phase 1. All documents are synthetic: no client data.

## Why

Accounts payable teams re-key invoice data by hand, and template tools break when a new supplier layout arrives. An LLM reads any layout, but it can return a confident wrong number. This project pairs extraction with **validation rules** and an **eval set**, so every design choice comes with a number behind it.

## How it works

```
                 ┌──────────── document pack (e.g. doc_types/invoice) ───────────┐
                 │  schema.py      prompt.py      rules.py        data/          │
                 └──────┬──────────────┬─────────────┬──────────────┬───────────┘
                        ▼              ▼             ▼              ▼
PDF ─► engine: LLM call with structured output ─► JSON ─► validation ─► PASS / human review
                                                                │
                                                     eval vs correct answers
```

**Engine** (`extractor/`, document-agnostic)

| File | What it does |
|---|---|
| `extract.py` | Sends the PDF to Claude or OpenAI with the pack's prompt and schema; records tokens, cost and time |
| `doc_type.py` | Loads a pack by name (`invoice`), the plug-in point |
| `schema_tools.py` | Turns a pack's Pydantic model into a JSON schema both APIs accept |
| `checks.py` | The shared shape of a validation result (`Check`) |
| `models.py` | The 4 models compared and their prices |
| `evaluate.py` | The eval: scores a model's output against the correct answers, field by field |

**Invoice pack** (`doc_types/invoice/`)

| File | What it does |
|---|---|
| `schema.py` | The invoice fields (Pydantic) |
| `prompt.py` | Rules for the model: copy exactly, never invent, null if missing |
| `rules.py` | Required fields, VAT number format (IE/GB), lines add up, subtotal + VAT = total, VAT plausible, invoice date within the last year, sensible payment terms |
| `data/` | 28 synthetic invoices with correct answers: 18 core + 10 hard (see `data/README.md`) |

`run_one.py` tries one document. `eval.py` runs every test document through every model and writes the results table.

## Run it (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        # then paste your API keys into .env

python run_one.py INV-10 --fake                 # free: checks the validation rules only
python run_one.py INV-07 --model claude-small   # real call, prints cost and time
python run_one.py C:\path\to\other.pdf          # any PDF, invoice pack by default

python eval.py --fake                            # free: checks the eval itself
python eval.py --models claude-small --only INV-01 INV-07   # cheap smoke test
python eval.py                                   # full run: 28 invoices x 4 models, about $1.50
python eval.py --set hard                        # only the 10 hard invoices
```

## Add a new document type

1. Copy `doc_types/invoice` to `doc_types/<new_type>`.
2. Edit `schema.py` (fields), `prompt.py` (rules for the model) and `rules.py` (business checks).
3. Put test PDFs and their correct answers in `data/`.
4. Run the same commands with `--type <new_type>`. No engine code changes.

## Results

`python eval.py` writes the table to `results/invoice_latest.md` and every detail to `results/runs/`.

The key number is **wrong but PASSED**: invoices with a wrong value that validation still let through. Those are the errors nobody would notice in production.

How it scores: text matches ignoring capitals and spacing, numbers within 1 cent, a missing value is only right if the answer is also missing, and line items must all match in order. "Routed correctly" means validation sent the invoice to PASS or human review as it should (INV-10 and INV-17 must FAIL).

**Core set (18 clean invoices), 2026-12-16/17:** all four models scored 100%.

| Model | Field accuracy | Cost per invoice |
|---|---|---|
| GPT-6 Luna (small) | 100% | $0.00023 |
| Claude Haiku 5.5 (small) | 100% | $0.00046 |
| GPT-6.3 Astra (large) | 100% | $0.0155 |
| Claude Opus 5.5 (large) | 100% | $0.0183 |

On clean invoices the large models add cost (about 40x) and no accuracy. Because every model scored 100%, the test couldn't separate them, so I added 10 hard invoices (photo, multi-page, credit note, distractor totals, ambiguous dates and more). _Full 28-invoice results: coming next._

## Status

- [x] Synthetic eval set (18 invoices, 3 layouts, 5 edge cases)
- [x] Extractor (Claude + OpenAI) with structured output
- [x] Validation rules
- [x] Reusable engine: document types as plug-in packs
- [x] Eval script
- [x] Model comparison on the core set
- [x] Hard test set (10 invoices)
- [ ] Full run on all 28 + explain every miss
- [ ] Streamlit UI
- [ ] Write-up
