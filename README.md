# Invoice Extractor: a reusable document extraction engine

Turn a PDF into validated JSON with **Claude** or **OpenAI**, and measure which model is good enough at what cost.
Invoices are the first **document pack**. The engine itself knows nothing about invoices, so a new document type (receipts, purchase orders, claim forms, lease agreements) is a new folder, not a new project.

Part of my AI Builder Track, Phase 1. All documents are synthetic: no client data. **Half-page write-up: [WRITEUP.md](WRITEUP.md).**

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

## Web page (Streamlit)

```powershell
pip install -r requirements.txt
streamlit run app.py
```

It opens in your browser on your own machine. Pick a test document or upload a PDF, choose a model, and press Extract. You see the JSON, every validation check, and the decision: PASS (straight through) or FAIL (human review). **Demo mode** (on by default) uses the known correct answers, so it costs nothing.

![App showing INV-10 sent to human review](docs/app-screenshot.png)

## Add a new document type

1. Copy `doc_types/invoice` to `doc_types/<new_type>`.
2. Edit `schema.py` (fields), `prompt.py` (rules for the model) and `rules.py` (business checks).
3. Put test PDFs and their correct answers in `data/`.
4. Run the same commands with `--type <new_type>`. No engine code changes.

## Results

`python eval.py` writes the table to `results/invoice_latest.md` and every detail to `results/runs/`. `python eval.py --repeat N` runs each invoice N times and writes `results/invoice_consistency.md`.

The key number is **wrong but PASSED**: invoices with a wrong value that validation still let through. Those are the errors nobody would notice in production.

How it scores: text matches ignoring capitals and spacing, numbers within 1 cent, a missing value is only right if the answer is also missing, and line items must all match in order. "Routed correctly" means validation sent the invoice to PASS or human review as it should (INV-10 and INV-17 must FAIL).

**Full run, 28 invoices (18 core + 10 hard), 2026-12-17, prompt v2** (full table with speed: `results/invoice_latest.md`):

| Model | Fully correct | Wrong but PASSED | Cost per invoice |
|---|---|---|---|
| Claude Haiku 5.5 (small) | 28/28 | 0 | $0.00052 |
| GPT-6 Luna (small) | 27/28 | 1 (INV-19) | $0.00025 |
| GPT-6.3 Astra (large) | 28/28 | 0 | $0.01692 |
| Claude Opus 5.5 (large) | 28/28 | 0 | $0.01962 |

What the misses taught me:

1. **"Tax point" (INV-23, UK invoice).** In the first run both OpenAI models returned no invoice date because the label said "Tax point". Validation caught it (required field), so it went to human review, not into the system. Prompt v2 lists the other labels an invoice date can have, and both models now get it right.
2. **A misread year on a phone photo (INV-19).** Luna read 2025 instead of 2026 for both dates. The maths still added up, so validation passed it: a silent error. The same model got the same invoice right in an earlier run, so the problem is not consistent. I added date plausibility rules (an invoice date older than a year, or payment terms over 120 days, goes to review), and that exact miss now FAILs. `python eval.py --repeat 5` measures how often each model gets each invoice right.

**Conclusion:** on clean invoices every model is 100% and the large models cost about 40x more for nothing. On hard invoices the small Claude model matched the large ones, at about 1/35 of the cost. Pick: **Claude Haiku 5.5**, with the validation rules as the safety net and human review for anything that fails them.

## Status

- [x] Synthetic eval set (18 invoices, 3 layouts, 5 edge cases)
- [x] Extractor (Claude + OpenAI) with structured output
- [x] Validation rules
- [x] Reusable engine: document types as plug-in packs
- [x] Eval script
- [x] Model comparison on the core set
- [x] Hard test set (10 invoices)
- [x] Full run on all 28 + explain every miss
- [x] Date plausibility rules + consistency check (`--repeat`)
- [x] Streamlit UI
- [x] Write-up ([WRITEUP.md](WRITEUP.md))
