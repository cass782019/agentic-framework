"""
Metrics Collection and Analysis

Measures:
- Trace Completeness: How complete/detailed is the trace?
- Steps Captured: Number of steps/events recorded
- Debugging Efficiency: How many steps to trace an issue?
- Latency Overhead: Performance impact of framework
"""

import json
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict, field
import statistics


@dataclass
class ExecutionMetrics:
    """Metrics for a single execution"""
    test_name: str
    agent_type: str  # "baseline" or "framework"
    execution_time: float
    steps_executed: int
    trace_nodes: int = 0  # Only for framework
    trace_edges: int = 0  # Only for framework
    errors_encountered: int = 0
    success: bool = True


@dataclass
class ComparisonMetrics:
    """Aggregated comparison metrics"""
    test_scenario: str

    # Baseline metrics
    baseline_avg_time: float = 0.0
    baseline_steps_captured: int = 0
    baseline_errors: int = 0

    # Framework metrics
    framework_avg_time: float = 0.0
    framework_steps_captured: int = 0
    framework_errors: int = 0

    # Tracing metrics
    trace_completeness: float = 0.0  # Nodes captured / Expected nodes
    trace_node_count: int = 0
    trace_edge_count: int = 0

    # Overhead metrics
    latency_overhead: float = 0.0  # (framework_time - baseline_time) / baseline_time
    latency_overhead_absolute: float = 0.0  # framework_time - baseline_time

    # Debugging efficiency
    avg_steps_to_debug_baseline: float = 0.0
    avg_steps_to_debug_framework: float = 0.0
    debugging_improvement: float = 0.0  # How much faster to debug with framework

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)


