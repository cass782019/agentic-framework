"""PT-007: per-actor provenance isolation (closes DT-05 / RISK-002)."""

from agentic_framework.coordination.coordinator import MultiAgentCoordinator
from agentic_framework.interop.adapters.in_process import InProcessTools
from agentic_framework.interop.ports import LatencyProfile


def test_concurrent_agents_isolated():
    coord = MultiAgentCoordinator(tools=InProcessTools(latency=LatencyProfile.zero()))
    coord.register("agent-a")
    coord.register("agent-b")
    coord.run_round("search machine learning")
    assert coord.traces_are_isolated()
    # each context only holds its own actor's nodes
    for actor in ("agent-a", "agent-b"):
        ctx = coord.context_of(actor)
        for trace in ctx.traces.values():
            assert trace.actor_id == actor
            assert all(n.agent_id == actor for n in trace.nodes)


if __name__ == "__main__":
    test_concurrent_agents_isolated()
    print("test_isolation OK")
