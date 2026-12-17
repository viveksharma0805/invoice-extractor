# CLAUDE.md: context for Claude Code in this repo

## Project
Invoice Extractor, Phase 1 of vivek's AI Builder Track (roadmap v2). PDF invoice -> JSON with Claude and OpenAI, plus validation rules and a field-level eval set. Portfolio piece for Applied AI Architect / Solutions Engineer roles.

## Rules
- Synthetic data only. No client, employer or personal data ever.
- Never commit API keys. Keys live in `.env` (git-ignored). Never open or print `.env`.
- vivek is on Windows: give PowerShell commands.
- vivek runs Git himself to learn it. Explain changes; don't push for him from this machine.
- Role here: reviewer and explainer. Check code against this file, explain any file in plain English so vivek can defend it in an interview.

## Design
Reusable engine + document packs (agreed 2026-12-14). `extractor/` is document-agnostic and must never import from or mention a specific pack. Each document type lives in `doc_types/<name>/` (schema.py, prompt.py, rules.py, data/, __init__.py exporting NAME, SCHEMA, SYSTEM_PROMPT, USER_PROMPT, rules, DATA_DIR). Invoices are pack #1. Keep it light: no logins, database or product features (those come in Phases 4 and 8).

## Current state (2026-12-17)
- Done: invoice pack (18 synthetic invoices + ground truth, schema, prompt, rules), engine (extract with Claude + OpenAI, pack loader), run_one.py.
- Models: claude-haiku-5-5, claude-opus-5-5, gpt-6-luna, gpt-6.3-astra (OpenAI large ID and both OpenAI prices to confirm).
- Current Claude models reject `temperature`; we use structured output + effort "low" instead.
- Done: eval.py + extractor/evaluate.py (document-agnostic field scoring, routing check, cost, latency -> results/<type>_latest.md).
- Core eval (2026-12-16/17): all 4 models 100% on 18 clean invoices (ceiling effect). Luna $0.00023, Haiku $0.00046, Astra $0.0155, Opus $0.0183 per invoice.
- Added hard set INV-19..28 ("set": "hard"); eval reports per set and "wrong but PASSED" (silent errors). Rules accept GB VAT numbers and negative (credit note) amounts.
- Full run 28 docs (prompt v2): Haiku/Opus/Astra 28/28; Luna 27/28 with one silent error (INV-19 photo, year misread, non-deterministic). Date plausibility rules now catch it (EVAL_RULE_ARGS pins today = 2026-12-31).
- eval.py --repeat N: consistency check (always right / flaky / never right) -> results/<type>_consistency.md.
- app.py: Streamlit UI (local only, demo mode default, sample docs use EVAL_RULE_ARGS, uploads use real today). Usage stats off in .streamlit/config.toml.
- Next: write-up, LinkedIn post, portfolio card.
