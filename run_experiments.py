"""
Main Experiment Runner

Compares baseline vs framework-enhanced agents across test scenarios.
Measures: trace completeness, steps captured, debugging efficiency, latency overhead.
"""

import json
import os
import sys
import time
from typing import Dict, List, Any, Tuple

from baseline_agent import BaselineAgent, ComplexBaselineAgent
from framework_agent import FrameworkEnhancedAgent, ComplexFrameworkAgent
from observability_framework import get_framework, reset_framework
from test_scenarios import (
    get_all_scenarios,
    get_simple_scenarios,
    TestScenario,
)
from metrics import MetricsCollector


def ensure_results_dir() -> str:
    """Ensure results directory exists"""
    results_dir = "results"
    os.makedirs(results_dir, exist_ok=True)
    return results_dir


def run_baseline_simple(scenario: TestScenario, runs: int = 3) -> Tuple[float, int]:
    """Run simple baseline agent on scenario"""
    agent = BaselineAgent()
    total_time = 0.0
    steps_total = 0

    for query in scenario.get_queries()[:runs]:
        start = time.time()
        result = agent.run(query)
        elapsed = time.time() - start
        total_time += elapsed
        steps_total += result["steps_executed"]

    return total_time, steps_total


def run_framework_simple(scenario: TestScenario, runs: int = 3) -> Tuple[float, int, int, int]:
    """Run framework-enhanced simple agent on scenario"""
    reset_framework()
    framework = get_framework()

    agent = FrameworkEnhancedAgent()
    total_time = 0.0
    steps_total = 0
    nodes_total = 0
    edges_total = 0

    for query in scenario.get_queries()[:runs]:
        start = time.time()
        result = agent.run(query)
        elapsed = time.time() - start
        total_time += elapsed
        steps_total += result["steps_executed"]
        nodes_total += result.get("trace_nodes", 0)
        edges_total += result.get("trace_edges", 0)

    return total_time, steps_total, nodes_total, edges_total


def run_baseline_complex(scenario: TestScenario, runs: int = 3) -> Tuple[float, int]:
    """Run complex baseline agent on scenario"""
    agent = ComplexBaselineAgent()
    total_time = 0.0
    steps_total = 0

    for query in scenario.get_queries()[:runs]:
        try:
            start = time.time()
            result = agent.run(query)
            elapsed = time.time() - start
            total_time += elapsed
            steps_total += result["steps_executed"]
        except Exception as e:
            print(f"  Error in baseline complex: {e}")

    return total_time, steps_total


def run_framework_complex(scenario: TestScenario, runs: int = 3) -> Tuple[float, int, int, int]:
    """Run complex framework agent on scenario"""
    reset_framework()
    framework = get_framework()

    agent = ComplexFrameworkAgent()
    total_time = 0.0
    steps_total = 0
    nodes_total = 0
    edges_total = 0

    for query in scenario.get_queries()[:runs]:
        try:
            start = time.time()
            result = agent.run(query)
            elapsed = time.time() - start
            total_time += elapsed
            steps_total += result["steps_executed"]
            nodes_total += result.get("trace_nodes", 0)
            edges_total += result.get("trace_edges", 0)
        except Exception as e:
            print(f"  Error in framework complex: {e}")

    return total_time, steps_total, nodes_total, edges_total


