"""Feature 002: honesty guarantees — data-driven Methods + MTTD/MTTR not headline."""

from agentic_framework.reporting.methods import generate_methods
from agentic_framework.reporting.report import _findings


def test_methods_synthetic_vs_real_workload():
    syn = generate_methods({"provenance": {"config": {"transports": ["in_process"], "repeats": 1}, "seed": 1}})
    assert "synthetic" in syn.lower()
    real = generate_methods({"provenance": {
        "dataset": {"source_rows": 643612, "per_stratum": 200, "strata": {"simple": 200}, "salt_id": "salt-x"},
        "config": {"transports": ["in_process"], "repeats": 10}, "seed": 1}})
    assert "HMAC" in real and "redact" in real.lower()


def test_methods_marks_mttd_mttr_not_headline():
    text = generate_methods({"provenance": {}}).lower()
    assert "not headline" in text and ("mttd" in text or "mttr" in text)


def test_findings_keep_mttd_mttr_out_of_headline():
    metrics = {
        "tests": {"t": {"by_transport": {"in_process": {
            "instrumentation_overhead_pct": 0.1, "baseline_avg_time": 0.1,
            "framework_avg_time": 0.1, "samples": 2, "trace_completeness": 1.0}}}},
        "components": {"governance": {"policy_violation_rate": 0.05}},
        "labels": {"simulation_only": ["mttd", "mttr", "coordination_speedup"]},
    }
    findings = _findings(metrics)
    for line in findings:
        low = line.lower()
        if "mttr" in low or "mttd" in low:
            assert "not headline" in low or "simulation" in low
    # the REAL governance metric IS headline
    assert any("policy violation rate" in f.lower() and "headline" in f.lower() for f in findings)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("test_honesty OK")
