"""evaluation — scenarios, MEASURED metrics, experiment runner.

Replaces the legacy heuristic constants (*2 completeness, *3 debugging — GAP-02/03)
with measured quantities (BR-HUMANA-001), runs repeats x transport with variance
(BR-MIGRAR-005, resolves GAP-05), and exercises the error scenario (GAP-04).
"""

from .scenarios import (
    TestScenario,
    get_all_scenarios,
    get_simple_scenarios,
    get_comprehensive_scenarios,
)
from .metrics import ExecutionMetrics, ComparisonMetrics, MetricsCollector
from .analysis.stats import wilcoxon_signed_rank_exact, bootstrap_ci, verdict

__all__ = [
    "TestScenario",
    "get_all_scenarios",
    "get_simple_scenarios",
    "get_comprehensive_scenarios",
    "ExecutionMetrics",
    "ComparisonMetrics",
    "MetricsCollector",
    "wilcoxon_signed_rank_exact",
    "bootstrap_ci",
    "verdict",
]
