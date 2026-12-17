"""
Load a document type ("pack") by name, e.g. load("invoice").

This is the plug-in point: the engine asks for a pack by name and gets back
its schema, prompts, rules and test data, without knowing what's inside.
"""
import importlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from pydantic import BaseModel


@dataclass(frozen=True)
class DocType:
    name: str
    schema: type[BaseModel]
    system_prompt: str
    user_prompt: str
    rules: Callable  # rules(doc) -> list[Check]
    data_dir: Path
    eval_rule_args: dict  # extra arguments for rules() during evals (e.g. a fixed date)


def load(name: str) -> DocType:
    pack = importlib.import_module(f"doc_types.{name}")
    return DocType(
        name=pack.NAME,
        schema=pack.SCHEMA,
        system_prompt=pack.SYSTEM_PROMPT,
        user_prompt=pack.USER_PROMPT,
        rules=pack.rules,
        data_dir=pack.DATA_DIR,
        eval_rule_args=getattr(pack, "EVAL_RULE_ARGS", {}),
    )


def available() -> list[str]:
    root = Path(__file__).parent.parent / "doc_types"
    return sorted(p.name for p in root.iterdir() if (p / "__init__.py").exists())
