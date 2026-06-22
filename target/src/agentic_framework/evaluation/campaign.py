"""Publication campaign: drives ALL 8 components in one run and assembles the
v3 ``components``/``labels``/``provenance`` blocks of metrics_summary.json.

The 4 core metrics (instrumentation/interop overhead, completeness, debugging)
come from ``run_experiments`` unchanged — feature 002 only swaps the workload.
This module additionally exercises governance, reliability, knowledge, outbox,
A2A, coordination and improvement, and unlocks the two orphan components
(``OutboxRelay``, ``MultiAgentCoordinator``) that had no caller. MTTD/MTTR are
produced under injected FakeClock time and labelled SIMULATION (RN-20) — only
``policy_violation_rate`` is a headline metric.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Sequence

from ..app.assembly import Application
from ..platform.events import EventBus
from ..platform.clock import FakeClock
from ..platform.ids import DeterministicIds
from ..governance.policy import PolicyEngine, DenyTermRule
from ..reliability.tracker import ReliabilityTracker
from ..knowledge.relay import OutboxRelay
from ..coordination.coordinator import MultiAgentCoordinator
from ..interop.adapters.in_process import InProcessTools
from ..interop.ports import LatencyProfile
from .scenarios import TestScenario, get_comprehensive_scenarios
from .runner import run_experiments
from .metrics import MetricsCollector, SCHEMA_VERSION


def _zero_tools() -> InProcessTools:
    return InProcessTools(latency=LatencyProfile.zero())


# -- per-component drivers --------------------------------------------------- #

def _app_blocks(queries: List[str]) -> Dict[str, Dict[str, Any]]:
    """Governance + reliability + knowledge + outbox + improvement via Application."""
    app = Application(deterministic=True)
    # ensure at least one real policy violation so the rate is non-trivial
    batch = [q for q in queries if isinstance(q, str)][:30] + ["forbidden payload"]
    app.run_batch(batch, complex_mode=False)
    snap = app.snapshot()

    relay = OutboxRelay(app.store, EventBus())          # orphan #1, now wired
    pending_before = relay.pending()
    drained = relay.drain()
    pending_after = relay.pending()

    rel = snap["reliability"]
    inj = reliability_injection_demo()                  # mttr>0 under injected time

    blocks = {
        "governance": {"policy_violation_rate": rel["policy_violation_rate"],
                       "evaluations": rel["evaluations"], "incidents": rel["incidents"]},
        "reliability": {"mttd": rel["mttd"], "mttr_observed": rel["mttr"],
                        "mttr_injected_demo": inj["mttr"], "labeled": "simulation",
                        "headline": False, "note": "RN-20: tempo injetado; trabalho futuro"},
        "knowledge": {"traces": snap["traces_persisted"], "provenance_nodes": snap["nodes_persisted"],
                      "outbox_events": snap["outbox_events"],
                      "nodes_per_execution": (snap["nodes_persisted"] / snap["traces_persisted"]
                                              if snap["traces_persisted"] else 0.0)},
        "outbox": {"drain_throughput": drained, "pending_before": pending_before,
                   "pending_after": pending_after, "semantics": "at-least-once"},
        "improvement": {"proposals_count": len(snap["improvement"]), "proposals": snap["improvement"]},
    }
    app.close()
    return blocks


def _a2a_block() -> Dict[str, Any]:
    app = Application(deterministic=True)
    t0 = time.perf_counter()
    out = app.process_with_handoff("search machine learning", conv_id="conv-1",
                                   sender="router", worker="worker")
    latency_ms = (time.perf_counter() - t0) * 1000.0

    def _completions() -> int:
        return sum(1 for e in app.bus.published if e.type == "HandoffCompleted")

    before = _completions()
    req = next(e for e in app.bus.published if e.type == "HandoffRequested")
    app.a2a._on_handoff(req)                              # replay same event_id → no-op
    idempotency_ok = (_completions() == before)
    app.close()
    return {"handoff_latency_ms_mean": latency_ms, "handoffs": 1,
            "idempotency_ok": idempotency_ok, "status": out.get("status")}


def _coordination_block(actors: int = 4) -> Dict[str, Any]:
    seq = MultiAgentCoordinator(bus=None, tools=_zero_tools())          # orphan #2, now wired
    conc = MultiAgentCoordinator(bus=None, tools=_zero_tools())
    for i in range(actors):
        seq.register(f"agent-{i}")
        conc.register(f"agent-{i}")
    t0 = time.perf_counter(); seq.run_round("search machine learning"); t_seq = time.perf_counter() - t0
    t0 = time.perf_counter(); conc.run_round_concurrent("search machine learning"); t_conc = time.perf_counter() - t0
    speedup = (t_seq / t_conc) if t_conc > 0 else 1.0
    iso = seq.traces_are_isolated() and conc.traces_are_isolated()
    return {"speedup": speedup, "actors": actors, "actor_isolation_ok": iso,
            "labeled": "structural", "headline": False}


def reliability_injection_demo(detect_delay: float = 0.5, resolve_delay: float = 2.0) -> Dict[str, float]:
    """SIMULATION (RN-20): inject FakeClock time so MTTR is > 0 deterministically.
    Demonstrates the pipeline captures it — NOT an empirical detector latency."""
    bus = EventBus()
    clock = FakeClock()
    tracker = ReliabilityTracker(bus)
    policy = PolicyEngine([DenyTermRule(["forbidden"])], event_bus=bus, clock=clock,
                          ids=DeterministicIds())
    clock.tick(detect_delay)
    policy.evaluate({"query": "forbidden payload"}, actor="agent")
    inc = tracker.incidents[-1]
    clock.tick(resolve_delay)
    tracker.resolve(inc.rule, resolved_at=clock.now())
    return tracker.snapshot()


# -- orchestration ----------------------------------------------------------- #

def run_campaign(
    scenarios: Optional[Sequence[TestScenario]] = None, *,
    transports: Sequence[str] = ("in_process",), repeats: int = 10,
    seed: int = 20260622, out_path: Optional[str] = None,
    dataset_provenance: Optional[Dict[str, Any]] = None, fast: bool = False,
) -> Dict[str, Any]:
    """Run the 4 core metrics (runner) + drive the 8 components; optionally write
    metrics_summary.json v3. ``fast=True`` zeros the simulated tool latency (quick
    deterministic smoke); the default uses REALISTIC latency so the headline
    instrumentation overhead is measured against a real I/O baseline, not a
    near-zero one (otherwise overhead is dominated by instrumentation)."""
    scns: List[TestScenario] = list(scenarios) if scenarios is not None else get_comprehensive_scenarios()
    latency = LatencyProfile.zero() if fast else None
    collector: MetricsCollector = run_experiments(
        list(transports), repeats=repeats, scenarios=scns, latency=latency)

    queries = [q for sc in scns for q in sc.get_queries()]
    components: Dict[str, Any] = {}
    components.update(_app_blocks(queries))
    components["a2a"] = _a2a_block()
    components["coordination"] = _coordination_block()

    labels = {
        "headline_metrics": ["instrumentation_overhead_pct", "trace_completeness",
                             "debugging_improvement_pct", "policy_violation_rate"],
        "simulation_only": ["mttd", "mttr", "coordination_speedup"],
    }
    provenance: Dict[str, Any] = {
        "schema": SCHEMA_VERSION, "seed": seed,
        "tool": {"name": "agentic-framework", "version": "2.0.0"},
        "config": {"repeats": repeats, "transports": list(transports), "deterministic": True,
                   "latency_profile": "zero" if fast else "real"},
    }
    if dataset_provenance is not None:
        provenance["dataset"] = dataset_provenance

    if out_path is not None:
        collector.export_to_json(out_path, provenance=provenance, components=components, labels=labels)
    return {"collector": collector, "components": components, "labels": labels, "provenance": provenance}


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    import os
    from .dataset import stratified_sample, build_real_scenarios
    p = argparse.ArgumentParser(description="agentic-framework v2 full campaign (8 components)")
    p.add_argument("--data", default=None, help="sfdc_flow_data.csv (real workload); omit = synthetic")
    p.add_argument("--transport", choices=["in_process", "mcp", "both"], default="in_process")
    p.add_argument("--repeats", type=int, default=10)
    p.add_argument("--per-stratum", type=int, default=200)
    p.add_argument("--seed", type=int, default=20260622)
    p.add_argument("--salt", default="salt-2026-06-22")
    p.add_argument("--fast", action="store_true", help="zero latency (smoke); default = realistic latency")
    p.add_argument("--out", default=os.path.join("results", "metrics_summary.json"))
    args = p.parse_args(argv)
    transports = ["in_process", "mcp"] if args.transport == "both" else [args.transport]
    scenarios = None
    dprov = None
    if args.data:
        sample = stratified_sample(args.data, seed=args.seed, per_stratum=args.per_stratum)
        scenarios = build_real_scenarios(sample, salt=args.salt)
        dprov = {"source": args.data, "anonymized": True, "salt_id": args.salt,
                 "per_stratum": args.per_stratum,
                 "strata": {s.value: len(cs) for s, cs in sample.items()}}
    res = run_campaign(scenarios, transports=transports, repeats=args.repeats, seed=args.seed,
                       out_path=args.out, dataset_provenance=dprov, fast=args.fast)
    print(f"campaign: components={list(res['components'])} | saved: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
