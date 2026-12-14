"""
Try the extractor on one invoice from the command line.

  python run_one.py data/invoices/INV-07.pdf --model claude-small
  python run_one.py data/invoices/INV-10.pdf --fake     # no API call, no cost

--fake skips the model and uses the known correct answer instead,
so you can see the validation rules working for free.
"""
import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from extractor.extract import ExtractionResult, extract
from extractor.models import MODELS
from extractor.schema import Invoice
from extractor.validate import passed, validate


def fake_extract(pdf: Path) -> ExtractionResult:
    truth = json.loads((pdf.parent.parent / "ground_truth" / f"{pdf.stem}.json").read_text(encoding="utf-8"))
    fields = {k: truth[k] for k in Invoice.model_fields}
    return ExtractionResult(model_key="fake", invoice=Invoice.model_validate(fields))


def main():
    load_dotenv()  # loads the keys from .env into the environment
    p = argparse.ArgumentParser()
    p.add_argument("pdf", type=Path)
    p.add_argument("--model", choices=list(MODELS), default="claude-small")
    p.add_argument("--fake", action="store_true", help="use the ground truth instead of calling a model")
    args = p.parse_args()

    result = fake_extract(args.pdf) if args.fake else extract(args.pdf, args.model)
    if result.error:
        print(f"ERROR: {result.error}")
        return

    print(json.dumps(result.invoice.model_dump(), indent=2, ensure_ascii=False))
    print("\nValidation:")
    checks = validate(result.invoice)
    for c in checks:
        print(f"  {'PASS' if c.passed else 'FAIL'}  {c.name}: {c.detail}")
    print(f"\nResult: {'PASS' if passed(checks) else 'FAIL -> send to human review'}")

    if not args.fake:
        cost = f"${result.cost_usd:.5f}" if result.cost_usd is not None else "n/a (price not set)"
        print(f"Model: {MODELS[args.model]['model']} | tokens in/out: {result.input_tokens}/{result.output_tokens}"
              f" | cost: {cost} | time: {result.latency_s:.1f}s")


if __name__ == "__main__":
    main()
