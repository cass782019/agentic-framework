"""
Baseline Agent Implementation (without observability framework)

This agent performs multi-step reasoning without any tracing or logging.
Used as baseline for comparison.
"""

from typing import Any, Dict, List, Optional
import json
import time
from datetime import datetime


# Mock tools for testing
def search_database(query: str) -> Dict[str, Any]:
    """Mock database search"""
    time.sleep(0.1)  # Simulate I/O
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


class BaselineAgent:
    """
    Simple agent without framework instrumentation.

    Workflow:
    1. Parse user query
    2. Extract entities
    3. Search database
    4. Rank results
    5. Format response
    """

    def __init__(self, agent_id: str = "baseline_agent_1"):
        self.agent_id = agent_id
        self.execution_log = []

    def run(self, query: str) -> Dict[str, Any]:
        """Execute the agent workflow"""
        start_time = time.time()

        # Step 1: Parse query
        parsed = self._parse_query(query)

        # Step 2: Extract entities
        entities = extract_entities(parsed["text"])

        # Step 3: Search database
        search_term = parsed["text"].split()[0] if parsed["text"] else "default"
        search_results = search_database(search_term)

        # Step 4: Rank results
        ranked = rank_results(search_results["results"], "relevance")

        # Step 5: Format response
        response = self._format_response(ranked)

        end_time = time.time()

        return {
            "query": query,
            "response": response,
            "execution_time": end_time - start_time,
            "steps_executed": 5,
        }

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
            "items": results[:2],  # Return top 2
        }

    def get_execution_log(self) -> List[Dict]:
        """Get execution log (minimal for baseline)"""
        return self.execution_log


class ComplexBaselineAgent(BaselineAgent):
    """
    More complex baseline agent with multiple decision points.

    Workflow:
    1. Validate query
    2. Determine query type
    3. Branch logic based on type
    4. Execute tool chain
    5. Aggregate results
    6. Determine confidence
    7. Format response
    """

    def run(self, query: str) -> Dict[str, Any]:
        """Execute complex workflow"""
        start_time = time.time()

        # Step 1: Validate
        is_valid = self._validate_query(query)
        if not is_valid:
            return {
                "query": query,
                "response": {"status": "error", "message": "Invalid query"},
                "execution_time": time.time() - start_time,
                "steps_executed": 1,
            }

        # Step 2: Determine query type
        query_type = self._classify_query(query)

        # Step 3-4: Branch and execute
        if query_type == "search":
            results = self._handle_search_query(query)
        elif query_type == "entity":
            results = self._handle_entity_query(query)
        else:
            results = self._handle_general_query(query)

        # Step 5: Aggregate
        aggregated = self._aggregate_results(results)

        # Step 6: Determine confidence
        confidence = self._calculate_confidence(aggregated)

        # Step 7: Format
        response = self._format_response_with_confidence(aggregated, confidence)

        end_time = time.time()

        return {
            "query": query,
            "query_type": query_type,
            "response": response,
            "execution_time": end_time - start_time,
            "steps_executed": 7,
            "confidence": confidence,
        }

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
