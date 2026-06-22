"""PT-005: measured metrics (no heuristic constants)."""

from agentic_framework.evaluation.runner import run_experiments
from agentic_framework.evaluation.scenarios import get_simple_scenarios
from agentic_framework.interop.ports import LatencyProfile


def test_completeness_is_measured_and_full():
    c = run_experiments(["in_process"], repeats=2, scenarios=get_simple_scenarios(),
                        latency=LatencyProfile.zero())
    cmp = c.calculate_comparison("simple_query", "in_process")
    assert cmp is not None
    # completeness = captured/expected; on a correct run it is 1.0 (measured, not *2)
    assert cmp.trace_completeness == 1.0
    # overhead computed (sign may vary at zero latency); std present with repeats
    assert isinstance(cmp.instrumentation_overhead_pct, float)
    assert cmp.samples == 2 * 3  # 3 queries x 2 repeats


def _export(repeats=1):
    import os
    import tempfile
    c = run_experiments(["in_process"], repeats=repeats, scenarios=get_simple_scenarios(),
                        latency=LatencyProfile.zero())
    return c.export_to_json(os.path.join(tempfile.gettempdir(), "af_metrics_test.json"))


def test_export_schema_is_at_least_v2():
    # the contract evolved 2 -> 3 additively; readers only require >= 2
    summary = _export()
    assert summary["schema_version"] >= 2
    assert "simple_query" in summary["tests"]


def test_export_schema_v3_is_additive():
    summary = _export()
    assert summary["schema_version"] == 3
    # v2 keys a v2 reader expects are all still present
    assert "raw_executions" in summary
    by = summary["tests"]["simple_query"]["by_transport"]["in_process"]
    assert "instrumentation_overhead_pct" in by and "trace_completeness" in by
    # v3 additive stats block
    assert "p_value" in by and "ci95_low" in by and "verdict" in by


if __name__ == "__main__":
    test_completeness_is_measured_and_full()
    test_export_schema_is_at_least_v2()
    test_export_schema_v3_is_additive()
    print("test_metrics OK")
