"""The single agent. Baseline = no provenance; framework = provenance attached.

Business logic lives here exactly once. Every tool exchange goes through
``_call_tool`` (traced when instrumented — RN-13/BR-MIGRAR-009). Steps are
wrapped by ``_step`` which only emits provenance when a context is attached, so
the *logic* is identical between baseline and framework (RN-01/RN-12).
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from ..interop.ports import ToolTransport
from ..interop.adapters.in_process import InProcessTools
from ..interop.tools import (
    TOOL_SEARCH_DATABASE,
    TOOL_EXTRACT_ENTITIES,
    TOOL_RANK_RESULTS,
)
from ..provenance.context import ProvenanceContext

MAX_QUERY_LEN = 1000


class Agent:
    def __init__(self, agent_id: str = "agent", tools: Optional[ToolTransport] = None,
                 provenance: Optional[ProvenanceContext] = None) -> None:
        self.agent_id = agent_id
        self.tools = tools or InProcessTools()
        self.prov = provenance  # None => baseline; set => framework

    @property
    def instrumented(self) -> bool:
        return self.prov is not None

    # -- instrumentation seams (no-ops when baseline) ----------------------- #

    def _call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        result = self.tools.call_tool(tool_name, arguments)
        if self.prov is not None:
            self.prov.log_tool_call(tool_name, arguments, result=result, transport=self.tools.name)
        return result

    @contextmanager
    def _step(self, action: str, input_data: Dict[str, Any], decision_point: bool = False):
        if self.prov is not None:
            self.prov.start_step(action, input_data, decision_point=decision_point)
        outputs: Dict[str, Any] = {}
        try:
            yield outputs
        finally:
            if self.prov is not None:
                self.prov.log_step_output(outputs)
                self.prov.end_step()

    # -- simple workflow (5 steps) ------------------------------------------ #

    def run(self, query: str) -> Dict[str, Any]:
        trace_id = self.prov.start_trace({"agent_id": self.agent_id, "task": "query_processing"}) if self.prov else None
        try:
            with self._step("parse_query", {"query": query}) as out:
                parsed = self._parse_query(query)
                out.update({"parsed_query": parsed["text"], "length": parsed["length"]})

            with self._step("extract_entities", {"text": parsed["text"]}) as out:
                entities = self._call_tool(TOOL_EXTRACT_ENTITIES, {"text": parsed["text"]})
                out["entities_found"] = len(entities["entities"])

            with self._step("search_database", {"query": parsed["text"]}) as out:
                term = parsed["text"].split()[0] if parsed["text"] else "default"
                search = self._call_tool(TOOL_SEARCH_DATABASE, {"query": term})
                out["results_found"] = search.get("total", 0)

            with self._step("rank_results", {"criteria": "relevance"}) as out:
                ranked = self._call_tool(TOOL_RANK_RESULTS,
                                         {"results": search.get("results", []), "criteria": "relevance"})
                out["ranked_count"] = len(ranked)

            with self._step("format_response", {"ranked_count": len(ranked)}) as out:
                response = self._format_response(ranked)
                out["formatted"] = True

            return self._finish({"query": query, "response": response, "steps_executed": 5}, trace_id)
        except Exception as exc:  # noqa: BLE001 - record then re-raise (RN-12)
            self._fail(query, exc)
            raise

    # -- complex workflow (7 steps, decision point) ------------------------- #

    def run_complex(self, query: str) -> Dict[str, Any]:
        trace_id = self.prov.start_trace({"agent_id": self.agent_id, "task": "complex_query_processing"}) if self.prov else None
        try:
            with self._step("validate_query", {"query": query}) as out:
                valid = self._validate_query(query)
                out["is_valid"] = valid
            if not valid:
                return self._finish(
                    {"query": query, "response": {"status": "error", "message": "Invalid query"},
                     "steps_executed": 1}, trace_id)

            with self._step("classify_query", {"query": query}, decision_point=True) as out:
                qtype = self._classify_query(query)
                out["query_type"] = qtype

            with self._step(f"handle_{qtype}_query", {"query": query, "type": qtype}) as out:
                results = self._handle(qtype, query)
                out["branch_type"] = qtype
                out["results_found"] = bool(results)

            with self._step("aggregate_results", {"result_keys": list(results.keys())}) as out:
                aggregated = dict(results)
                out["aggregation_keys"] = len(aggregated)

            with self._step("calculate_confidence", {"aggregated_keys": len(aggregated)}) as out:
                confidence = self._calculate_confidence(aggregated)
                out["confidence_score"] = confidence

            with self._step("format_response", {"confidence": confidence}) as out:
                response = {"status": "success", "confidence": confidence, "results": aggregated}
                out["formatted"] = True

            return self._finish(
                {"query": query, "query_type": qtype, "response": response,
                 "confidence": confidence, "steps_executed": 7}, trace_id)
        except Exception as exc:  # noqa: BLE001
            self._fail(query, exc)
            raise

    # -- trace finalization ------------------------------------------------- #

    def _finish(self, payload: Dict[str, Any], trace_id: Optional[str]) -> Dict[str, Any]:
        if self.prov is not None:
            trace = self.prov.end_trace()
            payload["trace_id"] = trace_id
            payload["trace_nodes"] = len(trace.nodes) if trace else 0
            payload["trace_edges"] = len(trace.edges) if trace else 0
        return payload

    def _fail(self, query: str, exc: Exception) -> None:
        if self.prov is not None:
            try:
                self.prov.log_tool_call("workflow", {"query": query},
                                        error=str(exc), transport=self.tools.name)
            except Exception:  # never mask the original error
                pass
            self.prov.end_trace()

    # -- pure business logic (identical baseline/framework) ----------------- #

    @staticmethod
    def _parse_query(query: str) -> Dict[str, Any]:
        return {"text": query.lower().strip(), "length": len(query)}

    @staticmethod
    def _format_response(results: List[Dict]) -> Dict[str, Any]:
        return {"status": "success", "count": len(results), "items": results[:2]}

    @staticmethod
    def _validate_query(query: str) -> bool:
        return 0 < len(query) < MAX_QUERY_LEN

    @staticmethod
    def _classify_query(query: str) -> str:
        q = query.lower()
        if "search" in q:
            return "search"
        if "entity" in q or "who" in q:
            return "entity"
        return "general"

    def _handle(self, qtype: str, query: str) -> Dict[str, Any]:
        if qtype == "search":
            return self._call_tool(TOOL_SEARCH_DATABASE, {"query": query})
        if qtype == "entity":
            entities = self._call_tool(TOOL_EXTRACT_ENTITIES, {"text": query})
            return {"entities": entities["entities"]}
        results = self._call_tool(TOOL_SEARCH_DATABASE, {"query": query})
        entities = self._call_tool(TOOL_EXTRACT_ENTITIES, {"text": query})
        return {"results": results["results"], "entities": entities["entities"]}

    @staticmethod
    def _calculate_confidence(results: Dict[str, Any]) -> float:
        if "results" in results and len(results["results"]) > 0:
            return results["results"][0].get("score", 0.5)
        return 0.3
