"""ProvenanceContext — per-actor instrumentation API (no global singleton).

One instance per actor/agent. Dependencies (clock, id generator, optional event
bus) are injected — OO+DI core. When an event bus is provided, lifecycle events
are published so the async edges (coordination, knowledge, governance) can react
without the core knowing about them.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from ..platform.clock import Clock, FakeClock, iso_from_epoch
from ..platform.ids import IdGenerator, DeterministicIds
from ..platform.events import Event, EventBus
from .model import EventType, ProvenanceNode, ExecutionTrace


class NoActiveTraceError(RuntimeError):
    """Raised when instrumentation is called without an active trace."""


class ProvenanceContext:
    def __init__(
        self,
        actor_id: str,
        clock: Optional[Clock] = None,
        ids: Optional[IdGenerator] = None,
        event_bus: Optional[EventBus] = None,
    ) -> None:
        self.actor_id = actor_id
        self._clock: Clock = clock or FakeClock()
        self._ids: IdGenerator = ids or DeterministicIds()
        self._bus = event_bus
        self._current: Optional[ExecutionTrace] = None
        self._stack: List[ProvenanceNode] = []
        self.traces: Dict[str, ExecutionTrace] = {}

    # -- lifecycle ---------------------------------------------------------- #

    def start_trace(self, metadata: Optional[Dict[str, Any]] = None) -> str:
        trace_id = self._ids.new("trace-")
        self._current = ExecutionTrace(
            trace_id=trace_id,
            actor_id=self.actor_id,
            metadata=metadata or {},
            start_time=self._clock.now(),
        )
        self._stack = []
        self.traces[trace_id] = self._current
        self._emit("TraceStarted", {"trace_id": trace_id, "metadata": metadata or {}})
        return trace_id

    def end_trace(self) -> Optional[ExecutionTrace]:
        if self._current is None:
            return None
        trace = self._current
        trace.end_time = self._clock.now()
        self._stack = []
        self._current = None
        self._emit("TraceEnded", {"trace_id": trace.trace_id, "duration": trace.duration_seconds})
        return trace

    @property
    def current_trace(self) -> Optional[ExecutionTrace]:
        return self._current

    # -- steps -------------------------------------------------------------- #

    def start_step(self, action: str, input_data: Optional[Dict[str, Any]] = None,
                   decision_point: bool = False) -> ProvenanceNode:
        trace = self._require_trace()
        node = self._mk_node(EventType.REASONING_STEP, action=action,
                             input_data=input_data or {}, decision_point=decision_point)
        self._link_to_parent(trace, node)
        trace.add_node(node)
        self._stack.append(node)
        self._emit("NodeRecorded", {"trace_id": trace.trace_id, "node_id": node.node_id,
                                    "event_type": node.event_type.value})
        return node

    def log_step_output(self, output_data: Dict[str, Any], step_number: Optional[int] = None) -> None:
        self._require_trace()
        if not self._stack:
            raise NoActiveTraceError("log_step_output called with empty step stack")
        node = self._stack[-1]
        node.output_data = {**node.output_data, **output_data}
        if step_number is not None:
            node.output_data["step_number"] = step_number
        node.event_type = EventType.STEP_COMPLETE

    def end_step(self) -> Optional[ProvenanceNode]:
        if not self._stack:
            return None
        return self._stack.pop()

    # -- tool exchange (BR-MIGRAR-009 / RN-13) ------------------------------ #

    def log_tool_call(self, tool_name: str, input_args: Dict[str, Any],
                      result: Any = None, error: Optional[str] = None,
                      transport: Optional[str] = None) -> ProvenanceNode:
        """Record one interop exchange as a node. Error (tool OR transport) →
        ERROR node + trace.errors, without aborting (RN-10/RN-14)."""
        trace = self._require_trace()
        if error is not None:
            node = self._mk_node(EventType.ERROR, action=tool_name,
                                 input_data=input_args, transport=transport)
            node.is_error = True
            node.error = error
        else:
            node = self._mk_node(EventType.TOOL_CALL, action=tool_name,
                                 input_data=input_args,
                                 output_data={"result": result}, transport=transport)
        self._link_to_parent(trace, node)
        trace.add_node(node)
        if error is not None:
            trace.errors.append({"node_id": node.node_id, "tool_name": tool_name,
                                 "error": error, "transport": transport})
            self._emit("ErrorRecorded", {"trace_id": trace.trace_id, "node_id": node.node_id,
                                         "error": error})
        else:
            self._emit("NodeRecorded", {"trace_id": trace.trace_id, "node_id": node.node_id,
                                        "event_type": node.event_type.value, "transport": transport})
        return node

    # -- persistence -------------------------------------------------------- #

    def save_trace(self, trace_id: str, path: str) -> None:
        if trace_id not in self.traces:
            raise ValueError(f"Trace {trace_id} not found")
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.traces[trace_id].to_dict(), fh, indent=2, default=str)

    # -- helpers ------------------------------------------------------------ #

    def _require_trace(self) -> ExecutionTrace:
        if self._current is None:
            raise NoActiveTraceError("No active trace. Call start_trace() first.")
        return self._current

    def _mk_node(self, event_type: EventType, action: str = "",
                 input_data: Optional[Dict[str, Any]] = None,
                 output_data: Optional[Dict[str, Any]] = None,
                 transport: Optional[str] = None,
                 decision_point: bool = False) -> ProvenanceNode:
        # Capture the instant ONCE; derive iso from the same epoch so the two
        # timestamp fields never disagree (FakeClock.now() mutates state).
        epoch = self._clock.now()
        return ProvenanceNode(
            node_id=self._ids.new("node-"),
            event_type=event_type,
            agent_id=self.actor_id,
            action=action,
            transport=transport,
            input_data=input_data or {},
            output_data=output_data or {},
            decision_point=decision_point,
            ts_epoch=epoch,
            ts_iso=iso_from_epoch(epoch),
        )

    def _link_to_parent(self, trace: ExecutionTrace, node: ProvenanceNode) -> None:
        if self._stack:
            parent = self._stack[-1]
            node.parent_node_id = parent.node_id
            trace.add_edge(parent.node_id, node.node_id)

    def _emit(self, event_type: str, payload: Dict[str, Any]) -> None:
        if self._bus is None:
            return
        self._bus.publish(Event(
            event_id=self._ids.new("evt-"),
            type=event_type,
            actor=self.actor_id,
            payload=payload,
            occurred_at=self._clock.now(),
        ))
