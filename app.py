from __future__ import annotations
import csv
import io
import sys
import time
from pathlib import Path

import streamlit as st

# Run from the project root so imports resolve to the same modules as run_demo.py.
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from parser import parse_block, ParseError
from superoptimizer import superoptimize, calculate_optimization_percentage
from cost_model import weighted_cost, simple_cost

OPCODE_SET = ["ADD", "SUB", "AND", "OR", "XOR", "SHL", "SHR", "NOT", "NEG", "CONST", "MUL"]
BENCHMARK_PATH = ROOT / "benchmarks" / "blocks.txt"
CSV_PATH = ROOT / "benchmark_results.csv"

st.set_page_config(page_title="SMT Superoptimizer", page_icon="⚙️", layout="wide")
st.markdown("""
<style>
.main {background:#f7f9fc;}
.block-container {padding-top: 1.8rem; max-width: 1200px;}
.hero {padding:1.2rem 1.4rem; background:#ffffff; border:1px solid #e2e8f0; border-radius:14px;}
.small-muted {color:#64748b;font-size:0.92rem;}
.code-panel {background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;padding:1rem;}
</style>
""", unsafe_allow_html=True)
st.markdown('<div class="hero"><h1>⚙️ SMT Superoptimizer</h1><p class="small-muted">Explore instruction sequences, formally check equivalent candidates with Z3, and compare estimated costs.</p></div>', unsafe_allow_html=True)
st.write("")


def load_benchmarks():
    if not BENCHMARK_PATH.exists():
        return []
    sections = BENCHMARK_PATH.read_text(encoding="utf-8").split("@@@")
    result = []
    for section in sections:
        lines = section.splitlines()
        comments = [line.strip("# ").strip() for line in lines if line.strip().startswith("#")]
        code = [line for line in lines if line.strip() and not line.strip().startswith("#")]
        if code:
            result.append((comments[-1] if comments else f"Benchmark {len(result)+1}", "\n".join(code)))
    return result

benchmarks = load_benchmarks()
left, right = st.columns([1.2, 1])
with left:
    st.subheader("1. Input program")
    options = ["Write custom code"] + [f"{i+1}. {name}" for i, (name, _) in enumerate(benchmarks)]
    selected = st.selectbox("Choose a saved benchmark or enter your own", options)
    default_code = "t0 = ADD x, x\nt1 = ADD t0, t0"
    if selected != "Write custom code":
        idx = options.index(selected) - 1
        default_code = benchmarks[idx][1]
    if "last_editor_code" not in st.session_state:
        st.session_state.last_editor_code = default_code
    if st.session_state.get("selected_option") != selected:
        st.session_state.last_editor_code = default_code
        st.session_state.selected_option = selected
    code = st.text_area("Assembly-like instructions", value=st.session_state.last_editor_code, height=190, help="One instruction per line, e.g. y = ADD x, x. Use only supported opcodes.")
    st.session_state.last_editor_code = code
    cost_choice = st.radio("Cost model", ["Weighted estimated cost", "Instruction count"], horizontal=True)
    cost_fn = weighted_cost if cost_choice == "Weighted estimated cost" else simple_cost
    run = st.button("🚀 Optimize program", type="primary", use_container_width=True)
with right:
    st.subheader("Supported instructions")
    st.markdown("`ADD` · `SUB` · `MUL` · `AND` · `OR` · `XOR` · `SHL` · `SHR` · `NOT` · `NEG` · `CONST`")
    st.info("The input must be a straight-line basic block. The last instruction's destination is treated as the output. Search is bounded by the original instruction count by default.")
    st.markdown("**Example**")
    st.code("t0 = ADD x, x\nt1 = ADD t0, t0", language="text")

if run:
    try:
        block = parse_block(code)
        with st.spinner("Generating candidates and checking equivalence with Z3…"):
            started = time.perf_counter()
            result = superoptimize(block, OPCODE_SET, cost_fn=cost_fn)
            elapsed = time.perf_counter() - started
        pct = calculate_optimization_percentage(result.original_cost, result.best_cost)
        # A replacement is accepted only after check_equivalent returns true. If no
        # replacement was found, the original program is retained.
        status = "Equivalent candidate accepted by optimizer" if result.improved else "Original retained; no cheaper candidate found"
        st.session_state.last_result = {
            "benchmark": selected if selected != "Write custom code" else "Custom input",
            "original_cost": result.original_cost,
            "optimized_cost": result.best_cost,
            "optimization_percentage": round(pct, 2),
            "improved": bool(result.improved),
            "candidates_checked": result.stats.candidates_checked,
            "time_seconds": round(result.stats.time_seconds, 6),
            "equivalence_status": status,
            "original_code": str(result.original),
            "optimized_code": str(result.best),
            "cost_model": cost_choice,
        }
        st.success("Optimization run completed.")
    except Exception as exc:
        st.error(f"Could not process this program: {exc}")

if "last_result" in st.session_state:
    r = st.session_state.last_result
    st.divider()
    st.subheader("2. Optimization results")
    a,b,c,d = st.columns(4)
    a.metric("Original cost", r["original_cost"])
    b.metric("Optimized cost", r["optimized_cost"], delta=f"{r['optimized_cost'] - r['original_cost']} cost units")
    c.metric("Cost reduction", f"{r['optimization_percentage']:.2f}%")
    d.metric("Candidates checked", f"{r['candidates_checked']:,}")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### Original code")
        st.code(r["original_code"], language="text")
    with col2:
        st.markdown("#### Best code found")
        st.code(r["optimized_code"], language="text")
    st.caption(f"Status: {r['equivalence_status']} · Search time: {r['time_seconds']:.4f} s · Cost model: {r['cost_model']}")
    if r["improved"]:
        st.success("A lower-cost candidate was found and accepted only after the optimizer's equivalence check.")
    else:
        st.warning("No lower-cost candidate was found within the current search space. This does not mean no better program exists.")

    output = io.StringIO(newline="")
    fields = ["benchmark", "cost_model", "original_cost", "optimized_cost", "optimization_percentage", "improved", "candidates_checked", "time_seconds", "equivalence_status", "original_code", "optimized_code"]
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    writer.writerow(r)
    csv_bytes = output.getvalue().encode("utf-8-sig")
    st.download_button("⬇️ Download this result as CSV", data=csv_bytes, file_name="benchmark_result.csv", mime="text/csv")

st.divider()
st.caption("Prototype limitations: supports straight-line basic blocks only. Cost weights are illustrative estimates, not measured hardware timings. Search may be expensive for longer blocks.")
