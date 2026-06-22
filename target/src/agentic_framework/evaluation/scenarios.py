"""Test scenarios. The error scenario is now wired into the default suite (GAP-04)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class TestScenario:
    name: str
    queries: List[str] = field(default_factory=list)
    complex_mode: bool = False
    expects_error: bool = False

    def get_queries(self) -> List[str]:
        return self.queries


def _simple() -> TestScenario:
    return TestScenario("simple_query", ["search machine learning",
                                         "find data science", "search neural networks"])


def _medium() -> TestScenario:
    return TestScenario("medium_query", ["who is Alan Turing",
                                         "entity recognition test", "search and analyze"],
                        complex_mode=True)


def _complex() -> TestScenario:
    return TestScenario("complex_query", ["search for machine learning frameworks",
                                          "who developed Python", "general inquiry about AI"],
                        complex_mode=True)


def _error() -> TestScenario:
    # Edge cases: empty, oversized, whitespace. Drives the validation/error path.
    return TestScenario("error_handling", ["", "x" * 1500, "   "],
                        complex_mode=True, expects_error=True)


def get_simple_scenarios() -> List[TestScenario]:
    return [_simple()]


def get_all_scenarios() -> List[TestScenario]:
    return [_simple(), _medium(), _complex()]


def get_comprehensive_scenarios() -> List[TestScenario]:
    """Full suite INCLUDING the error scenario (legacy never called this — GAP-04)."""
    return [_simple(), _medium(), _complex(), _error()]
