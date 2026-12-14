# CLAUDE.md: context for Claude Code in this repo

## Project
Invoice Extractor, Phase 1 of vivek's AI Builder Track (roadmap v2). PDF invoice -> JSON with Claude and OpenAI, plus validation rules and a field-level eval set. Portfolio piece for Applied AI Architect / Solutions Engineer roles.

## Rules
- Synthetic data only. No client, employer or personal data ever.
- Never commit API keys. Keys live in `.env` (git-ignored). Never open or print `.env`.
- vivek is on Windows: give PowerShell commands.
- vivek runs Git himself to learn it. Explain changes; don't push for him from this machine.
- Role here: reviewer and explainer. Check code against this file, explain any file in plain English so vivek can defend it in an interview.

## Current state (2026-12-14)
- Done: data set (18 invoices + ground truth), schema, prompt, extract (Claude + OpenAI), validation, run_one.py.
- Models: claude-haiku-5-5, claude-opus-5-5, gpt-6-luna, gpt-6.3-astra (OpenAI large ID and both OpenAI prices to confirm).
- Current Claude models reject `temperature`; we use structured output + effort "low" instead.
- Next: eval.py (field-level accuracy per model, cost, latency -> results table), then Streamlit UI.
