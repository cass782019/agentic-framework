"""
Framework-Enhanced Agent Implementation

This agent uses the observability framework to capture:
- Fine-grained execution traces (provenance layer)
- Multi-level semantic logging (observability layer)
- Structured context exchange (interoperability layer)
"""

from typing import Any, Dict, List, Optional
import time
from observability_framework import (
    get_framework,
    ProvenanceNode,
    EventType,
)


# Same mock tools as baseline
def search_database(query: str) -> Dict[str, Any]:
    """Mock database search"""
    time.sleep(0.1)
    return {
        "results": [
            {"id": 1, "title": f"Result for '{query}'", "score": 0.95},
            {"id": 2, "title": f"Related to '{query}'", "score": 0.87},
        ],
        "total": 2,
    }


def extract_entities(text: str) -> Dict[str, Any]:
    """Mock entity extraction"""
    time.sleep(0.05)
    words = text.split()
    return {
        "entities": [
            {"type": "NOUN", "text": word, "confidence": 0.9}
            for word in words[:3]
        ]
    }


def rank_results(results: List[Dict], criteria: str) -> List[Dict]:
    """Mock result ranking"""
    time.sleep(0.08)
    return sorted(results, key=lambda x: x.get("score", 0), reverse=True)


class FrameworkEnhancedAgent:
    """
    Agent with full observability framework instrumentation.

    Same workflow as baseline but with complete tracing:
    1. Parse user query
    2. Extract entities
    3. Search database
    4. Rank results
    5. Format response
    """

    def __init__(self, agent_id: str = "framework_agent_1"):
        self.agent_id = agent_id
        self.framework = get_framework()

    def run(self, query: str) -> Dict[str, Any]:
        """Execute the agent workflow with full tracing"""
        # Start trace
        trace_id = self.framework.start_trace(
            metadata={
                "agent_id": self.agent_id,
                "task": "query_processing",
            }
        )

        try:
            start_time = time.time()

            # Step 1: Parse query (with tracing)
            step_node = self.framework.start_step(
                agent_id=self.agent_id,
                action="parse_query",
                input_data={"query": query},
            )
            parsed = self._parse_query(query)
            self.framework.log_step_output(
                step_node,
                {"parsed_query": parsed["text"], "length": parsed["length"]},
                step_number=1,
            )
            self.framework.end_step()

            # Step 2: Extract entities (with tracing)
            step_node = self.framework.start_step(
                agent_id=self.agent_id,
                action="extract_entities",
                input_data={"text": parsed["text"]},
            )
            entities = extract_entities(parsed["text"])
            self.framework.log_tool_call(
                tool_name="extract_entities",
                input_args={"text": parsed["text"]},
                result=entities,
            )
            self.framework.log_step_output(
                step_node,
                {"entities_found": len(entities["entities"])},
                step_number=2,
            )
            self.framework.end_step()

            # Step 3: Search database (with tracing)
            step_node = self.framework.start_step(
                agent_id=self.agent_id,
                action="search_database",
                input_data={"query": parsed["text"]},
            )
            search_term = parsed["text"].split()[0] if parsed["text"] else "default"
            search_results = self.framework.log_tool_call(
                tool_name="search_database",
                input_args={"query": search_term},
                result=search_database(search_term),
            )
            self.framework.log_step_output(
                step_node,
                {"results_found": search_results.output_data.get("result", {}).get("total", 0)},
                step_number=3,
            )
            self.framework.end_step()

            # Step 4: Rank results (with tracing)
            step_node = self.framework.start_step(
                agent_id=self.agent_id,
                action="rank_results",
                input_data={"criteria": "relevance"},
            )
            ranked = rank_results(
                search_results.output_data.get("result", {}).get("results", []),
                "relevance"
            )
            self.framework.log_step_output(
                step_node,
                {"ranked_count": len(ranked)},
                step_number=4,
            )
            self.framework.end_step()

            # Step 5: Format response (with tracing)
            step_node = self.framework.start_step(
                agent_id=self.agent_id,
                action="format_response",
                input_data={"ranked_count": len(ranked)},
            )
            response = self._format_response(ranked)
            self.framework.log_step_output(
                step_node,
                {"formatted": True, "response_size": len(str(response))},
                step_number=5,
            )
            self.framework.end_step()

            end_time = time.time()

            # End trace
            trace = self.framework.end_trace()

            return {
                "query": query,
                "response": response,
                "execution_time": end_time - start_time,
                "steps_executed": 5,
                "trace_id": trace_id,
                "trace_nodes": len(trace.nodes) if trace else 0,
                "trace_edges": len(trace.edges) if trace else 0,
            }

        except Exception as e:
            self.framework.log_tool_call(
                tool_name="workflow",
                input_args={"query": query},
                error=str(e),
            )
            self.framework.end_trace()
            raise

    def _parse_query(self, query: str) -> Dict[str, str]:
        """Parse incoming query"""
        return {
            "text": query.lower().strip(),
            "length": len(query),
        }

    def _format_response(self, results: List[Dict]) -> Dict[str, Any]:
        """Format final response"""
        return {
            "status": "success",
            "count": len(results),
            "items": results[:2],
        }


