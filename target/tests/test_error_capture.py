"""PT-003: error (tool/transport) -> ERROR node + trace.errors, no abort (RN-14)."""

from typing import Any, Dict

from agentic_framework.agents.agent import Agent
from agentic_framework.interop.ports import ToolTransport, ToolError
from agentic_framework.provenance.context import ProvenanceContext
from agentic_framework.provenance.model import EventType
from agentic_framework.platform.clock import FakeClock
from agentic_framework.platform.ids import DeterministicIds


class FailingTransport(ToolTransport):
    name = "in_process"

    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        raise ToolError(tool_name, "simulated failure")


def test_error_becomes_node_and_suite_continues():
    prov = ProvenanceContext("framework", FakeClock(), DeterministicIds())
    fw = Agent("framework", tools=FailingTransport(), provenance=prov)
    raised = False
    try:
        fw.run("search x")
    except ToolError:
        raised = True
    assert raised  # the run itself surfaces the error...
    # ...but it was recorded as an ERROR node in trace.errors before re-raise.
    trace = next(iter(prov.traces.values()))
    assert any(n.event_type == EventType.ERROR for n in trace.nodes)
    assert len(trace.errors) >= 1
    assert trace.errors[0]["transport"] == "in_process"


def test_runner_continues_on_failure():
    from agentic_framework.evaluation.runner import run_experiments
    c = run_experiments(["in_process"], repeats=1, failing=True)
    # suite completed (executions recorded) despite every tool failing
    assert len(c.executions) > 0
    assert any(e.errors > 0 for e in c.executions)


if __name__ == "__main__":
    test_error_becomes_node_and_suite_continues()
    test_runner_continues_on_failure()
    print("test_error_capture OK")
