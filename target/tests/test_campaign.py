"""Feature 002: the 8 components all produce a non-trivial metric in one run."""

import os
import json
import tempfile

from agentic_framework.evaluation.campaign import run_campaign, reliability_injection_demo
from agentic_framework.evaluation.scenarios import get_simple_scenarios


def test_reliability_injection_makes_mttr_positive():
    snap = reliability_injection_demo(detect_delay=0.5, resolve_delay=2.0)
    assert snap["mttr"] > 0.0          # injected time, deterministic (RN-20 simulation)
    assert snap["mttd"] == 0.0         # synchronous interceptor stays 0 (honest)


def test_campaign_drives_all_eight_components():
    res = run_campaign(get_simple_scenarios(), transports=("in_process",), repeats=1, fast=True)
    comp = res["components"]
    # all 8 component blocks present
    for key in ("governance", "reliability", "knowledge", "outbox", "a2a",
                "coordination", "improvement"):
        assert key in comp, key
    # non-trivial values
    assert comp["governance"]["policy_violation_rate"] > 0.0        # the injected 'forbidden'
    assert comp["reliability"]["mttr_injected_demo"] > 0.0
    assert comp["knowledge"]["traces"] > 0
    assert comp["knowledge"]["provenance_nodes"] > 0
    assert comp["outbox"]["drain_throughput"] >= 1
    assert comp["a2a"]["idempotency_ok"] is True
    assert comp["coordination"]["actor_isolation_ok"] is True
    assert comp["improvement"]["proposals_count"] >= 1
    # honesty labels
    assert "mttr" in res["labels"]["simulation_only"]
    assert comp["reliability"]["headline"] is False


def test_campaign_writes_v3_with_components():
    out = os.path.join(tempfile.gettempdir(), "af_campaign_test.json")
    run_campaign(get_simple_scenarios(), transports=("in_process",), repeats=1, out_path=out,
                 dataset_provenance={"source_rows": 643612, "anonymized": True}, fast=True)
    with open(out, encoding="utf-8") as fh:
        summary = json.load(fh)
    assert summary["schema_version"] == 3
    assert "components" in summary and "labels" in summary
    assert summary["provenance"]["dataset"]["anonymized"] is True
    # v2 keys still present (additive)
    assert "tests" in summary and "raw_executions" in summary


if __name__ == "__main__":
    test_reliability_injection_makes_mttr_positive()
    test_campaign_drives_all_eight_components()
    test_campaign_writes_v3_with_components()
    print("test_campaign OK")
