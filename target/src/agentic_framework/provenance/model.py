"""Provenance data model: the directed graph of execution events.

Append-only by design (no in-place mutation of recorded nodes) — mirrors the
legacy semantics and keeps runs reproducible.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class EventType(str, Enum):
    """Semantic event vocabulary.

    Emitted today: REASONING_STEP, STEP_COMPLETE, TOOL_CALL, ERROR (see
    provenance.context). AGENT_START/AGENT_END/TOOL_RESULT/DECISION are RESERVED
    extension points, not yet emitted — do not branch on or serialize them as if
    the agent produced them. Kept for forward-compat with the paper's vocabulary.
    """

    AGENT_START = "agent_start"
    AGENT_END = "agent_end"
    REASONING_STEP = "reasoning_step"
    STEP_COMPLETE = "step_complete"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    DECISION = "decision"
    ERROR = "error"


@dataclass
class ProvenanceNode:
    node_id: str
    event_type: EventType
    agent_id: str
    action: str = ""
    transport: Optional[str] = None  # in_process | mcp (BR-MIGRAR-009)
    input_data: Dict[str, Any] = field(default_factory=dict)
    output_data: Dict[str, Any] = field(default_factory=dict)
    parent_node_id: Optional[str] = None
    is_error: bool = False
    error: Optional[str] = None
    decision_point: bool = False
    ts_epoch: float = 0.0
    ts_iso: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "event_type": self.event_type.value,
            "agent_id": self.agent_id,
            "action": self.action,
            "transport": self.transport,
            "input_data": self.input_data,
            "output_data": self.output_data,
            "parent_node_id": self.parent_node_id,
            "is_error": self.is_error,
            "error": self.error,
            "decision_point": self.decision_point,
            "timestamp": self.ts_epoch,
            "timestamp_iso": self.ts_iso,
        }


@dataclass
class Edge:
    parent_id: str
    child_id: str

    def to_tuple(self) -> Tuple[str, str]:
        return (self.parent_id, self.child_id)


@dataclass
class ExecutionTrace:
    trace_id: str
    actor_id: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    nodes: List[ProvenanceNode] = field(default_factory=list)
    edges: List[Edge] = field(default_factory=list)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    start_time: float = 0.0
    end_time: Optional[float] = None

    @property
    def duration_seconds(self) -> float:
        end = self.end_time if self.end_time is not None else self.start_time
        return end - self.start_time

    def add_node(self, node: ProvenanceNode) -> None:
        self.nodes.append(node)

    def add_edge(self, parent_id: str, child_id: str) -> None:
        self.edges.append(Edge(parent_id, child_id))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "actor_id": self.actor_id,
            "metadata": self.metadata,
            "num_nodes": len(self.nodes),
            "num_edges": len(self.edges),
            "duration_seconds": self.duration_seconds,
            "errors": self.errors,
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_tuple() for e in self.edges],
        }
