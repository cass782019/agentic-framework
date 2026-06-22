"""Paper-ready export from metrics_summary.json: LaTeX (booktabs) + CSV + 300 DPI
figures. Every number comes from the JSON — no hardcoded results (GAP-06). The
LaTeX/CSV path is pure stdlib; figures need the ``viz`` extra.
"""

from __future__ import annotations

import csv as _csv
import io
import os
from typing import Any, Dict, List, Optional

from .report import load_metrics


def _esc(s: Any) -> str:
    return str(s).replace("\\", r"\textbackslash{}").replace("_", r"\_").replace("%", r"\%").replace("&", r"\&")


def _p(p: Optional[float]) -> str:
    if p is None:
        return "n/a"
    return r"$<$0.001" if p < 1e-3 else f"{p:.3f}"


def _ci(lo: Optional[float], hi: Optional[float]) -> str:
    return f"[{lo:.2e}, {hi:.2e}]" if (lo is not None and hi is not None) else "n/a"


def to_latex(metrics: Dict[str, Any]) -> str:
    rows = []
    for test, entry in metrics.get("tests", {}).items():
        for tr, cmp in entry.get("by_transport", {}).items():
            rows.append(
                f"{_esc(test)} & {_esc(tr)} & {cmp.get('instrumentation_overhead_pct', 0.0):.3f} & "
                f"{_ci(cmp.get('ci95_low'), cmp.get('ci95_high'))} & {_p(cmp.get('p_value'))} & "
                f"{cmp.get('samples', 0)} \\\\")
    body = "\n".join(rows) if rows else "\\multicolumn{6}{c}{no comparable data} \\\\"
    return (
        "% generated from metrics_summary.json — do not edit by hand\n"
        "\\begin{table}[t]\n\\centering\n"
        "\\caption{Instrumentation overhead by scenario and transport (paired; "
        "Wilcoxon signed-rank, 95\\% bootstrap CI of the mean paired delta).}\n"
        "\\label{tab:overhead}\n\\begin{tabular}{llrrrr}\n\\toprule\n"
        "Scenario & Transport & Overhead (\\%) & 95\\% CI ($\\Delta$ s) & Wilcoxon $p$ & $n$ \\\\\n"
        "\\midrule\n" + body + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n")


def to_csv(metrics: Dict[str, Any]) -> str:
    buf = io.StringIO()
    w = _csv.writer(buf)
    w.writerow(["test", "transport", "baseline_avg_time", "framework_avg_time",
                "instrumentation_overhead_pct", "overhead_std", "ci95_low", "ci95_high",
                "p_value", "significant", "trace_completeness", "samples"])
    for test, entry in metrics.get("tests", {}).items():
        for tr, cmp in entry.get("by_transport", {}).items():
            w.writerow([test, tr, cmp.get("baseline_avg_time"), cmp.get("framework_avg_time"),
                        cmp.get("instrumentation_overhead_pct"), cmp.get("overhead_std"),
                        cmp.get("ci95_low"), cmp.get("ci95_high"), cmp.get("p_value"),
                        cmp.get("significant"), cmp.get("trace_completeness"), cmp.get("samples")])
    return buf.getvalue()


def export_all(metrics: Dict[str, Any], out_dir: str = os.path.join("results", "export")) -> List[str]:
    os.makedirs(out_dir, exist_ok=True)
    saved = []
    tex = os.path.join(out_dir, "table_overhead.tex")
    with open(tex, "w", encoding="utf-8") as fh:
        fh.write(to_latex(metrics))
    saved.append(tex)
    flat = os.path.join(out_dir, "metrics_flat.csv")
    with open(flat, "w", newline="", encoding="utf-8") as fh:
        fh.write(to_csv(metrics))
    saved.append(flat)
    try:  # figures need the viz extra; degrade gracefully
        from .visualize import create_dashboards
        saved += create_dashboards(metrics, out_dir)
    except SystemExit:
        print("note: figures skipped (install the 'viz' extra for 300 DPI dashboards).")
    return saved


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="paper-ready export (LaTeX/CSV/figures)")
    p.add_argument("--metrics", default=os.path.join("results", "metrics_summary.json"))
    p.add_argument("--out-dir", default=os.path.join("results", "export"))
    args = p.parse_args(argv)
    metrics = load_metrics(args.metrics)
    if metrics is None:
        return 1
    saved = export_all(metrics, args.out_dir)
    print("saved:", ", ".join(saved))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
