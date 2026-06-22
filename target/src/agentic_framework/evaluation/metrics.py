"""Measured metrics (no heuristic constants).

- completeness = captured_nodes / expected_nodes (expected from the workflow
  CONTRACT, computed independently of the trace) — replaces the *2 heuristic.
- debugging = structural measure from the trace (direct localization vs linear
  scan) — replaces the *3 magic constant. Documented as a structural proxy, not
  an empirical user study.
- overhead decomposed: instrumentation (fw vs base, same transport) and interop
  (fw mcp vs fw in_process), each with std over repeats (BR-MIGRAR-005/006).
Contract: metrics_summary.json schema_version 2 (additive).
"""

from __future__ import annotations

import json
import os
import statistics
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .analysis.stats import wilcoxon_signed_rank_exact, bootstrap_ci, verdict

SCHEMA_VERSION = 3      # v3: + paired stats (Wilcoxon/bootstrap), provenance, components, labels (additive)
_BOOT_REPS = 10_000
_BOOT_SEED = 20260622
_ALPHA = 0.05


def expected_nodes(payload: Dict[str, Any]) -> int:
    """Contract-based expected provenance nodes for a workflow run.

    Independent of what the trace recorded → lets completeness detect missing
    instrumentation instead of being tautologically 1.0.
    """
    steps = payload.get("steps_executed", 0)
    if steps == 5:           # simple: 5 instrumented step nodes + 3 tool exchanges
        return 8
    if steps == 1:           # complex invalid (early return, no tools)
        return 1
    # complex valid: steps_executed is the NOMINAL 7 (legacy contract), but the
    # workflow emits 6 instrumented step nodes; expected counts real nodes.
    qtype = payload.get("query_type")
    tools = 2 if qtype == "general" else 1   # general branches to 2 tools, else 1
    return 6 + tools


@dataclass
class ExecutionMetrics:
    test_name: str
    agent_type: str          # baseline | framework
    transport: str           # in_process | mcp
    sample_index: int
    execution_time: float
    steps_executed: int
    unit: str = ""           # workload unit (e.g. the query) — pairs baseline<->framework
    trace_nodes: int = 0
    trace_edges: int = 0
    expected_nodes: int = 0
    debug_localization_cost: int = 0   # structural: cost to localize via trace
    errors: int = 0
    success: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class ComparisonMetrics:
    test_name: str
    transport: str
    baseline_avg_time: float
    framework_avg_time: float
    baseline_time_std: float
    framework_time_std: float
    instrumentation_overhead_pct: float
    instrumentation_overhead_abs: float
    trace_completeness: Optional[float]
    debugging_improvement_pct: Optional[float]
    samples: int
    # Defaulted + last so an out-of-tree positional/kwargs constructor that
    # predates these fields still builds (additive, back-compatible). v3 stats:
    overhead_std: float = 0.0    # sample std of the PAIRED per-unit overhead (s)
    p_value: Optional[float] = None       # Wilcoxon signed-rank paired exact (two-sided)
    ci95_low: Optional[float] = None      # bootstrap percentile 95% CI of mean paired delta (s)
    ci95_high: Optional[float] = None
    significant: Optional[bool] = None    # statistical significance: p_value < alpha
    verdict: str = ""                     # pt-BR decision-rule sentence

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__.copy()


