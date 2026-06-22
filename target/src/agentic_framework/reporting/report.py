"""Data-driven report generation (HTML + text), pure stdlib.

All findings are computed from metrics_summary.json. No static prose with fixed
numbers (GAP-06). The interoperability section reports measured interop overhead
only when both transports actually ran — never an unconditional "implemented"
claim (GAP-07).
"""

from __future__ import annotations

import html
import json
import os
from typing import Any, Dict, List, Optional

OVERHEAD_GREEN_THRESHOLD = 1.0  # % (RN-09/BR-MIGRAR-007), reinterpreted under variance


def _fmt_comp(c: Optional[float]) -> str:
    """Completeness can be None (no framework run had expected_nodes>0); never
    interpolate the literal 'None' into a published report."""
    return f"{c:.3f}" if isinstance(c, (int, float)) else "n/a"


def load_metrics(path: str) -> Optional[Dict[str, Any]]:
    if not os.path.exists(path):
        print(f"error: metrics file not found: {path}")
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _findings(metrics: Dict[str, Any]) -> List[str]:
    """Generate conclusions FROM the data (no hardcoded numbers)."""
    out: List[str] = []
    tests = metrics.get("tests", {})
    # Pooled overhead per transport = ratio-of-means weighted by samples:
    # sum(samples * (fw_avg - base_avg)) / sum(samples * base_avg). NOT an
    # unweighted mean of per-test percentages (which pools unlike denominators
    # and sample counts and can flip the verdict). Transports are kept separate.
    num: Dict[str, float] = {}
    den: Dict[str, float] = {}
    completeness: List[float] = []
    interop_present = False
    for test, entry in tests.items():
        for tr, cmp in entry.get("by_transport", {}).items():
            s = cmp.get("samples", 0)
            b_avg = cmp.get("baseline_avg_time", 0.0)
            f_avg = cmp.get("framework_avg_time", 0.0)
            num[tr] = num.get(tr, 0.0) + s * (f_avg - b_avg)
            den[tr] = den.get(tr, 0.0) + s * b_avg
            if cmp.get("trace_completeness") is not None:
                completeness.append(cmp["trace_completeness"])
        if "interop_overhead" in entry:
            interop_present = True
    for tr in sorted(num):
        if den[tr] > 0:
            pct = num[tr] / den[tr] * 100
            verdict = "within target" if pct < OVERHEAD_GREEN_THRESHOLD else "above target"
            out.append(f"Pooled instrumentation overhead [{tr}]: {pct:.3f}% "
                       f"({verdict}, threshold {OVERHEAD_GREEN_THRESHOLD}%, ratio-of-means).")
    if completeness:
        out.append(f"Mean trace completeness (measured captured/expected): {sum(completeness)/len(completeness):.3f}.")
    if interop_present:
        out.append("Interoperability overhead measured (mcp vs in_process) — see per-test interop_overhead.")
    else:
        out.append("Interoperability (mcp) not exercised in this run; interop overhead not measured.")
    # component-level (governance is a HEADLINE real metric; MTTD/MTTR are NOT — RN-20)
    gov = metrics.get("components", {}).get("governance", {})
    if "policy_violation_rate" in gov:
        out.append(f"Policy violation rate (real, headline): {gov['policy_violation_rate']:.3f}.")
    sim_only = metrics.get("labels", {}).get("simulation_only", [])
    if sim_only:
        out.append(f"Simulation-only (NOT headline, RN-20): {', '.join(sim_only)}.")
    if not out:
        out.append("No comparable data in this run.")
    return out


def generate_text_report(metrics: Dict[str, Any]) -> str:
    lines = [f"agentic-framework v2 — evaluation report (schema v{metrics.get('schema_version')})", "=" * 64]
    for test, entry in metrics.get("tests", {}).items():
        lines.append(f"\n[{test}]")
        for tr, cmp in entry.get("by_transport", {}).items():
            lines.append(
                f"  {tr}: overhead {cmp['instrumentation_overhead_pct']:.3f}% "
                f"(base {cmp['baseline_avg_time']*1000:.2f}ms ±{cmp['baseline_time_std']*1000:.2f} / "
                f"fw {cmp['framework_avg_time']*1000:.2f}ms ±{cmp['framework_time_std']*1000:.2f}); "
                f"completeness {_fmt_comp(cmp.get('trace_completeness'))}; samples {cmp['samples']}")
            if cmp.get("p_value") is not None:
                lines.append(f"      stats: Wilcoxon p={cmp['p_value']:.3f} "
                             f"({'significant' if cmp.get('significant') else 'n.s.'}); {cmp.get('verdict', '')}")
        if "interop_overhead" in entry:
            io = entry["interop_overhead"]
            lines.append(f"  interop_overhead: {io['pct']:.3f}% "
                         f"(±{io.get('overhead_std_ms', 0.0):.2f}ms paired, n={io['samples']})")
    lines.append("\nFindings:")
    lines.extend(f"  - {f}" for f in _findings(metrics))
    return "\n".join(lines)


def generate_html_report(metrics: Dict[str, Any]) -> str:
    rows = []
    for test, entry in metrics.get("tests", {}).items():
        for tr, cmp in entry.get("by_transport", {}).items():
            color = "green" if cmp["instrumentation_overhead_pct"] < OVERHEAD_GREEN_THRESHOLD else "red"
            rows.append(
                f"<tr><td>{html.escape(test)}</td><td>{html.escape(tr)}</td>"
                f"<td style='color:{color}'>{cmp['instrumentation_overhead_pct']:.3f}%</td>"
                f"<td>{_fmt_comp(cmp.get('trace_completeness'))}</td><td>{cmp['samples']}</td></tr>")
    findings = "".join(f"<li>{html.escape(f)}</li>" for f in _findings(metrics))
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>agentic-framework v2 — evaluation</title></head><body>"
        f"<h1>Evaluation report (schema v{metrics.get('schema_version')})</h1>"
        "<table border='1' cellpadding='6'><tr><th>Test</th><th>Transport</th>"
        "<th>Instrumentation overhead</th><th>Completeness</th><th>Samples</th></tr>"
        f"{''.join(rows)}</table><h2>Findings (data-driven)</h2><ul>{findings}</ul>"
        "</body></html>")


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="agentic-framework v2 report generator")
    p.add_argument("--metrics", default=os.path.join("results", "metrics_summary.json"))
    p.add_argument("--out-dir", default="results")
    args = p.parse_args(argv)

    metrics = load_metrics(args.metrics)
    if metrics is None:
        return 1
    os.makedirs(args.out_dir, exist_ok=True)
    txt = generate_text_report(metrics)
    html_doc = generate_html_report(metrics)
    with open(os.path.join(args.out_dir, "evaluation_report.txt"), "w", encoding="utf-8") as fh:
        fh.write(txt)
    with open(os.path.join(args.out_dir, "evaluation_report.html"), "w", encoding="utf-8") as fh:
        fh.write(html_doc)
    print(txt)
    print(f"\nsaved: {args.out_dir}/evaluation_report.{{txt,html}}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
