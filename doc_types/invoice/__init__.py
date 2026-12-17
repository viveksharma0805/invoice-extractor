"""Invoice pack: supplier invoices -> JSON. Pack #1 for the engine."""
from datetime import date
from pathlib import Path

from .prompt import SYSTEM_PROMPT, USER_PROMPT
from .rules import rules
from .schema import Invoice as SCHEMA

NAME = "invoice"
DATA_DIR = Path(__file__).parent / "data"

# The eval pretends "today" is this date, so date rules give the same verdicts
# next year as today (the test invoices are all dated Sep-Dec 2026).
EVAL_RULE_ARGS = {"today": date(2026, 12, 31)}