class ComplexFrameworkAgent:
    """
    Complex agent with full observability tracing.

    Workflow with decision points:
    1. Validate query
    2. Determine query type (decision point)
    3. Branch logic based on type
    4. Execute tool chain
    5. Aggregate results
    6. Determine confidence
    7. Format response
    """

    def __init__(self, agent_id: str = "complex_framework_agent_1"):
        self.agent_id = agent_id
        self.framework = get_framework()

    def run(self, query: str) -> Dict[str, Any]:
        """Execute complex workflow with full tracing"""
        trace_id = self.framework.start_trace(
            metadata={
                "agent_id": self.agent_id,
                "task": "complex_query_processing",
            }
        )

        try:
            start_time = time.time()

            # Step 1: Validate query
            step_node = self.framework.start_step(
                agent_id=self.agent_id,
                action="validate_query",
                input_data={"query": query},
            )
            is_valid = self._validate_query(query)
            self.framework.log_step_output(
                step_node,
                {"is_valid": is_valid},
                step_number=1,
            )
            self.framework.end_step()

            if not is_valid:
                self.framework.end_trace()
                return {
                    "query": query,
                    "response": {"status": "error", "message": "Invalid query"},
                    "execution_time": time.time() - start_time,
                    "steps_executed": 1,
                    "trace_id": trace_id,
                }

            # Step 2: Classify query type (decision point)
            step_node = self.framework.start_step(
                agent_id=self.agent_id,
                action="classify_query",
                input_data={"query": query},
            )
            query_type = self._classify_query(query)
            self.framework.log_step_output(
                step_node,
                {"query_type": query_type},
                step_number=2,
                decision_point=True,
            )
            self.framework.end_step()

            # Step 3-4: Execute branch (varies by type)
            step_node = self.framework.start_step(
                agent_id=self.agent_id,
                action=f"handle_{query_type}_query",
                input_data={"query": query, "type": query_type},
            )

            if query_type == "search":
                results = self._handle_search_query(query)
            elif query_type == "entity":
                results = self._handle_entity_query(query)
            else:
                results = self._handle_general_query(query)

            self.framework.log_step_output(
                step_node,
                {"branch_type": query_type, "results_found": bool(results)},
                step_number=3,
            )
            self.framework.end_step()

            # Step 5: Aggregate results
            step_node = self.framework.start_step(
                agent_id=self.agent_id,
                action="aggregate_results",
                input_data={"result_keys": list(results.keys())},
            )
            aggregated = self._aggregate_results(results)
            self.framework.log_step_output(
                step_node,
                {"aggregation_keys": len(aggregated)},
                step_number=5,
            )
            self.framework.end_step()

            # Step 6: Calculate confidence
            step_node = self.framework.start_step(
                agent_id=self.agent_id,
                action="calculate_confidence",
                input_data={"aggregated_keys": len(aggregated)},
            )
            confidence = self._calculate_confidence(aggregated)
            self.framework.log_step_output(
                step_node,
                {"confidence_score": confidence},
                step_number=6,
            )
            self.framework.end_step()

            # Step 7: Format response
            step_node = self.framework.start_step(
                agent_id=self.agent_id,
                action="format_response",
                input_data={"confidence": confidence},
            )
            response = self._format_response_with_confidence(aggregated, confidence)
            self.framework.log_step_output(
                step_node,
                {"formatted": True},
                step_number=7,
            )
            self.framework.end_step()

            end_time = time.time()
            trace = self.framework.end_trace()

            return {
                "query": query,
                "query_type": query_type,
                "response": response,
                "execution_time": end_time - start_time,
                "steps_executed": 7,
                "confidence": confidence,
                "trace_id": trace_id,
                "trace_nodes": len(trace.nodes) if trace else 0,
                "trace_edges": len(trace.edges) if trace else 0,
            }

        except Exception as e:
            self.framework.end_trace()
            raise

    def _validate_query(self, query: str) -> bool:
        """Validate query format"""
        return len(query) > 0 and len(query) < 1000

    def _classify_query(self, query: str) -> str:
        """Classify query type"""
        if "search" in query.lower():
            return "search"
        elif "entity" in query.lower() or "who" in query.lower():
            return "entity"
        else:
            return "general"

    def _handle_search_query(self, query: str) -> Dict[str, Any]:
        """Handle search-type query"""
        results = search_database(query)
        return results

    def _handle_entity_query(self, query: str) -> Dict[str, Any]:
        """Handle entity-type query"""
        entities = extract_entities(query)
        return {"entities": entities["entities"]}

    def _handle_general_query(self, query: str) -> Dict[str, Any]:
        """Handle general query"""
        results = search_database(query)
        entities = extract_entities(query)
        return {
            "results": results["results"],
            "entities": entities["entities"],
        }

    def _aggregate_results(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Aggregate multiple result sources"""
        return results

    def _calculate_confidence(self, results: Dict[str, Any]) -> float:
        """Calculate confidence score"""
        if "results" in results and len(results["results"]) > 0:
            return results["results"][0].get("score", 0.5)
        return 0.3

    def _format_response_with_confidence(
        self,
        results: Dict[str, Any],
        confidence: float
    ) -> Dict[str, Any]:
        """Format response with confidence"""
        return {
            "status": "success",
            "confidence": confidence,
            "results": results,
        }
