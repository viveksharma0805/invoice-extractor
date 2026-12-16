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

**Invoice pack** (`doc_types/invoice/`)

| File | What it does |
|---|---|
| `schema.py` | The invoice fields (Pydantic) |
| `prompt.py` | Rules for the model: copy exactly, never invent, null if missing |
| `rules.py` | Required fields, lines add up, subtotal + VAT = total, VAT plausible |
| `data/` | 18 synthetic invoices with correct answers (see `data/README.md`) |

`run_one.py` tries one document from the command line.

## Run it (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        # then paste your API keys into .env

python run_one.py INV-10 --fake                 # free: checks the validation rules only
python run_one.py INV-07 --model claude-small   # real call, prints cost and time
python run_one.py C:\path\to\other.pdf          # any PDF, invoice pack by default
```

## Add a new document type

1. Copy `doc_types/invoice` to `doc_types/<new_type>`.
2. Edit `schema.py` (fields), `prompt.py` (rules for the model) and `rules.py` (business checks).
3. Put test PDFs and their correct answers in `data/`.
4. Run the same commands with `--type <new_type>`. No engine code changes.

## Results

_Coming next: eval script and model comparison table (accuracy, cost per invoice, latency)._

## Status

- [x] Synthetic eval set (18 invoices, 3 layouts, 5 edge cases)
- [x] Extractor (Claude + OpenAI) with structured output
- [x] Validation rules
- [x] Reusable engine: document types as plug-in packs
- [ ] Eval script + model comparison
- [ ] Streamlit UI
- [ ] Write-up
