"""Dashboards (matplotlib). Requires the ``viz`` extra (numpy + matplotlib).

All charts derive from metrics_summary.json — no hardcoded values.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from .report import load_metrics


def _ensure_matplotlib():
    try:
        import matplotlib
        matplotlib.use("Agg")  # headless
        import matplotlib.pyplot as plt  # noqa: F401
        return matplotlib.pyplot
    except ImportError as exc:  # pragma: no cover
        raise SystemExit("matplotlib required: uv sync --extra viz") from exc


def _series(metrics: Dict[str, Any]):
    tests, instr, interop, comp, instr_err = [], [], [], [], []
    for test, entry in metrics.get("tests", {}).items():
        tests.append(test)
        by = entry.get("by_transport", {})
        # prefer in_process for the instrumentation/completeness reference
        ref = by.get("in_process") or next(iter(by.values()), {})
        instr.append(ref.get("instrumentation_overhead_pct", 0.0))
        comp.append((ref.get("trace_completeness") or 0.0) * 100)
        interop.append((entry.get("interop_overhead") or {}).get("pct", 0.0))
        # paired overhead std (s) expressed as % of baseline → error bar
        b = ref.get("baseline_avg_time", 0.0) or 0.0
        ostd = ref.get("overhead_std", 0.0) or 0.0
        instr_err.append((ostd / b * 100) if b > 0 else 0.0)
    return tests, instr, interop, comp, instr_err


def create_dashboards(metrics: Dict[str, Any], out_dir: str = "results") -> List[str]:
    plt = _ensure_matplotlib()
    os.makedirs(out_dir, exist_ok=True)
    tests, instr, interop, comp, instr_err = _series(metrics)
    saved: List[str] = []

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle("agentic-framework v2 — evaluation dashboard (data-driven)")

    axes[0, 0].bar(tests, instr, yerr=instr_err, capsize=3, color="#4C78A8")
    axes[0, 0].axhline(1.0, color="red", ls="--", lw=1, label="1% threshold")
    axes[0, 0].set_title("Instrumentation overhead (%)")
    axes[0, 0].legend()
    axes[0, 0].tick_params(axis="x", rotation=30)

    axes[0, 1].bar(tests, interop, color="#F58518")
    axes[0, 1].set_title("Interop overhead — mcp vs in_process (%)")
    axes[0, 1].tick_params(axis="x", rotation=30)

    axes[1, 0].bar(tests, comp, color="#54A24B")
    axes[1, 0].set_ylim(0, 110)
    axes[1, 0].set_title("Trace completeness (measured, %)")
    axes[1, 0].tick_params(axis="x", rotation=30)

    # baseline vs framework time (in_process) grouped
    base_t, fw_t = [], []
    for _, entry in metrics.get("tests", {}).items():
        ref = entry.get("by_transport", {}).get("in_process", {})
        base_t.append(ref.get("baseline_avg_time", 0.0) * 1000)
        fw_t.append(ref.get("framework_avg_time", 0.0) * 1000)
    x = range(len(tests))
    axes[1, 1].bar([i - 0.2 for i in x], base_t, width=0.4, label="baseline", color="#9D9D9D")
    axes[1, 1].bar([i + 0.2 for i in x], fw_t, width=0.4, label="framework", color="#4C78A8")
    axes[1, 1].set_xticks(list(x))
    axes[1, 1].set_xticklabels(tests, rotation=30)
    axes[1, 1].set_title("Avg time per query — in_process (ms)")
    axes[1, 1].legend()

    fig.tight_layout()
    path = os.path.join(out_dir, "dashboard.png")
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    saved.append(path)
    return saved


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="agentic-framework v2 dashboards")
    p.add_argument("--metrics", default=os.path.join("results", "metrics_summary.json"))
    p.add_argument("--out-dir", default="results")
    args = p.parse_args(argv)
    metrics = load_metrics(args.metrics)
    if metrics is None:
        return 1
    saved = create_dashboards(metrics, args.out_dir)
    print("saved:", ", ".join(saved))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
