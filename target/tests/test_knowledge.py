"""Knowledge store + publisher: persist trace, journal events to outbox."""

from agentic_framework.knowledge.store import KnowledgeStore
from agentic_framework.knowledge.publisher import KnowledgePublisher
from agentic_framework.platform.events import EventBus
from agentic_framework.platform.clock import FakeClock
from agentic_framework.platform.ids import DeterministicIds
from agentic_framework.provenance.context import ProvenanceContext
from agentic_framework.agents.agent import Agent
from agentic_framework.interop.adapters.in_process import InProcessTools
from agentic_framework.interop.ports import LatencyProfile


def test_persist_trace_and_outbox():
    bus = EventBus()
    store = KnowledgeStore(":memory:")
    pub = KnowledgePublisher(store, bus)
    prov = ProvenanceContext("a", FakeClock(), DeterministicIds(), event_bus=bus)
    agent = Agent("a", tools=InProcessTools(latency=LatencyProfile.zero()), provenance=prov)

    payload = agent.run("search machine learning")
    trace = prov.traces[payload["trace_id"]]
    pub.persist_trace(trace)

    assert store.count("traces") == 1
    assert store.count("provenance_nodes") == len(trace.nodes) > 0
    # TraceEnded was journaled to the outbox by the publisher
    assert store.count("event_outbox") >= 1
    assert any(e["type"] == "TraceEnded" for e in store.unpublished())
    store.close()


if __name__ == "__main__":
    test_persist_trace_and_outbox()
    print("test_knowledge OK")
