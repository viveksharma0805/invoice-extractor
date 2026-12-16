"""
Document types ("packs"). Each sub-folder teaches the engine one kind of document.

A pack is a folder with:
  schema.py   the fields to extract (Pydantic model)
  prompt.py   the rules for the model (SYSTEM_PROMPT, USER_PROMPT)
  rules.py    business checks on the result (rules(doc) -> list[Check])
  data/       test documents + correct answers for the eval
  __init__.py wires the four together (see invoice/__init__.py)

The engine in extractor/ never mentions invoices. To support a new document
(receipts, purchase orders, lease agreements, claim forms), copy the invoice
folder, change those files, and run the same commands with --type <name>.
"""
