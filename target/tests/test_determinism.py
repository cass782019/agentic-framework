"""PT-008: deterministic mode produces byte-identical traces (parity oracle)."""

import json

from agentic_framework.agents.agent import Agent
from agentic_framework.interop.adapters.in_process import InProcessTools
from agentic_framework.interop.ports import LatencyProfile
from agentic_framework.provenance.context import ProvenanceContext
from agentic_framework.platform.clock import FakeClock
from agentic_framework.platform.ids import DeterministicIds


def _run_once(query: str) -> str:
    prov = ProvenanceContext("framework", FakeClock(), DeterministicIds())
    agent = Agent("framework", tools=InProcessTools(latency=LatencyProfile.zero()), provenance=prov)
    payload = agent.run_complex(query)
    trace = prov.traces[payload["trace_id"]]
    return json.dumps(trace.to_dict(), sort_keys=True, default=str)


def test_two_runs_identical():
    a = _run_once("search for machine learning frameworks")
    b = _run_once("search for machine learning frameworks")
    assert a == b, "deterministic mode must yield identical traces"


if __name__ == "__main__":
    test_two_runs_identical()
    print("test_determinism OK")