class MetricsCollector:
    def __init__(self) -> None:
        self.executions: List[ExecutionMetrics] = []

    def record_execution(self, **kwargs: Any) -> None:
        self.executions.append(ExecutionMetrics(**kwargs))

    def _by(self, test: str, agent_type: str, transport: str) -> List[ExecutionMetrics]:
        return [e for e in self.executions
                if e.test_name == test and e.agent_type == agent_type
                and e.transport == transport and e.success]

    @staticmethod
    def _mean(xs: List[float]) -> float:
        return statistics.mean(xs) if xs else 0.0

    @staticmethod
    def _std(xs: List[float]) -> float:
        # SAMPLE std (n-1): these are samples of a process, and the paper reports
        # them as estimates / error bars. Population std (pstdev, /n) would
        # understate dispersion for inferential use.
        return statistics.stdev(xs) if len(xs) >= 2 else 0.0

    def calculate_comparison(self, test: str, transport: str) -> Optional[ComparisonMetrics]:
        base = self._by(test, "baseline", transport)
        fw = self._by(test, "framework", transport)
        if not base or not fw:
            return None
        # PAIR baseline<->framework on (unit, sample_index): the SAME query in the
        # SAME repeat. An unpaired mean-of-pools would attribute a query-mix
        # difference (e.g. one side dropping a failed query) to instrumentation.
        bmap = {(e.unit, e.sample_index): e for e in base}
        pairs = [(bmap[k], f) for f in fw if (k := (f.unit, f.sample_index)) in bmap]
        if not pairs:
            return None
        b_times = [b.execution_time for b, _ in pairs]
        f_times = [f.execution_time for _, f in pairs]
        deltas = [f.execution_time - b.execution_time for b, f in pairs]
        b_avg, f_avg = self._mean(b_times), self._mean(f_times)
        overhead_abs = self._mean(deltas)                          # paired mean difference
        overhead_pct = (overhead_abs / b_avg * 100) if b_avg > 0 else 0.0

        # completeness (framework): captured / expected, over the paired fw runs
        comp_vals = [(f.trace_nodes / f.expected_nodes) for _, f in pairs if f.expected_nodes > 0]
        completeness = self._mean(comp_vals) if comp_vals else None

        # debugging: baseline cost = steps (linear scan); framework = trace
        # localization cost. improvement% = (base - fw)/base.
        b_debug = self._mean([float(b.steps_executed) for b, _ in pairs])
        f_debug = self._mean([float(f.debug_localization_cost) for _, f in pairs])
        debugging = ((b_debug - f_debug) / b_debug * 100) if b_debug > 0 else None

        # inference over the SAME paired deltas (analysis layer, not recomputed)
        p_value, _n_eff = wilcoxon_signed_rank_exact(deltas)
        ci_low, ci_high = bootstrap_ci(deltas, iters=_BOOT_REPS, alpha=_ALPHA, seed=_BOOT_SEED)
        vdt = verdict(overhead_pct, p_value, (ci_low, ci_high), alpha=_ALPHA)

        return ComparisonMetrics(
            test_name=test, transport=transport,
            baseline_avg_time=b_avg, framework_avg_time=f_avg,
            baseline_time_std=self._std(b_times), framework_time_std=self._std(f_times),
            instrumentation_overhead_pct=overhead_pct,
            instrumentation_overhead_abs=overhead_abs,
            overhead_std=self._std(deltas),
            trace_completeness=completeness, debugging_improvement_pct=debugging,
            samples=len(pairs),
            p_value=p_value, ci95_low=ci_low, ci95_high=ci_high,
            # statistical significance only (p < alpha); the verdict carries the
            # combined practical rule. None when inference was not possible.
            significant=(None if p_value is None else (p_value < _ALPHA)),
            verdict=vdt,
        )

    def interop_overhead(self, test: str) -> Optional[Dict[str, Any]]:
        """Framework mcp vs framework in_process (BR-MIGRAR-006/RN-15).

        PAIRED on (unit, sample_index): the same query/repeat under each
        transport. Pairing makes a per-unit overhead well-defined, so we can now
        report a true overhead std (the old code could only give the dispersion
        of the mcp times, not of the overhead itself)."""
        in_map = {(e.unit, e.sample_index): e.execution_time
                  for e in self._by(test, "framework", "in_process")}
        mcp = self._by(test, "framework", "mcp")
        pairs = [(in_map[k], e.execution_time) for e in mcp if (k := (e.unit, e.sample_index)) in in_map]
        if not pairs:
            return None
        in_avg = self._mean([i for i, _ in pairs])
        deltas = [m - i for i, m in pairs]
        pct = (self._mean(deltas) / in_avg * 100) if in_avg > 0 else 0.0
        return {"pct": pct, "abs_mean_ms": self._mean(deltas) * 1000,
                "overhead_std_ms": self._std(deltas) * 1000,
                "samples": len(pairs)}

    def transports(self) -> List[str]:
        return sorted({e.transport for e in self.executions})

    def tests(self) -> List[str]:
        seen: List[str] = []
        for e in self.executions:
            if e.test_name not in seen:
                seen.append(e.test_name)
        return seen

    def export_to_json(self, path: str, *, provenance: Optional[Dict[str, Any]] = None,
                       components: Optional[Dict[str, Any]] = None,
                       labels: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        summary: Dict[str, Any] = {"schema_version": SCHEMA_VERSION, "tests": {}, "raw_executions": []}
        if provenance is not None:
            summary["provenance"] = provenance
        if components is not None:
            summary["components"] = components
        if labels is not None:
            summary["labels"] = labels
        for test in self.tests():
            entry: Dict[str, Any] = {"by_transport": {}}
            for tr in self.transports():
                cmp = self.calculate_comparison(test, tr)
                if cmp is not None:
                    entry["by_transport"][tr] = cmp.to_dict()
            interop = self.interop_overhead(test)
            if interop is not None:
                entry["interop_overhead"] = interop
            summary["tests"][test] = entry
        summary["raw_executions"] = [e.to_dict() for e in self.executions]
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2, default=str)
        return summary
