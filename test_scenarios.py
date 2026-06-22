"""
Test Scenarios for Agent Evaluation

Defines various test scenarios representing common agentic workflows:
1. Simple query - single-step decision
2. Medium query - multi-step with tool calls
3. Complex query - decision points, branching logic
"""

from typing import List, Dict, Any


class TestScenario:
    """Base test scenario"""

    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.queries: List[str] = []

    def get_queries(self) -> List[str]:
        """Get test queries for this scenario"""
        return self.queries


class SimpleQueryScenario(TestScenario):
    """Simple queries - single parsing + search"""

    def __init__(self):
        super().__init__(
            name="simple_query",
            description="Basic queries requiring minimal reasoning"
        )
        self.queries = [
            "search machine learning",
            "find python tutorials",
            "look up database tutorials",
            "search AI papers",
            "find neural networks",
        ]


class MediumQueryScenario(TestScenario):
    """Medium queries - multiple tool calls and reasoning"""

    def __init__(self):
        super().__init__(
            name="medium_query",
            description="Queries requiring multiple tools and reasoning steps"
        )
        self.queries = [
            "search for machine learning papers and extract key entities",
            "find databases and rank them by relevance",
            "look up AI research and categorize results",
            "search neural networks and identify top papers",
            "find cloud computing tutorials and rank by difficulty",
        ]


class ComplexQueryScenario(TestScenario):
    """Complex queries - decision points, branching"""

    def __init__(self):
        super().__init__(
            name="complex_query",
            description="Queries with decision points and conditional logic"
        )
        self.queries = [
            "search for machine learning frameworks",  # Will trigger search branch
            "who are the experts in AI?",  # Will trigger entity branch
            "What are the latest trends in technology?",  # Will trigger general branch
            "search for deep learning implementations",  # Search branch
            "Tell me who invented neural networks",  # Entity branch
        ]


class ErrorHandlingScenario(TestScenario):
    """Error handling - edge cases and invalid inputs"""

    def __init__(self):
        super().__init__(
            name="error_handling",
            description="Queries that may cause errors or edge cases"
        )
        self.queries = [
            "",  # Empty query
            "x" * 1100,  # Very long query (exceeds 1000 char limit)
            "   ",  # Whitespace only
            "search" * 200,  # Repeated word
        ]


def get_all_scenarios() -> List[TestScenario]:
    """Get all test scenarios"""
    return [
        SimpleQueryScenario(),
        MediumQueryScenario(),
        ComplexQueryScenario(),
    ]


def get_simple_scenarios() -> List[TestScenario]:
    """Get simple test scenarios (for quick testing)"""
    return [
        SimpleQueryScenario(),
    ]


def get_comprehensive_scenarios() -> List[TestScenario]:
    """Get all scenarios including error handling"""
    return [
        SimpleQueryScenario(),
        MediumQueryScenario(),
        ComplexQueryScenario(),
        ErrorHandlingScenario(),
    ]
