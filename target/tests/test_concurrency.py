"""Concurrent multi-agent coordination: isolation, deterministic order, error re-raise."""

from typing import Any, Dict

from agentic_framework.coordination.coordinator import MultiAgentCoordinator
from agentic_framework.interop.adapters.in_process import InProcessTools
from agentic_framework.interop.ports import LatencyProfile, ToolTransport, ToolError


class _FailingTransport(ToolTransport):
    name = "in_process"

    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        raise ToolError(tool_name, "simulated failure")


def test_concurrent_round_isolated():
    coord = MultiAgentCoordinator(tools=InProcessTools(latency=LatencyProfile.zero()))
    for i in range(4):
        coord.register(f"agent-{i}")
    results = coord.run_round_concurrent("search machine learning")
    assert len(results) == 4
    assert coord.traces_are_isolated()
    for i in range(4):
        ctx = coord.context_of(f"agent-{i}")
        assert len(ctx.traces) == 1
        for trace in ctx.traces.values():
            assert all(n.agent_id == f"agent-{i}" for n in trace.nodes)


def test_concurrent_results_in_registration_order():
    coord = MultiAgentCoordinator(tools=InProcessTools(latency=LatencyProfile.zero()))
    for i in range(5):
        coord.register(f"agent-{i}")
    results = coord.run_round_concurrent("search machine learning")
    assert [r["actor"] for r in results] == [f"agent-{i}" for i in range(5)]


def test_concurrent_worker_exception_reraised():
    coord = MultiAgentCoordinator(tools=_FailingTransport())
    coord.register("agent-x")
    coord.register("agent-y")
    raised = False
    try:
        coord.run_round_concurrent("search machine learning")
    except RuntimeError as exc:
        raised = True
        # both failing actors reported, not just the first
        assert "agent-x" in str(exc) and "agent-y" in str(exc)
    assert raised, "worker exception must propagate, not be silently swallowed"


def test_empty_agent_list():
    coord = MultiAgentCoordinator(tools=InProcessTools(latency=LatencyProfile.zero()))
    assert coord.run_round_concurrent("search x") == []


def test_bus_guard_rejects_concurrent():
    from agentic_framework.platform.events import EventBus
    coord = MultiAgentCoordinator(bus=EventBus(),
                                  tools=InProcessTools(latency=LatencyProfile.zero()))
    coord.register("agent-0")
    raised = False
    try:
        coord.run_round_concurrent("search x")
    except RuntimeError:
        raised = True
    assert raised, "concurrent round must reject a bus-wired coordinator"


if __name__ == "__main__":
    test_concurrent_round_isolated()
    test_concurrent_results_in_registration_order()
    test_concurrent_worker_exception_reraised()
    test_empty_agent_list()
    test_bus_guard_rejects_concurrent()
    print("test_concurrency OK")
