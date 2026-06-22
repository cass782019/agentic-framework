"""Experiment runner: baseline x framework, across transports and repeats.

Deterministic mode (FakeClock + DeterministicIds) makes trace structure
reproducible — the parity oracle. Wall time (perf_counter) is the measured
overhead. The default suite is the COMPREHENSIVE one (exercises the error
scenario — GAP-04). Each framework run gets its own ProvenanceContext
(per-actor isolation — closes DT-05).
"""

from __future__ import annotations

import argparse
import os
import time
from typing import Any, Dict, List, Optional

from ..platform.clock import FakeClock, RealClock
from ..platform.ids import DeterministicIds, RandomIds
from ..interop.factory import get_transport
from ..interop.ports import ToolTransport, ToolError, LatencyProfile
from ..provenance.context import ProvenanceContext
from ..agents.agent import Agent
from .scenarios import get_comprehensive_scenarios, TestScenario
from .metrics import MetricsCollector, expected_nodes


class _FailingTransport(ToolTransport):
    name = "in_process"

    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        raise ToolError(tool_name, "simulated tool failure (--simulate-tool-failure)")


def _mk_provenance(actor_id: str, deterministic: bool) -> ProvenanceContext:
    if deterministic:
        return ProvenanceContext(actor_id, clock=FakeClock(), ids=DeterministicIds())
    return ProvenanceContext(actor_id, clock=RealClock(), ids=RandomIds())


def _run_one(agent: Agent, scenario: TestScenario, query: str) -> Dict[str, Any]:
    return agent.run_complex(query) if scenario.complex_mode else agent.run(query)


def run_experiments(
    transports: List[str],
    repeats: int = 3,
    scenarios: Optional[List[TestScenario]] = None,
    deterministic: bool = True,
    latency: Optional[LatencyProfile] = None,
    failing: bool = False,
    collector: Optional[MetricsCollector] = None,
) -> MetricsCollector:
    scenarios = scenarios if scenarios is not None else get_comprehensive_scenarios()
    collector = collector or MetricsCollector()

    for kind in transports:
        try:
            tools: ToolTransport = _FailingTransport() if failing else get_transport(kind, latency=latency)
            tools.start()
        except (ToolError, ValueError) as exc:
            print(f"[skip transport '{kind}'] {exc}")
            continue
        try:
            for scenario in scenarios:
                for r in range(repeats):
                    for qi, query in enumerate(scenario.get_queries()):
                        _run_pair(collector, scenario, query, qi, tools, kind, r, deterministic)
        finally:
            tools.stop()
    return collector


def _run_pair(collector: MetricsCollector, scenario: TestScenario, query: str, query_index: int,
              tools: ToolTransport, transport: str, sample_index: int, deterministic: bool) -> None:
    # Pairing key = (unit, sample_index). Encode the query POSITION, not just its
    # text, so duplicate query strings within a scenario (likely once real flow
    # data feeds the workload) don't collapse to one key and mispair
    # baseline<->framework.
    unit = f"{query_index}|{query}"
    # baseline (no provenance)
    base = Agent("baseline", tools=tools, provenance=None)
    t0 = time.perf_counter()
    try:
        pb = _run_one(base, scenario, query)
        collector.record_execution(
            test_name=scenario.name, agent_type="baseline", transport=transport,
            sample_index=sample_index, unit=unit, execution_time=time.perf_counter() - t0,
            steps_executed=pb["steps_executed"], errors=0, success=True)
    except Exception:  # RF-05: count and continue
        collector.record_execution(
            test_name=scenario.name, agent_type="baseline", transport=transport,
            sample_index=sample_index, unit=unit, execution_time=time.perf_counter() - t0,
            steps_executed=0, errors=1, success=False)

    # framework (own provenance context = per-actor isolation)
    prov = _mk_provenance("framework", deterministic)
    fw = Agent("framework", tools=tools, provenance=prov)
    t0 = time.perf_counter()
    try:
        pf = _run_one(fw, scenario, query)
        trace = prov.traces.get(pf.get("trace_id", ""))
        n_err = len(trace.errors) if trace else 0
        collector.record_execution(
            test_name=scenario.name, agent_type="framework", transport=transport,
            sample_index=sample_index, unit=unit, execution_time=time.perf_counter() - t0,
            steps_executed=pf["steps_executed"], trace_nodes=pf.get("trace_nodes", 0),
            trace_edges=pf.get("trace_edges", 0), expected_nodes=expected_nodes(pf),
            debug_localization_cost=1 + n_err, errors=n_err, success=True)
    except Exception:  # framework path failed (e.g. failing transport)
        collector.record_execution(
            test_name=scenario.name, agent_type="framework", transport=transport,
            sample_index=sample_index, unit=unit, execution_time=time.perf_counter() - t0,
            steps_executed=0, errors=1, success=False)


def _resolve(choice: str) -> List[str]:
    return ["in_process", "mcp"] if choice == "both" else [choice]


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="agentic-framework v2 evaluation runner")
    p.add_argument("--transport", choices=["in_process", "mcp", "both"], default="in_process",
                   help="tool transport (default: in_process — the dep-free oracle)")
    p.add_argument("--repeats", type=int, default=3, help="repetitions per condition (default 3)")
    p.add_argument("--simulate-tool-failure", action="store_true",
                   help="force tool failures to demonstrate RF-05 error capture, then exit")
    p.add_argument("--fast", action="store_true", help="zero simulated latency (fast deterministic run)")
    p.add_argument("--workload", choices=["synthetic", "real"], default="synthetic",
                   help="real = stratified sample of the SFDC flow dataset (feature 002)")
    p.add_argument("--data", default=os.path.join("..", "dados", "sfdc_flow_data.csv"),
                   help="CSV path for --workload real")
    p.add_argument("--seed", type=int, default=20260622, help="deterministic sampling seed")
    p.add_argument("--out", default=os.path.join("results", "metrics_summary.json"))
    args = p.parse_args(argv)

    latency = LatencyProfile.zero() if args.fast else None

    # --simulate-tool-failure is a self-contained demo that exits; handle it
    # BEFORE building any real workload (don't stream the CSV needlessly).
    if args.simulate_tool_failure:
        c = run_experiments(["in_process"], repeats=1, deterministic=True, failing=True)
        n = len([e for e in c.executions if e.errors > 0])
        print(f"[--simulate-tool-failure] suite completed; {n} executions captured an error, none aborted.")
        return 0

    scenarios: Optional[List[TestScenario]] = None
    if args.workload == "real":
        if not os.path.exists(args.data):
            print(f"error: --workload real needs the SFDC CSV at {args.data!r}; not found "
                  f"(pass --data <path>, or run from the target/ directory).")
            return 1
        from .dataset import stratified_sample, build_real_scenarios
        sample = stratified_sample(args.data, seed=args.seed)
        scenarios = build_real_scenarios(sample, salt="salt-2026-06-22")

    transports = _resolve(args.transport)
    print(f"agentic-framework v2 — transports={transports} repeats={args.repeats} workload={args.workload}")
    collector = run_experiments(transports, repeats=args.repeats, scenarios=scenarios,
                                deterministic=True, latency=latency)
    summary = collector.export_to_json(args.out)
    print(f"  executions: {len(collector.executions)} | tests: {list(summary['tests'])}")
    print(f"  saved: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
