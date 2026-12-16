"""Invoice pack: supplier invoices -> JSON. Pack #1 for the engine."""
from pathlib import Path

from .prompt import SYSTEM_PROMPT, USER_PROMPT
from .rules import rules
from .schema import Invoice as SCHEMA

NAME = "invoice"
DATA_DIR = Path(__file__).parent / "data"
