"""Multi-agent coordinator. Each agent isolated by its own ProvenanceContext."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..platform.clock import FakeClock
from ..platform.ids import DeterministicIds
from ..platform.events import EventBus
from ..provenance.context import ProvenanceContext
from ..interop.ports import ToolTransport
from ..interop.adapters.in_process import InProcessTools
from ..agents.agent import Agent


@dataclass
class MultiAgentCoordinator:
    """Runs several agents over a workload with per-actor isolation.

    No shared global provenance — each registered agent gets its own context.
    This is what makes concurrent coordination safe (the legacy singleton could
    not). Deterministic by default for reproducible coordination.
    """

    bus: Optional[EventBus] = None
    tools: ToolTransport = field(default_factory=InProcessTools)
    deterministic: bool = True
    _agents: Dict[str, Agent] = field(default_factory=dict)
    _contexts: Dict[str, ProvenanceContext] = field(default_factory=dict)

    def register(self, actor_id: str) -> Agent:
        ctx = ProvenanceContext(actor_id, clock=FakeClock(), ids=DeterministicIds(),
                                event_bus=self.bus) if self.deterministic else ProvenanceContext(actor_id, event_bus=self.bus)
        agent = Agent(actor_id, tools=self.tools, provenance=ctx)
        self._agents[actor_id] = agent
        self._contexts[actor_id] = ctx
        return agent

    def run_round(self, query: str, complex_mode: bool = False) -> List[Dict[str, Any]]:
        """Each registered agent processes the query independently (sequential)."""
        results = []
        for actor_id, agent in self._agents.items():
            payload = agent.run_complex(query) if complex_mode else agent.run(query)
            results.append({"actor": actor_id, **payload})
        return results

    def run_round_concurrent(self, query: str, complex_mode: bool = False) -> List[Dict[str, Any]]:
        """Run all agents in parallel threads. Safe because each agent owns its
        provenance context (no shared mutable state) and the in-process tools are
        stateless — this is what the legacy global singleton could not do (DT-05).

        Results are returned in REGISTRATION order (indexed slots), not thread
        completion order, so the deterministic contract holds. Worker exceptions
        are captured and ALL failing actors are reported in the re-raised error
        (the first is chained) — never a silent partial result.

        Requires ``event_bus=None`` (the in-process bus is single-threaded and
        not safe under concurrent publish); enforced below.
        """
        import threading

        if self.bus is not None:
            raise RuntimeError(
                "run_round_concurrent requires a coordinator with event_bus=None "
                "(the in-process EventBus is single-threaded). Use run_round for bus-wired flows.")

        items = list(self._agents.items())
        results: List[Optional[Dict[str, Any]]] = [None] * len(items)
        errors: List[Optional[tuple]] = [None] * len(items)

        def _work(idx: int, actor_id: str, agent: Agent) -> None:
            try:
                payload = agent.run_complex(query) if complex_mode else agent.run(query)
                results[idx] = {"actor": actor_id, **payload}
            except Exception as exc:  # capture; re-raised after join
                errors[idx] = (actor_id, exc)

        threads = [threading.Thread(target=_work, args=(i, a, ag))
                   for i, (a, ag) in enumerate(items)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        failed = [e for e in errors if e is not None]
        if failed:
            names = ", ".join(actor for actor, _ in failed)
            first_actor, first_exc = failed[0]
            raise RuntimeError(
                f"{len(failed)} agent(s) failed in concurrent round: [{names}]; "
                f"first: '{first_actor}': {first_exc}") from first_exc
        return [r for r in results if r is not None]

    def context_of(self, actor_id: str) -> ProvenanceContext:
        return self._contexts[actor_id]

    def traces_are_isolated(self) -> bool:
        """Isolation proof: every actor's traces contain ONLY that actor's nodes.

        Each context has its own deterministic id counter (ids may repeat across
        actors — that's fine), so isolation is about STATE: no context holds a
        trace or node authored by another actor.
        """
        for actor_id, ctx in self._contexts.items():
            for trace in ctx.traces.values():
                if trace.actor_id != actor_id:
                    return False
                if any(node.agent_id != actor_id for node in trace.nodes):
                    return False
        return True
