"""Composition root: wire bus + provenance + governance + reliability +
knowledge + improvement, and run queries end-to-end."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..platform.events import Event, EventBus
from ..platform.clock import Clock, FakeClock, RealClock
from ..platform.ids import IdGenerator, DeterministicIds, RandomIds
from ..interop.adapters.in_process import InProcessTools
from ..interop.ports import LatencyProfile, ToolTransport
from ..provenance.context import ProvenanceContext
from ..agents.agent import Agent
from ..governance.policy import PolicyEngine, Rule, DenyTermRule, LengthRule, InjectionPatternRule
from ..reliability.tracker import ReliabilityTracker
from ..knowledge.store import KnowledgeStore
from ..knowledge.publisher import KnowledgePublisher
from ..improvement.loop import ImprovementLoop
from ..a2a.handoff import A2AHandoff


def _default_rules() -> List[Rule]:
    return [DenyTermRule(["forbidden"]), LengthRule(1000), InjectionPatternRule()]


class Application:
    def __init__(self, deterministic: bool = True, store_path: str = ":memory:",
                 rules: Optional[List[Rule]] = None,
                 tools: Optional[ToolTransport] = None) -> None:
        self.bus = EventBus()
        self.clock: Clock = FakeClock() if deterministic else RealClock()
        self.ids: IdGenerator = DeterministicIds() if deterministic else RandomIds()
        self.tools = tools or InProcessTools(latency=LatencyProfile.zero())
        # consumers (subscribe on construction)
        self.store = KnowledgeStore(store_path)
        self.publisher = KnowledgePublisher(self.store, self.bus)
        self.reliability = ReliabilityTracker(self.bus)
        self.improvement = ImprovementLoop(self.bus)
        # governance interceptor
        self.policy = PolicyEngine(rules or _default_rules(), event_bus=self.bus,
                                   clock=self.clock, ids=self.ids)
        # A2A: the worker receiver is registered per-request (any worker name).
        self.a2a = A2AHandoff(self.bus, clock=self.clock, ids=self.ids)
        self._handoff_results: Dict[str, Dict[str, Any]] = {}

    def _run_agent(self, actor: str, query: str, complex_mode: bool) -> Dict[str, Any]:
        """Run one agent with its own provenance context (bus-wired) and persist."""
        prov = ProvenanceContext(actor, clock=self.clock, ids=self.ids, event_bus=self.bus)
        agent = Agent(actor, tools=self.tools, provenance=prov)
        payload = agent.run_complex(query) if complex_mode else agent.run(query)
        trace = prov.traces.get(payload.get("trace_id", ""))
        if trace is not None:
            self.publisher.persist_trace(trace)
        return payload

    def _gated_run(self, actor: str, query: str, complex_mode: bool) -> Dict[str, Any]:
        """Policy gate for THIS actor, then run + persist. Honors the invariant
        that every executing actor is gated (router AND worker go through here)."""
        verdict = self.policy.evaluate({"query": query}, actor=actor)
        if not verdict.allowed:
            return {"status": "blocked", "rule": verdict.rule, "query": query}
        return {"status": "ok", **self._run_agent(actor, query, complex_mode)}

    def process(self, query: str, actor: str = "agent", complex_mode: bool = False) -> Dict[str, Any]:
        """Governance gate → agent (per-actor provenance, bus-wired) → persist."""
        return self._gated_run(actor, query, complex_mode)

    # -- A2A: router gates, then hands off to a worker over the bus ---------- #

    def _worker_receiver(self, to_actor: str, context: Dict[str, Any]) -> Dict[str, Any]:
        for key in ("query", "conv_id", "result_token"):
            if key not in context:
                raise ValueError(f"handoff context must include '{key}'")
        # Worker is gated as the executing actor too (every execution gated).
        result = self._gated_run(to_actor, context["query"], context.get("complex_mode", True))
        # Keyed by a unique per-request token (not conv_id) → no collision even
        # if two calls reuse the same conv_id.
        self._handoff_results[context["result_token"]] = result
        return {"status": result.get("status", "error"), "trace_id": result.get("trace_id"),
                "rule": result.get("rule")}

    def process_with_handoff(self, query: str, conv_id: str = "conv-1",
                             sender: str = "router", worker: str = "worker",
                             complex_mode: bool = True) -> Dict[str, Any]:
        """Router gates the query, then hands off to a worker agent over the event
        bus (A2A); the worker re-gates as the executing actor. HandoffRequested/
        Completed are journaled to the outbox.

        Note: ``complex_mode`` defaults to True here (vs False in ``process``) —
        the handoff demo exercises the complex workflow. Single-threaded: the
        in-process EventBus is SYNCHRONOUS, so ``a2a.request`` fully dispatches
        the handoff (worker runs, result stored under a unique token) before
        returning. For parallelism use separate Application instances."""
        if not worker:
            raise ValueError("worker actor name must be non-empty")
        verdict = self.policy.evaluate({"query": query}, actor=sender)
        if not verdict.allowed:
            return {"status": "blocked", "by": "router", "rule": verdict.rule, "query": query}
        # Register the generic worker receiver for THIS worker name (idempotent),
        # so any worker — not only the default — actually receives the handoff.
        self.a2a.register_receiver(worker, self._worker_receiver)
        token = self.ids.new("ho-")
        try:
            event_id = self.a2a.request(
                conv_id, sender, worker,
                {"query": query, "conv_id": conv_id, "complex_mode": complex_mode,
                 "result_token": token})
            if token not in self._handoff_results:
                # Worker handler raised → routed to DLQ. Match THIS request's
                # event_id; report the FIRST matching error (root cause).
                dl = [d for d in self.bus.dead_letters if d.event.event_id == event_id]
                return {"status": "failed", "handoff": f"{sender}->{worker}",
                        "error": dl[0].error if dl else "handoff did not complete"}
            result = self._handoff_results.get(token, {})
            out = {**result, "handoff": f"{sender}->{worker}"}
            if result.get("status") == "blocked":
                out["by"] = "worker"
            return out
        finally:
            self._handoff_results.pop(token, None)  # guarantee no stale token

    def run_batch(self, queries: List[str], complex_mode: bool = False) -> List[Dict[str, Any]]:
        results = [self.process(q, complex_mode=complex_mode) for q in queries]
        # signal the improvement loop with an experiment summary
        summary = {"tests": {"batch": {"by_transport": {self.tools.name: {
            "framework_avg_time": 0.0, "framework_time_std": 0.0}}}},
            "processed": len(results),
            "blocked": sum(1 for r in results if r["status"] == "blocked")}
        self.bus.publish(Event(event_id=self.ids.new("evt-"), type="ExperimentCompleted",
                               actor="app", payload={"summary": summary},
                               occurred_at=self.clock.now()))
        return results

    def snapshot(self) -> Dict[str, Any]:
        return {
            "reliability": self.reliability.snapshot(),
            "improvement": self.improvement.propose(),
            "traces_persisted": self.store.count("traces"),
            "nodes_persisted": self.store.count("provenance_nodes"),
            "outbox_events": self.store.count("event_outbox"),
        }

    def close(self) -> None:
        self.store.close()
