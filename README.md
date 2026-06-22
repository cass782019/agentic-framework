# Agentic Framework Evaluation

Practical, reproducible evaluation of the trustworthy agentic-systems framework from
*"Designing Trustworthy Agentic Systems: A Unified Approach to Observability, Provenance, and Interoperability."*

It compares a **baseline** agent against a **framework** agent (with provenance, observability, and
interoperability layers) and measures the real cost and benefit of instrumentation.

---

## What it measures

| Dimension | Question answered |
|-----------|-------------------|
| **Trace completeness** | How much of the execution is captured in the trace graph? |
| **Steps captured** | Number of reasoning/action steps recorded |
| **Debugging efficiency** | How many manual steps to diagnose a failure? |
| **Latency overhead** | Performance cost of instrumentation |

---

## Results obtained

Three scenarios (`simple_query`, `medium_query`, `complex_query`), baseline vs framework.
Source data: [`results/metrics_summary.json`](results/metrics_summary.json) ·
full report: [`results/evaluation_report.txt`](results/evaluation_report.txt) ·
HTML: [`results/evaluation_report.html`](results/evaluation_report.html)

| Scenario | Latency overhead | Trace completeness | Debug steps (baseline → framework) | Improvement |
|----------|-----------------:|-------------------:|:----------------------------------:|------------:|
| Simple   | 0.14% (0.25 ms)  | 63.3%              | 45 → 19                            | 57.8%       |
| Medium   | 0.13% (0.15 ms)  | 42.9%              | 63 → 18                            | 71.4%       |
| Complex  | 0.14% (0.14 ms)  | 42.9%              | 63 → 18                            | 71.4%       |

### Key findings

- **Latency** — avg overhead **0.14%**, under **1 ms** absolute. Negligible; production-safe.
- **Trace completeness** — avg **49.7%** (42.9%–63.3%). Captures core execution events.
- **Debugging** — avg **66.9%** fewer steps to diagnose a failure (~**3× faster**).
- **Errors** — **0** across all scenarios for both agents.

Visual artifacts in [`results/`](results/): `performance_comparison.png`, `overhead_analysis.png`,
`trace_analysis.png`, `dashboard.png`.

---

## How to use

### 1. Install

```bash
pip install -r requirements.txt
```

### 2. Run the experiments

```bash
python run_experiments.py
```

Writes metrics + traces into `results/`.

### 3. Generate reports & visuals

```bash
python generate_report.py     # text + HTML report
python visualize_results.py   # PNG charts
```

### Quickstart (all of the above)

```bash
./quickstart.sh
```

---

## Project layout

```text
baseline_agent.py          # baseline agent, no framework
framework_agent.py         # agent + provenance/observability/interop layers
observability_framework.py # core logging & trace-graph engine
test_scenarios.py          # multi-step reasoning tasks with tool calls
metrics.py                 # metrics collection & analysis
run_experiments.py         # main experiment runner
generate_report.py         # text/HTML report generator
visualize_results.py       # chart generation
parity_check.py            # baseline vs target parity oracle
demo.py                    # minimal usage demo
results/                   # metrics, reports, traces, charts
target/                    # v2 framework build (full implementation + tests)
```

### `target/` — v2 build

`target/` holds the deepened implementation (8 components: observability, provenance,
interoperability, governance, A2A messaging, outbox relay, reproducibility, evaluation harness)
with its own test suite. See [`target/README.md`](target/README.md).

```bash
cd target
uv sync
uv run pytest
```

---

## Notes

- The raw input dataset (`sfdc_flow_data.csv`, ~103 MB) is **not** included — it exceeds GitHub's
  100 MB file limit. Provide it separately to reproduce data-driven runs.
- Timings are machine-dependent; absolute numbers will vary, relative findings hold.
