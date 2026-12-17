"""
Run the eval: every test document x every chosen model, scored against the
correct answers. Writes results/<type>_latest.md (the table for the README)
and results/runs/<type>_<time>.json (every detail, for digging into misses).

  python eval.py --fake                                   # free: checks the eval itself (should be 100%, saves nothing)
  python eval.py --models claude-small --only INV-01 INV-07   # cheap smoke test
  python eval.py                                          # all 4 models, all documents
  python eval.py --set hard --models claude-small         # only the hard test set

Rough cost of a full run (28 invoices x 4 models): about $1.50.
"""
import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from extractor import doc_type
from extractor.evaluate import load_truths, run_model, save, summarise
from extractor.extract import ExtractionResult, extract
from extractor.models import MODELS


def main():
    load_dotenv()
    p = argparse.ArgumentParser()
    p.add_argument("--type", choices=doc_type.available(), default="invoice")
    p.add_argument("--models", nargs="+", choices=list(MODELS), default=list(MODELS))
    p.add_argument("--only", nargs="+", help="only these documents, e.g. INV-01 INV-07")
    p.add_argument("--set", help="only one test set, e.g. core or hard")
    p.add_argument("--fake", action="store_true", help="use the correct answers instead of a model (tests the eval, no cost)")
    args = p.parse_args()

    dt = doc_type.load(args.type)
    truths = load_truths(dt, args.only)
    if args.set:
        truths = [t for t in truths if t.get("set") == args.set]
    models = ["fake"] if args.fake else args.models

    def fake_extract(pdf, model_key, dt):
        truth = json.loads((dt.data_dir / "ground_truth" / f"{Path(pdf).stem}.json").read_text(encoding="utf-8"))
        return ExtractionResult(model_key="fake", doc=dt.schema.model_validate({k: truth[k] for k in dt.schema.model_fields}))

    all_scores, summaries = {}, []
    for m in models:
        label = MODELS[m]["model"] if m in MODELS else "correct answers"
        print(f"Running {m} ({label}) on {len(truths)} documents...")
        scores = run_model(m, dt, truths, extract_fn=fake_extract if args.fake else extract)
        all_scores[m] = scores
        s = summarise(m, scores)
        summaries.append(s)
        cost = f"${s['total_cost_usd']:.4f}" if s["total_cost_usd"] is not None else "n/a"
        print(f"  field accuracy {s['field_accuracy']:.1%} | fully correct {s['docs_fully_correct']}/{s['docs']}"
              f" | wrong but PASSED {s['silent_errors']}"
              f" | routed correctly {s['routing_correct']}/{s['docs']} | errors {s['errors']} | cost {cost}")
        if s["fully_correct_by_set"]:
            print("  fully correct by set: " + ", ".join(f"{k} {v}" for k, v in s["fully_correct_by_set"].items()))

    if args.fake:
        print("\n(--fake run: nothing saved, the real results file is left untouched)")
        return
    md = save(dt, summaries, all_scores, Path("results"))
    print(f"\nTable and every miss written to {md}")


if __name__ == "__main__":
    main()
