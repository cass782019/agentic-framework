"""provenance — directed provenance graph, captured PER ACTOR.

The legacy modelled this as a process-global singleton (``get_framework`` /
``reset_framework``) with a node stack mutated partly outside a lock (DT-05).
Here every actor owns a :class:`ProvenanceContext`, so concurrent multi-agent
runs cannot collide and there is no global state to reset (AD-02 /
BR-DESCARTAR-001 / closes DT-05).
"""

from .model import EventType, ProvenanceNode, Edge, ExecutionTrace
from .context import ProvenanceContext, NoActiveTraceError

__all__ = [
    "EventType",
    "ProvenanceNode",
    "Edge",
    "ExecutionTrace",
    "ProvenanceContext",
    "NoActiveTraceError",
]
