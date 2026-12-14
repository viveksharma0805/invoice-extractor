# Invoice Extractor

Turn a PDF invoice into validated JSON (supplier, number, dates, line items, VAT, total) with **Claude** or **OpenAI**, and measure which model is good enough at what cost.

Part of my AI Builder Track, Phase 1. All invoices are synthetic: no client data.

## Why

Accounts payable teams re-key invoice data by hand, and template tools break when a new supplier layout arrives. An LLM reads any layout, but it can return a confident wrong number. This project pairs extraction with **validation rules** and an **eval set**, so every design choice comes with a number behind it.

## How it works

```
PDF ─► LLM (structured output: must fit the schema) ─► JSON ─► validation rules ─► PASS / send to human
```

| File | What it does |
|---|---|
| `extractor/schema.py` | The fields we want (Pydantic). Sent to the API as a JSON schema, and used again to parse the reply |
| `extractor/prompt.py` | System prompt (rules) and user prompt (task) |
| `extractor/models.py` | The 4 models compared and their prices |
| `extractor/extract.py` | Sends the PDF to Claude or OpenAI and records tokens, cost and time |
| `extractor/validate.py` | Business rules: required fields, lines add up, subtotal + VAT = total |
| `run_one.py` | Try one invoice from the command line |
| `data/` | 18 synthetic invoices with correct answers (see `data/README.md`) |

## Run it (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        # then paste your API keys into .env

python run_one.py data/invoices/INV-10.pdf --fake                 # free: checks the validation rules only
python run_one.py data/invoices/INV-07.pdf --model claude-small   # real call, prints cost and time
```

## Results

_Coming next: eval script and model comparison table (accuracy, cost per invoice, latency)._

## Status

- [x] Synthetic eval set (18 invoices, 3 layouts, 5 edge cases)
- [x] Extractor (Claude + OpenAI) with structured output
- [x] Validation rules
- [ ] Eval script + model comparison
- [ ] Streamlit UI
- [ ] Write-up
