"""Parallel Run — deterministic parity oracle for the Big Bang cutover.

Compares the LEGACY agents (this repo root, the oracle) against the NEW target
system (target/src) on the same queries, in deterministic mode, and reports a
go/no-go verdict. Parity is on BUSINESS output only (response/status/type/
confidence/steps); timing and instrumentation fields are ignored — the legacy
has no transport/trace, the new core has identical business logic (RN-01).

Run from the repo root:  python parity_check.py
Pure stdlib (in_process path) — no uv/mcp needed.
Exit 0 = parity (go); 1 = divergence (no-go).
"""

from __future__ import annotations

import os
import sys

# Legacy (oracle) — repo root.
from baseline_agent import BaselineAgent, ComplexBaselineAgent

# New system — target/src.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "target", "src"))
from agentic_framework.agents.agent import Agent                       # noqa: E402
from agentic_framework.interop.adapters.in_process import InProcessTools  # noqa: E402
from agentic_framework.interop.ports import LatencyProfile             # noqa: E402

# Fields that legitimately differ (timing / instrumentation) — excluded from parity.
_IGNORE = {"execution_time", "trace_id", "trace_nodes", "trace_edges"}

SIMPLE = ["search machine learning", "find data science", "neural networks"]
COMPLEX = ["who is Alan Turing", "search for ML frameworks",
           "general inquiry about AI", ""]  # last one: invalid (validation path)


def _strip(d: dict) -> dict:
    return {k: v for k, v in d.items() if k not in _IGNORE}


def _new_agent() -> Agent:
    # baseline-equivalent (no provenance) + deterministic zero-latency tools
    return Agent("new", tools=InProcessTools(latency=LatencyProfile.zero()), provenance=None)


def main() -> int:
    results = []  # (label, query, ok, legacy, new)

    for q in SIMPLE:
        legacy = _strip(BaselineAgent("legacy").run(q))
        new = _strip(_new_agent().run(q))
        results.append(("simple", q, legacy == new, legacy, new))

    for q in COMPLEX:
        legacy = _strip(ComplexBaselineAgent("legacy").run(q))
        new = _strip(_new_agent().run_complex(q))
        results.append(("complex", q, legacy == new, legacy, new))

    print("=" * 70)
    print("PARALLEL RUN — deterministic parity (legacy oracle vs target)")
    print("=" * 70)
    diverged = 0
    for label, q, ok, legacy, new in results:
        mark = "OK " if ok else "DIFF"
        print(f"[{mark}] {label:8} | {q!r}")
        if not ok:
            diverged += 1
            print(f"        legacy: {legacy}")
            print(f"        new:    {new}")

    total = len(results)
    print("-" * 70)
    if diverged == 0:
        print(f"GO — {total}/{total} business-output parity. Cutover gate satisfied.")
        return 0
    print(f"NO-GO — {diverged}/{total} diverged. Cutover blocked (investigate above).")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
