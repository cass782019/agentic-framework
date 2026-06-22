"""PT-001: baseline <-> framework business-logic parity (BR-MIGRAR-001)."""

from agentic_framework.agents.agent import Agent
from agentic_framework.interop.adapters.in_process import InProcessTools
from agentic_framework.interop.ports import LatencyProfile
from agentic_framework.provenance.context import ProvenanceContext
from agentic_framework.platform.clock import FakeClock
from agentic_framework.platform.ids import DeterministicIds


def _tools():
    return InProcessTools(latency=LatencyProfile.zero())


def _strip(payload):
    return {k: v for k, v in payload.items()
            if k not in ("trace_id", "trace_nodes", "trace_edges")}


def test_simple_parity():
    tools = _tools()
    base = Agent("baseline", tools=tools)
    fw = Agent("framework", tools=tools,
               provenance=ProvenanceContext("framework", FakeClock(), DeterministicIds()))
    q = "search machine learning"
    assert _strip(base.run(q)) == _strip(fw.run(q))


def test_complex_parity_and_invalid():
    tools = _tools()
    base = Agent("baseline", tools=tools)
    fw = Agent("framework", tools=tools,
               provenance=ProvenanceContext("framework", FakeClock(), DeterministicIds()))
    for q in ("who is Alan Turing", "search frameworks", "general inquiry"):
        assert _strip(base.run_complex(q)) == _strip(fw.run_complex(q))
    # invalid query: both reject identically, steps_executed == 1
    rb, rf = base.run_complex(""), fw.run_complex("")
    assert rb["response"]["status"] == rf["response"]["status"] == "error"
    assert rb["steps_executed"] == rf["steps_executed"] == 1


if __name__ == "__main__":
    test_simple_parity()
    test_complex_parity_and_invalid()
    print("test_parity OK")