def run_experiments(
    scenarios: List[TestScenario] = None,
    runs_per_scenario: int = 3,
    complex_mode: bool = False,
) -> MetricsCollector:
    """Run full experiment suite"""
    if scenarios is None:
        scenarios = get_all_scenarios()

    collector = MetricsCollector()

    print("\n" + "="*80)
    print("AGENTIC FRAMEWORK EVALUATION")
    print("="*80)
    print(f"Mode: {'Complex' if complex_mode else 'Simple'}")
    print(f"Scenarios: {len(scenarios)}")
    print(f"Runs per scenario: {runs_per_scenario}")
    print("="*80 + "\n")

    for scenario in scenarios:
        print(f"Running scenario: {scenario.name}")
        print(f"  Description: {scenario.description}")
        print(f"  Queries: {len(scenario.get_queries())}")

        # Run baseline
        print(f"  Running baseline agent...", end="", flush=True)
        baseline_time, baseline_steps = (
            run_baseline_complex(scenario, runs_per_scenario)
            if complex_mode
            else run_baseline_simple(scenario, runs_per_scenario)
        )
        print(f" ✓ ({baseline_time:.3f}s)")

        # Run framework
        print(f"  Running framework agent...", end="", flush=True)
        fw_result = (
            run_framework_complex(scenario, runs_per_scenario)
            if complex_mode
            else run_framework_simple(scenario, runs_per_scenario)
        )
        framework_time, framework_steps, nodes, edges = fw_result
        print(f" ✓ ({framework_time:.3f}s)")

        # Record metrics
        collector.record_execution(
            test_name=scenario.name,
            agent_type="baseline",
            execution_time=baseline_time / runs_per_scenario,
            steps_executed=baseline_steps,
        )

        collector.record_execution(
            test_name=scenario.name,
            agent_type="framework",
            execution_time=framework_time / runs_per_scenario,
            steps_executed=framework_steps,
            trace_nodes=nodes,
            trace_edges=edges,
        )

        print()

    return collector


def save_sample_traces(output_dir: str, sample_size: int = 1) -> None:
    """Save sample execution traces"""
    reset_framework()
    framework = get_framework()

    traces_dir = os.path.join(output_dir, "traces")
    os.makedirs(traces_dir, exist_ok=True)

    print("\nCapturing sample traces...")

    # Sample simple scenario
    agent = FrameworkEnhancedAgent(agent_id="sample_agent_1")
    trace_id = framework.start_trace(metadata={"sample": "simple"})
    agent.run("search machine learning")
    trace = framework.end_trace()

    if trace:
        filepath = os.path.join(traces_dir, "sample_trace_simple.json")
        framework.save_trace(trace_id, filepath)
        print(f"  Saved simple trace: {filepath}")

    # Sample complex scenario
    reset_framework()
    framework = get_framework()
    agent = ComplexFrameworkAgent(agent_id="sample_agent_2")
    trace_id = framework.start_trace(metadata={"sample": "complex"})
    try:
        agent.run("search for machine learning frameworks")
        trace = framework.end_trace()
        if trace:
            filepath = os.path.join(traces_dir, "sample_trace_complex.json")
            framework.save_trace(trace_id, filepath)
            print(f"  Saved complex trace: {filepath}")
    except Exception as e:
        print(f"  Error capturing complex trace: {e}")


def main():
    """Main entry point"""
    # Create output directory
    results_dir = ensure_results_dir()

    # Run experiments
    print("\n1. RUNNING SIMPLE SCENARIO EXPERIMENTS")
    print("-" * 80)
    simple_collector = run_experiments(
        scenarios=get_simple_scenarios(),
        runs_per_scenario=3,
        complex_mode=False,
    )

    print("\n2. RUNNING COMPLEX SCENARIO EXPERIMENTS")
    print("-" * 80)
    complex_collector = run_experiments(
        scenarios=get_all_scenarios(),
        runs_per_scenario=3,
        complex_mode=True,
    )

    # Combine collectors
    combined_collector = MetricsCollector()
    for exec_metric in simple_collector.executions + complex_collector.executions:
        combined_collector.executions.append(exec_metric)

    # Print summaries
    print("\n3. SIMPLE SCENARIO RESULTS")
    print(simple_collector.print_summary())

    print("\n4. COMPLEX SCENARIO RESULTS")
    print(complex_collector.print_summary())

    # Save metrics
    print("\n5. SAVING RESULTS")
    print("-" * 80)

    metrics_file = os.path.join(results_dir, "metrics_summary.json")
    combined_collector.export_to_json(metrics_file)
    print(f"  Saved metrics: {metrics_file}")

    # Save sample traces
    save_sample_traces(results_dir)

    print("\n✓ Evaluation complete!")
    print(f"  Results saved to: {results_dir}/")

    return combined_collector


if __name__ == "__main__":
    collector = main()
