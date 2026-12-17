"""
The eval: run a model over every test document and score it against the
correct answers, field by field.

Document-agnostic: it reads the pack's ground_truth/*.json files and compares
whatever fields the pack's schema defines. Works for any pack with test data.

Scoring rules (kept deliberately simple and explainable):
  - text:    equal after ignoring capitals and extra spaces
             ("LEE VALLEY FACILITIES" == "Lee Valley Facilities")
  - numbers: equal within 1 cent
  - missing: correct only if the answer is also missing (null)
  - lists (e.g. line items): correct only if every item matches, in order

The most important number is "wrong but PASSED": documents with a wrong field
that validation still let through. Those are the errors nobody would see in
production. A wrong field that validation sent to human review is caught.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from .checks import passed
from .doc_type import DocType
from .extract import ExtractionResult, extract

NUMBER_TOLERANCE = 0.01


def _norm(text) -> str:
    return " ".join(str(text).split()).casefold()


def values_match(expected, got) -> bool:
    if expected is None or expected == "":
        return got is None or got == ""
    if got is None:
        return False
    if isinstance(expected, bool):
        return expected == got
    if isinstance(expected, (int, float)):
        try:
            return abs(float(expected) - float(got)) <= NUMBER_TOLERANCE
        except (TypeError, ValueError):
            return False
    if isinstance(expected, list):
        return (isinstance(got, list) and len(expected) == len(got)
                and all(values_match(e, g) for e, g in zip(expected, got)))
    if isinstance(expected, dict):
        return isinstance(got, dict) and all(values_match(v, got.get(k)) for k, v in expected.items())
    return _norm(expected) == _norm(got)


@dataclass
class DocScore:
    doc: str
    fields: dict = field(default_factory=dict)   # field name -> True/False
    wrong: dict = field(default_factory=dict)    # field name -> {"expected", "got"}
    routing_ok: bool = False                     # did validation PASS/FAIL as expected?
    verdict: str = ""
    set: str = ""                                # e.g. "core" or "hard", from the ground truth
    error: str = ""
    cost_usd: float | None = None
    latency_s: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0


def score_one(truth: dict, result: ExtractionResult, dt: DocType) -> DocScore:
    s = DocScore(doc=truth["file"], set=truth.get("set", ""), cost_usd=result.cost_usd, latency_s=result.latency_s,
                 input_tokens=result.input_tokens, output_tokens=result.output_tokens)
    names = list(dt.schema.model_fields)
    if result.error or result.doc is None:
        s.error = result.error or "no output"
        s.fields = {n: False for n in names}
        return s
    got = result.doc.model_dump()
    for n in names:
        ok = values_match(truth[n], got[n])
        s.fields[n] = ok
        if not ok:
            s.wrong[n] = {"expected": truth[n], "got": got[n]}
    s.verdict = "pass" if passed(dt.rules(result.doc, **dt.eval_rule_args)) else "fail"
    # Correct routing: a wrongly extracted document must go to human review (FAIL);
    # a correctly extracted one must get the verdict its true data deserves.
    if s.wrong:
        s.routing_ok = s.verdict == "fail"
    else:
        s.routing_ok = s.verdict == truth.get("expected_validation", s.verdict)
    return s


def load_truths(dt: DocType, only: list[str] | None = None) -> list[dict]:
    truths = []
    for p in sorted((dt.data_dir / "ground_truth").glob("*.json")):
        if only and p.stem not in only:
            continue
        truths.append(json.loads(p.read_text(encoding="utf-8")))
    return truths


def find_document(dt: DocType, filename: str) -> Path:
    matches = list(dt.data_dir.rglob(filename))
    if not matches:
        raise FileNotFoundError(f"{filename} not found under {dt.data_dir}")
    return matches[0]


def run_model(model_key: str, dt: DocType, truths: list[dict], extract_fn=extract, workers: int = 4) -> list[DocScore]:
    """Extract every test document with one model (a few at a time) and score each."""
    def work(truth):
        result = extract_fn(find_document(dt, truth["file"]), model_key, dt)
        return score_one(truth, result, dt)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(work, truths))


def summarise(model_key: str, scores: list[DocScore]) -> dict:
    n = len(scores)
    field_names = list(scores[0].fields) if scores else []
    total_fields = n * len(field_names)
    correct_fields = sum(sum(s.fields.values()) for s in scores)
    costs = [s.cost_usd for s in scores if s.cost_usd is not None]
    ok_runs = [s for s in scores if not s.error]
    return {
        "model": model_key,
        "docs": n,
        "field_accuracy": correct_fields / total_fields if total_fields else 0,
        "docs_fully_correct": sum(all(s.fields.values()) for s in scores),
        "routing_correct": sum(s.routing_ok for s in scores),
        "errors": n - len(ok_runs),
        "silent_errors": sum(1 for s in scores if s.wrong and s.verdict == "pass"),
        "avg_cost_usd": sum(costs) / len(costs) if costs else None,
        "total_cost_usd": sum(costs) if costs else None,
        "avg_latency_s": sum(s.latency_s for s in ok_runs) / len(ok_runs) if ok_runs else None,
        "fully_correct_by_set": {st: f"{sum(all(s.fields.values()) for s in scores if s.set == st)}/"
                                     f"{sum(1 for s in scores if s.set == st)}"
                                 for st in sorted({s.set for s in scores if s.set})},
        "per_field": {f: sum(s.fields[f] for s in scores) / n for f in field_names} if n else {},
    }


def to_markdown(dt: DocType, summaries: list[dict], all_scores: dict[str, list[DocScore]], stamp: str) -> str:
    out = [f"# Eval results: {dt.name}", "", f"Run: {stamp} · {summaries[0]['docs'] if summaries else 0} test documents", ""]
    out += ["| Model | Field accuracy | Docs 100% correct | Wrong but PASSED | Routed correctly | Errors | Avg cost / doc | Avg time |",
            "|---|---|---|---|---|---|---|---|"]
    for s in summaries:
        cost = f"${s['avg_cost_usd']:.5f}" if s["avg_cost_usd"] is not None else "n/a"
        lat = f"{s['avg_latency_s']:.1f} s" if s["avg_latency_s"] is not None else "n/a"
        out.append(f"| {s['model']} | {s['field_accuracy']:.1%} | {s['docs_fully_correct']}/{s['docs']} | {s['silent_errors']} | "
                   f"{s['routing_correct']}/{s['docs']} | {s['errors']} | {cost} | {lat} |")
    sets = list(summaries[0]["fully_correct_by_set"]) if summaries else []
    if sets:
        out += ["", "## Documents fully correct, by test set", "", "| Model | " + " | ".join(sets) + " |",
                "|---|" + "---|" * len(sets)]
        for s in summaries:
            out.append(f"| {s['model']} | " + " | ".join(s["fully_correct_by_set"][st] for st in sets) + " |")
    if summaries and summaries[0]["per_field"]:
        fields = list(summaries[0]["per_field"])
        out += ["", "## Accuracy per field", "", "| Field | " + " | ".join(s["model"] for s in summaries) + " |",
                "|---|" + "---|" * len(summaries)]
        for f in fields:
            out.append(f"| {f} | " + " | ".join(f"{s['per_field'][f]:.0%}" for s in summaries) + " |")
    out += ["", "## Every miss (what to explain)", ""]
    misses = 0
    for model, scores in all_scores.items():
        for s in scores:
            if s.error:
                out.append(f"- **{model} · {s.doc}**: error: {s.error}")
                misses += 1
            for f, d in s.wrong.items():
                out.append(f"- **{model} · {s.doc} · {f}**: expected `{json.dumps(d['expected'])[:120]}`, "
                           f"got `{json.dumps(d['got'])[:120]}`")
                misses += 1
            if s.wrong and s.verdict == "pass":
                out.append(f"- **{model} · {s.doc}**: ⚠️ wrong but PASSED validation (silent error)")
                misses += 1
            elif s.wrong and s.verdict == "fail":
                out.append(f"- **{model} · {s.doc}**: wrong, but validation caught it (sent to human review)")
            elif not s.error and not s.routing_ok:
                out.append(f"- **{model} · {s.doc}**: validation said {s.verdict.upper()}, expected the opposite")
                misses += 1
    if not misses:
        out.append("None.")
    return "\n".join(out) + "\n"


def save(dt: DocType, summaries, all_scores, results_dir: Path) -> Path:
    stamp = time.strftime("%Y-%m-%d_%H%M")
    (results_dir / "runs").mkdir(parents=True, exist_ok=True)
    detail = {"doc_type": dt.name, "run": stamp, "summaries": summaries,
              "scores": {m: [s.__dict__ for s in sc] for m, sc in all_scores.items()}}
    (results_dir / "runs" / f"{dt.name}_{stamp}.json").write_text(json.dumps(detail, indent=2, default=str), encoding="utf-8")
    md = results_dir / f"{dt.name}_latest.md"
    md.write_text(to_markdown(dt, summaries, all_scores, stamp), encoding="utf-8")
    return md


def consistency(model_key: str, runs: list[list[DocScore]]) -> dict:
    """Same documents, same model, run several times: which documents does it get
    right every time, which only sometimes (flaky), and which never?"""
    by_doc: dict[str, list[DocScore]] = {}
    for scores in runs:
        for s in scores:
            by_doc.setdefault(s.doc, []).append(s)
    always, never, flaky, details = [], [], {}, {}
    for doc, tries in sorted(by_doc.items()):
        right = [all(s.fields.values()) and not s.error for s in tries]
        if all(right):
            always.append(doc)
        elif not any(right):
            never.append(doc)
            details[doc] = [{"verdict": s.verdict, "wrong": s.wrong, "error": s.error} for s in tries]
        else:
            flaky[doc] = [sorted(s.wrong) or ([s.error] if s.error else []) for s in tries]
            details[doc] = [{"verdict": s.verdict, "wrong": s.wrong, "error": s.error} for s in tries]
    all_scores = [s for scores in runs for s in scores]
    costs = [s.cost_usd for s in all_scores if s.cost_usd is not None]
    return {
        "model": model_key,
        "repeats": len(runs),
        "docs": len(by_doc),
        "always_right": len(always),
        "flaky": flaky,                      # doc -> wrong fields in each run ([] = that run was right)
        "never_right": never,
        "details": details,                  # doc -> per run: verdict + expected/got for each wrong field
        "silent_errors_total": sum(1 for s in all_scores if s.wrong and s.verdict == "pass"),
        "total_cost_usd": sum(costs) if costs else None,
    }


def describe_wrong(d: dict) -> str:
    """One wrong run in words: which fields, what we expected vs got, and whether validation caught it."""
    if d["error"]:
        return f"error {d['error']}"
    parts = []
    for f, v in d["wrong"].items():
        exp, got = v.get("expected"), v.get("got")
        parts.append(f"{f} (expected {exp}, got {got})" if not isinstance(exp, list) else f"{f}")
    caught = "caught by rules" if d["verdict"] == "fail" else "PASSED, silent error"
    return ", ".join(parts) + f" -> {caught}"


def repeat_markdown(dt: DocType, results: list[dict], stamp: str) -> str:
    lines = [f"# {dt.name}: consistency check ({stamp})", "",
             f"Each document was extracted {results[0]['repeats']} times per model. "
             "\"Flaky\" means right in some runs and wrong in others.", "",
             "| Model | Always right | Flaky | Never right | Wrong but PASSED (all runs) | Cost of this check |",
             "|---|---|---|---|---|---|"]
    for r in results:
        cost = f"${r['total_cost_usd']:.4f}" if r["total_cost_usd"] is not None else "n/a"
        lines.append(f"| {r['model']} | {r['always_right']}/{r['docs']} | {len(r['flaky'])} | "
                     f"{len(r['never_right'])} | {r['silent_errors_total']} | {cost} |")
    for r in results:
        if r["flaky"] or r["never_right"]:
            lines += ["", f"## {r['model']}"]
            for doc, per_run in r["flaky"].items():
                runs = "; ".join(f"run {i + 1}: " + (describe_wrong(r["details"][doc][i]) if w else "right")
                                 for i, w in enumerate(per_run))
                lines.append(f"- {doc} (flaky): {runs}")
            for doc in r["never_right"]:
                runs = "; ".join(f"run {i + 1}: {describe_wrong(d)}" for i, d in enumerate(r["details"][doc]))
                lines.append(f"- {doc} (wrong in every run): {runs}")
    return "\n".join(lines) + "\n"


def save_repeat(dt: DocType, results: list[dict], results_dir: Path) -> Path:
    stamp = time.strftime("%Y-%m-%d_%H%M")
    (results_dir / "runs").mkdir(parents=True, exist_ok=True)
    (results_dir / "runs" / f"{dt.name}_repeat_{stamp}.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    md = results_dir / f"{dt.name}_consistency.md"
    md.write_text(repeat_markdown(dt, results, stamp), encoding="utf-8")
    return md
