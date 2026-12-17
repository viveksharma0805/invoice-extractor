"""
A small web page for the engine: pick or upload a document, extract it, see the
JSON, the validation checks and the decision (straight through or human review).

  streamlit run app.py

It runs on your own machine (localhost). Nothing is stored: the uploaded PDF goes
to the chosen model's API and nowhere else. "Demo mode" uses the known correct
answers for the test documents, so you can click around without spending money.

This file only calls the engine (extract + the pack's rules). All the logic
lives in extractor/ and doc_types/, so the UI stays thin.
"""
import json
import tempfile
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from extractor import doc_type
from extractor.checks import passed
from extractor.extract import ExtractionResult, extract
from extractor.models import MODELS

load_dotenv()
st.set_page_config(page_title="Document extractor", layout="wide")


def sample_files(dt) -> list[Path]:
    """Every test PDF of this pack that has a correct answer (so demo mode can use it)."""
    truths = {p.stem for p in (dt.data_dir / "ground_truth").glob("*.json")}
    return sorted(p for p in dt.data_dir.rglob("*.pdf") if p.stem in truths)


def demo_extract(pdf: Path, dt) -> ExtractionResult:
    """No API call: return the correct answer from the test set."""
    truth = json.loads((dt.data_dir / "ground_truth" / f"{pdf.stem}.json").read_text(encoding="utf-8"))
    return ExtractionResult(model_key="demo", doc=dt.schema.model_validate({k: truth[k] for k in dt.schema.model_fields}))


# ---- sidebar: what to run ----
with st.sidebar:
    st.header("Settings")
    dt = doc_type.load(st.selectbox("Document type", doc_type.available()))
    model_key = st.selectbox("Model", list(MODELS), format_func=lambda k: f"{k} ({MODELS[k]['model']})")
    demo = st.toggle("Demo mode (no API call, test documents only)", value=True)
    st.caption("Use synthetic or public documents only. Never upload client or personal data.")

st.title("Document → JSON")
st.write("The model extracts, the rules decide: anything that fails a check goes to human review.")

# ---- choose a document ----
samples = sample_files(dt)
source = st.radio("Document", ["Test document", "Upload a PDF"], horizontal=True,
                  disabled=demo, index=0)
pdf_path: Path | None = None
is_sample = demo or source == "Test document"
if is_sample:
    pick = st.selectbox("Test document", samples, format_func=lambda p: p.stem)
    pdf_path = pick
else:
    up = st.file_uploader("PDF", type=["pdf"])
    if up:
        tmp = Path(tempfile.gettempdir()) / up.name
        tmp.write_bytes(up.getvalue())
        pdf_path = tmp

if pdf_path and st.button("Extract", type="primary"):
    with st.spinner("Reading the document..."):
        result = demo_extract(pdf_path, dt) if demo else extract(pdf_path, model_key, dt)
    st.session_state["last"] = (pdf_path, result, is_sample)

# ---- show the result ----
if "last" in st.session_state:
    pdf_path, result, was_sample = st.session_state["last"]
    if result.error:
        st.error(f"Extraction failed: {result.error}")
        st.stop()

    # Test documents are checked with the same fixed "today" as the eval, so the
    # date rules give the same answer every time. Real uploads use the real date.
    checks = dt.rules(result.doc, **(dt.eval_rule_args if was_sample else {}))
    ok = passed(checks)

    if ok:
        st.success("PASS: all checks passed, can go straight through")
    else:
        st.warning("FAIL: send to human review")

    left, right = st.columns(2)
    with left:
        st.subheader("Extracted fields")
        st.json(result.doc.model_dump(mode="json"))
    with right:
        st.subheader("Validation checks")
        for c in checks:
            st.write(f"{'✅' if c.passed else '❌'} **{c.name}**: {c.detail}")
        if result.model_key != "demo":
            cost = f"${result.cost_usd:.5f}" if result.cost_usd is not None else "n/a"
            st.subheader("Cost and speed")
            st.write(f"{MODELS[result.model_key]['model']} · tokens in/out {result.input_tokens}/{result.output_tokens}"
                     f" · {cost} · {result.latency_s:.1f} s")
        st.download_button("Download JSON", json.dumps(result.doc.model_dump(mode="json"), indent=2),
                           file_name=f"{Path(pdf_path).stem}.json", mime="application/json")