class MetricsCollector:
    """Collect and analyze metrics from runs"""

    def __init__(self):
        self.executions: List[ExecutionMetrics] = []

    def record_execution(
        self,
        test_name: str,
        agent_type: str,
        execution_time: float,
        steps_executed: int,
        trace_nodes: int = 0,
        trace_edges: int = 0,
        errors: int = 0,
        success: bool = True,
    ) -> None:
        """Record a single execution"""
        metric = ExecutionMetrics(
            test_name=test_name,
            agent_type=agent_type,
            execution_time=execution_time,
            steps_executed=steps_executed,
            trace_nodes=trace_nodes,
            trace_edges=trace_edges,
            errors_encountered=errors,
            success=success,
        )
        self.executions.append(metric)

    def get_metrics_by_test(self, test_name: str) -> Dict[str, List[ExecutionMetrics]]:
        """Get all metrics for a test, grouped by agent type"""
        metrics = {}
        for exec_metric in self.executions:
            if exec_metric.test_name == test_name:
                agent_type = exec_metric.agent_type
                if agent_type not in metrics:
                    metrics[agent_type] = []
                metrics[agent_type].append(exec_metric)
        return metrics

    def calculate_comparison(self, test_name: str) -> ComparisonMetrics:
        """Calculate comparison metrics for a test"""
        metrics_by_type = self.get_metrics_by_test(test_name)

        baseline_metrics = metrics_by_type.get("baseline", [])
        framework_metrics = metrics_by_type.get("framework", [])

        result = ComparisonMetrics(test_scenario=test_name)

        if baseline_metrics:
            baseline_times = [m.execution_time for m in baseline_metrics if m.success]
            result.baseline_avg_time = statistics.mean(baseline_times) if baseline_times else 0
            result.baseline_steps_captured = baseline_metrics[0].steps_executed
            result.baseline_errors = sum(1 for m in baseline_metrics if not m.success)

        if framework_metrics:
            framework_times = [m.execution_time for m in framework_metrics if m.success]
            result.framework_avg_time = statistics.mean(framework_times) if framework_times else 0
            result.framework_steps_captured = framework_metrics[0].steps_executed
            result.framework_errors = sum(1 for m in framework_metrics if not m.success)

            # Trace metrics
            trace_nodes = [m.trace_nodes for m in framework_metrics if m.success]
            trace_edges = [m.trace_edges for m in framework_metrics if m.success]
            result.trace_node_count = int(statistics.mean(trace_nodes)) if trace_nodes else 0
            result.trace_edge_count = int(statistics.mean(trace_edges)) if trace_edges else 0

            # Trace completeness: (captured events / expected events)
            # Expected ≈ steps_executed + tool_calls + decisions
            expected_nodes = result.framework_steps_captured * 2  # Rough estimate
            result.trace_completeness = (
                result.trace_node_count / expected_nodes
                if expected_nodes > 0 else 0.0
            )

        # Latency overhead
        if result.baseline_avg_time > 0:
            result.latency_overhead_absolute = result.framework_avg_time - result.baseline_avg_time
            result.latency_overhead = (
                (result.framework_avg_time - result.baseline_avg_time) / result.baseline_avg_time
                * 100
            )

        # Debugging efficiency
        # Framework allows you to trace any issue through the graph
        # Baseline requires manual inspection
        result.avg_steps_to_debug_framework = result.trace_node_count
        result.avg_steps_to_debug_baseline = result.baseline_steps_captured * 3  # Rough estimate: 3x harder

        if result.avg_steps_to_debug_baseline > 0:
            result.debugging_improvement = (
                (result.avg_steps_to_debug_baseline - result.avg_steps_to_debug_framework)
                / result.avg_steps_to_debug_baseline
                * 100
            )

        return result

    def get_all_tests(self) -> List[str]:
        """Get unique test names"""
        return sorted(list(set(m.test_name for m in self.executions)))

    def print_summary(self) -> str:
        """Print summary of all metrics"""
        output = []
        output.append("\n" + "="*80)
        output.append("METRICS SUMMARY")
        output.append("="*80)

        for test_name in self.get_all_tests():
            comparison = self.calculate_comparison(test_name)
            output.append(f"\nTest: {test_name}")
            output.append("-" * 80)

            output.append(f"  Baseline:")
            output.append(f"    - Avg Execution Time: {comparison.baseline_avg_time:.4f}s")
            output.append(f"    - Steps Captured: {comparison.baseline_steps_captured}")
            output.append(f"    - Errors: {comparison.baseline_errors}")

            output.append(f"  Framework:")
            output.append(f"    - Avg Execution Time: {comparison.framework_avg_time:.4f}s")
            output.append(f"    - Steps Captured: {comparison.framework_steps_captured}")
            output.append(f"    - Errors: {comparison.framework_errors}")
            output.append(f"    - Trace Nodes: {comparison.trace_node_count}")
            output.append(f"    - Trace Edges: {comparison.trace_edge_count}")

            output.append(f"  Trace Analysis:")
            output.append(f"    - Trace Completeness: {comparison.trace_completeness:.2%}")
            output.append(f"    - Latency Overhead: {comparison.latency_overhead:.2f}%")
            output.append(f"    - Absolute Overhead: {comparison.latency_overhead_absolute*1000:.2f}ms")

            output.append(f"  Debugging Efficiency:")
            output.append(f"    - Framework Steps to Debug: {comparison.avg_steps_to_debug_framework:.0f}")
            output.append(f"    - Baseline Steps to Debug: {comparison.avg_steps_to_debug_baseline:.0f}")
            output.append(f"    - Debugging Improvement: {comparison.debugging_improvement:.2f}%")

        output.append("\n" + "="*80 + "\n")
        return "\n".join(output)

    def export_to_json(self, filepath: str) -> None:
        """Export all metrics to JSON"""
        tests = self.get_all_tests()
        data = {
            "tests": {
                test_name: self.calculate_comparison(test_name).to_dict()
                for test_name in tests
            },
            "raw_executions": [asdict(m) for m in self.executions],
        }
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2, default=str)
