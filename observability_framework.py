"""
Observability Framework for Agentic Systems

This module implements the observability and provenance layers from the paper:
- Fine-grained execution tracing with directed graph model
- Multi-level semantic logging (token, step, agent levels)
- Structured context exchange and metadata
"""

import json
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Union
from enum import Enum
from dataclasses import dataclass, asdict, field
import threading


class EventType(Enum):
    """Types of events in agentic workflows"""
    AGENT_START = "agent_start"
    AGENT_END = "agent_end"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    REASONING_STEP = "reasoning_step"
    DECISION = "decision"
    ERROR = "error"
    STEP_COMPLETE = "step_complete"


@dataclass
class ProvenanceNode:
    """Node in the provenance graph representing an event"""
    node_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    event_type: EventType = EventType.STEP_COMPLETE
    timestamp: float = field(default_factory=time.time)
    agent_id: str = ""
    action: str = ""  # Semantic action (retrieve, reason, decide)
    input_data: Dict[str, Any] = field(default_factory=dict)
    output_data: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    parent_node_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        d = asdict(self)
        d['event_type'] = self.event_type.value
        d['timestamp_iso'] = datetime.fromtimestamp(self.timestamp).isoformat()
        return d


@dataclass
class ExecutionTrace:
    """Complete execution trace of an agentic workflow"""
    trace_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None
    nodes: List[ProvenanceNode] = field(default_factory=list)
    edges: List[tuple] = field(default_factory=list)  # (source_id, target_id)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_node(self, node: ProvenanceNode) -> None:
        """Add a node to the trace"""
        self.nodes.append(node)

    def add_edge(self, source_id: str, target_id: str) -> None:
        """Add an edge (dependency) between nodes"""
        self.edges.append((source_id, target_id))

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'trace_id': self.trace_id,
            'start_time': self.start_time,
            'end_time': self.end_time,
            'duration_seconds': (self.end_time or time.time()) - self.start_time,
            'num_nodes': len(self.nodes),
            'num_edges': len(self.edges),
            'nodes': [node.to_dict() for node in self.nodes],
            'edges': self.edges,
            'errors': self.errors,
            'metadata': self.metadata,
        }


class ObservabilityFramework:
    """
    Main observability framework for agentic systems.

    Implements:
    - Provenance layer: execution tracing as directed graphs
    - Observability layer: multi-level semantic logging
    - Interoperability layer: structured context exchange
    """

    def __init__(self, framework_id: str = ""):
        self.framework_id = framework_id or f"framework_{str(uuid.uuid4())[:8]}"
        self.traces: Dict[str, ExecutionTrace] = {}
        self.current_trace: Optional[ExecutionTrace] = None
        self.current_node_stack: List[ProvenanceNode] = []
        self.lock = threading.Lock()
        self.log_file: Optional[str] = None

    def set_log_file(self, filepath: str) -> None:
        """Set output file for JSON traces"""
        self.log_file = filepath

    def start_trace(self, trace_id: Optional[str] = None, metadata: Optional[Dict] = None) -> str:
        """Start a new execution trace"""
        trace_id = trace_id or str(uuid.uuid4())[:8]
        self.current_trace = ExecutionTrace(
            trace_id=trace_id,
            metadata=metadata or {}
        )
        self.traces[trace_id] = self.current_trace
        return trace_id

    def end_trace(self) -> Optional[ExecutionTrace]:
        """End current execution trace"""
        if self.current_trace:
            self.current_trace.end_time = time.time()
            trace = self.current_trace
            self.current_trace = None
            self.current_node_stack = []
            return trace
        return None

    def start_step(
        self,
        agent_id: str,
        action: str,
        input_data: Optional[Dict] = None,
        **metadata
    ) -> ProvenanceNode:
        """Start a new step in the workflow"""
        if not self.current_trace:
            raise RuntimeError("No active trace. Call start_trace() first.")

        node = ProvenanceNode(
            event_type=EventType.REASONING_STEP,
            agent_id=agent_id,
            action=action,
            input_data=input_data or {},
            metadata=metadata,
        )

        # Link to parent if there is one
        if self.current_node_stack:
            parent = self.current_node_stack[-1]
            node.parent_node_id = parent.node_id
            self.current_trace.add_edge(parent.node_id, node.node_id)

        with self.lock:
            self.current_trace.add_node(node)
            self.current_node_stack.append(node)

        return node

    def log_step_output(
        self,
        node: ProvenanceNode,
        output_data: Dict[str, Any],
        **metadata
    ) -> None:
        """Log the output/result of a step"""
        node.output_data = output_data
        node.metadata.update(metadata)
        node.event_type = EventType.STEP_COMPLETE

    def end_step(self) -> Optional[ProvenanceNode]:
        """End current step"""
        if self.current_node_stack:
            return self.current_node_stack.pop()
        return None

    def log_tool_call(
        self,
        tool_name: str,
        input_args: Dict[str, Any],
        result: Any = None,
        error: Optional[str] = None,
        **metadata
    ) -> ProvenanceNode:
        """Log a tool invocation"""
        if not self.current_trace:
            raise RuntimeError("No active trace. Call start_trace() first.")

        node = ProvenanceNode(
            event_type=EventType.TOOL_CALL if not error else EventType.ERROR,
            action=f"tool_call:{tool_name}",
            input_data=input_args,
            output_data={'result': result, 'error': error} if error else {'result': result},
            metadata={'tool_name': tool_name, **metadata},
        )

        if self.current_node_stack:
            parent = self.current_node_stack[-1]
            node.parent_node_id = parent.node_id
            self.current_trace.add_edge(parent.node_id, node.node_id)

        with self.lock:
            self.current_trace.add_node(node)

        if error:
            self.current_trace.errors.append({
                'node_id': node.node_id,
                'tool_name': tool_name,
                'error': error,
                'timestamp': node.timestamp,
            })

        return node

    def get_current_trace(self) -> Optional[ExecutionTrace]:
        """Get current active trace"""
        return self.current_trace

    def save_trace(self, trace_id: str, filepath: str) -> None:
        """Save a trace to JSON file"""
        if trace_id not in self.traces:
            raise ValueError(f"Trace {trace_id} not found")

        trace = self.traces[trace_id]
        with open(filepath, 'w') as f:
            json.dump(trace.to_dict(), f, indent=2, default=str)

    def save_all_traces(self, dirpath: str) -> None:
        """Save all traces to JSON files"""
        import os
        os.makedirs(dirpath, exist_ok=True)

        for trace_id, trace in self.traces.items():
            filepath = os.path.join(dirpath, f"trace_{trace_id}.json")
            self.save_trace(trace_id, filepath)


# Global framework instance
_framework_instance: Optional[ObservabilityFramework] = None


def get_framework() -> ObservabilityFramework:
    """Get or create global framework instance"""
    global _framework_instance
    if _framework_instance is None:
        _framework_instance = ObservabilityFramework()
    return _framework_instance


def reset_framework() -> None:
    """Reset global framework instance"""
    global _framework_instance
    _framework_instance = None
