"""Canonical domain tools — single source of truth (closes DT-03).

Pure and deterministic: identical business output regardless of transport
(RN-01). Latency simulation is a *transport* concern (see ports.LatencyProfile),
NOT baked into the tools — this lets the deterministic oracle zero the latency
while keeping byte-identical results, and lets evaluation isolate interop cost.
"""

from __future__ import annotations

from typing import Any, Dict, List


TOOL_SEARCH_DATABASE = "search_database"
TOOL_EXTRACT_ENTITIES = "extract_entities"
TOOL_RANK_RESULTS = "rank_results"
TOOL_NAMES = (TOOL_SEARCH_DATABASE, TOOL_EXTRACT_ENTITIES, TOOL_RANK_RESULTS)


def search_database(query: str) -> Dict[str, Any]:
    """Deterministic mock DB search. Byte-identical to the legacy mock."""
    return {
        "results": [
            {"id": 1, "title": f"Result for '{query}'", "score": 0.95},
            {"id": 2, "title": f"Related to '{query}'", "score": 0.87},
        ],
        "total": 2,
    }


def extract_entities(text: str) -> Dict[str, Any]:
    """Deterministic mock entity extraction (first 3 words as NOUN)."""
    words = text.split()
    return {"entities": [{"type": "NOUN", "text": w, "confidence": 0.9} for w in words[:3]]}


def rank_results(results: List[Dict], criteria: str = "relevance") -> List[Dict]:
    """Deterministic ranking (criteria accepted but ignored — legacy parity)."""
    return sorted(results, key=lambda x: x.get("score", 0), reverse=True)


CANONICAL_TOOLS = {
    TOOL_SEARCH_DATABASE: lambda args: search_database(args["query"]),
    TOOL_EXTRACT_ENTITIES: lambda args: extract_entities(args["text"]),
    TOOL_RANK_RESULTS: lambda args: rank_results(args["results"], args.get("criteria", "relevance")),
}
