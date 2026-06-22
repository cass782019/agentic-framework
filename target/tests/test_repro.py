"""Feature 002: reproducibility package — anonymized subset + bit-for-bit verify."""

import json
import os
import tempfile

from agentic_framework.repro.build_subset import build_subset
from agentic_framework.repro.verify import verify_subset, verify_metrics

_HEADER = "Flow Log Number,Status Description,Case ID,Step Number,Step Name,External ID,Question Details\n"


def _small_csv() -> str:
    rows = [_HEADER]
    rows += [f"1,Completed,CASE-A,{i},Step {i},100{i},Q{i}? (Selected: Yes)\n" for i in (2, 1)]
    rows += [f"2,Completed,CASE-B,{i},b{i},200{i},search wifi?\n" for i in range(8, 0, -1)]
    rows += ["3,In Progress,CASE-C,1,abandoned,3001,?\n"]
    rows += [f"4,Completed,CASE-D,{i},d{i},400{i},who did this?\n" for i in range(1, 6)]
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as fh:
        fh.writelines(rows)
    return path


def test_build_subset_then_verify_bit_exact_and_anonymized():
    src = _small_csv()
    out = tempfile.mkdtemp()
    try:
        info = build_subset(src, out, seed=1, salt="s", per_stratum=10, simple_max=3, medium_max=6)
        assert verify_subset(info["subset"], info["manifest"]) == 0
        content = open(info["subset"], encoding="utf-8").read()
        assert "CASE-A" not in content and "CASE-B" not in content     # IDs pseudonymized
        with open(info["subset"], "a", encoding="utf-8") as fh:
            fh.write("tampered\n")
        assert verify_subset(info["subset"], info["manifest"]) == 1    # tamper detected
    finally:
        os.remove(src)


def test_manifest_records_seed_salt_and_strata():
    src = _small_csv()
    out = tempfile.mkdtemp()
    try:
        info = build_subset(src, out, seed=42, salt="salt-x", per_stratum=10, simple_max=3, medium_max=6)
        m = json.load(open(info["manifest"], encoding="utf-8"))
        assert m["seed"] == 42 and m["salt_id"] == "salt-x" and m["anonymized"] is True
        assert m["strata"]["error"] == 1     # CASE-C abandoned
    finally:
        os.remove(src)


def test_verify_metrics_contract():
    p = os.path.join(tempfile.gettempdir(), "af_v3_contract.json")
    json.dump({"schema_version": 3, "tests": {}, "components": {}, "labels": {}, "provenance": {}},
              open(p, "w", encoding="utf-8"))
    assert verify_metrics(p) == 0
    json.dump({"schema_version": 2, "tests": {}}, open(p, "w", encoding="utf-8"))
    assert verify_metrics(p) == 1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("test_repro OK")
