"""
Try the engine on one document from the command line.

  python run_one.py INV-07 --model claude-small
  python run_one.py INV-10 --fake          # no API call, no cost
  python run_one.py path\to\any.pdf --type invoice

The document can be a test-set name (INV-07) or a path to any PDF.
--type picks the document pack (default: invoice).
--fake skips the model and uses the known correct answer instead,
so you can see the validation rules working for free.
"""
import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from extractor import doc_type
from extractor.checks import passed
from extractor.extract import ExtractionResult, extract
from extractor.models import MODELS


def resolve(doc: str, dt) -> Path:
    p = Path(doc)
    if p.suffix.lower() == ".pdf":
        return p
    return dt.data_dir / "invoices" / f"{doc}.pdf" if dt.name == "invoice" else dt.data_dir / "documents" / f"{doc}.pdf"


def fake_extract(pdf: Path, dt) -> ExtractionResult:
    truth = json.loads((dt.data_dir / "ground_truth" / f"{pdf.stem}.json").read_text(encoding="utf-8"))
    fields = {k: truth[k] for k in dt.schema.model_fields}
    return ExtractionResult(model_key="fake", doc=dt.schema.model_validate(fields))


def main():
    load_dotenv()  # loads the keys from .env into the environment
    p = argparse.ArgumentParser()
    p.add_argument("doc", help="test-set name like INV-07, or a path to a PDF")
    p.add_argument("--type", choices=doc_type.available(), default="invoice")
    p.add_argument("--model", choices=list(MODELS), default="claude-small")
    p.add_argument("--fake", action="store_true", help="use the ground truth instead of calling a model")
    args = p.parse_args()

    dt = doc_type.load(args.type)
    pdf = resolve(args.doc, dt)
    result = fake_extract(pdf, dt) if args.fake else extract(pdf, args.model, dt)
    if result.error:
        print(f"ERROR: {result.error}")
        return

    print(json.dumps(result.doc.model_dump(), indent=2, ensure_ascii=False))
    print("\nValidation:")
    checks = dt.rules(result.doc)
    for c in checks:
        print(f"  {'PASS' if c.passed else 'FAIL'}  {c.name}: {c.detail}")
    print(f"\nResult: {'PASS' if passed(checks) else 'FAIL -> send to human review'}")

    if not args.fake:
        cost = f"${result.cost_usd:.5f}" if result.cost_usd is not None else "n/a (price not set)"
        print(f"Model: {MODELS[args.model]['model']} | tokens in/out: {result.input_tokens}/{result.output_tokens}"
              f" | cost: {cost} | time: {result.latency_s:.1f}s")


if __name__ == "__main__":
    main()
