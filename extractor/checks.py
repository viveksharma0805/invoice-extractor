"""
The shape of a validation result, shared by every document type.

Each pack's rules.py returns a list of Check objects; the engine only needs
to know whether they all passed (-> straight through) or not (-> human review).
"""
from dataclasses import dataclass


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""


def passed(checks: list[Check]) -> bool:
    return all(c.passed for c in checks)
