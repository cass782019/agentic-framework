"""Feature 002: real-data adapter (streaming, stratified seeded sampling, anonymization)."""

import os
import tempfile

from agentic_framework.evaluation.dataset import (
    iter_cases, classify_stratum, stratified_sample, pseudonymize, redact,
    flow_to_query, build_real_scenarios, Stratum,
)

_HEADER = "Flow Log Number,Status Description,Case ID,Step Number,Step Name,External ID,Question Details\n"


def _write_csv() -> str:
    rows = [_HEADER]
    # CASE-A: 2 steps (simple), Completed
    rows += [f"1,Completed,CASE-A,{i},Step {i},100{i},Q{i}? (Selected: Yes)\n" for i in (2, 1)]
    # CASE-B: 8 steps (complex), Completed — note steps out of order to test sorting
    rows += [f"2,Completed,CASE-B,{i},b{i},200{i},search wifi?\n" for i in range(8, 0, -1)]
    # CASE-C: abandoned (error path)
    rows += ["3,In Progress,CASE-C,1,abandoned,3001,?\n"]
    # CASE-D: 5 steps (medium)
    rows += [f"4,Completed,CASE-D,{i},d{i},400{i},who did this?\n" for i in range(1, 6)]
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as fh:
        fh.writelines(rows)
    return path


def test_iter_cases_groups_and_orders():
    path = _write_csv()
    try:
        cases = {c.case_id: c for c in iter_cases(path)}
        assert set(cases) == {"CASE-A", "CASE-B", "CASE-C", "CASE-D"}
        assert cases["CASE-A"].n_steps == 2
        assert cases["CASE-B"].n_steps == 8
        assert [s.step_number for s in cases["CASE-B"].steps] == sorted(s.step_number for s in cases["CASE-B"].steps)
        assert cases["CASE-C"].is_abandoned is True
        assert cases["CASE-A"].is_abandoned is False
    finally:
        os.remove(path)


def test_classify_stratum():
    path = _write_csv()
    try:
        by_id = {c.case_id: classify_stratum(c, simple_max=3, medium_max=6) for c in iter_cases(path)}
        assert by_id["CASE-A"] == Stratum.SIMPLE
        assert by_id["CASE-D"] == Stratum.MEDIUM
        assert by_id["CASE-B"] == Stratum.COMPLEX
        assert by_id["CASE-C"] == Stratum.ERROR
    finally:
        os.remove(path)


def test_stratified_sample_is_deterministic():
    path = _write_csv()
    try:
        a = stratified_sample(path, seed=7, per_stratum=10, simple_max=3, medium_max=6)
        b = stratified_sample(path, seed=7, per_stratum=10, simple_max=3, medium_max=6)
        ids_a = {s: [c.case_id for c in cs] for s, cs in a.items()}
        ids_b = {s: [c.case_id for c in cs] for s, cs in b.items()}
        assert ids_a == ids_b                                  # same seed -> same selection+order
        assert ids_a[Stratum.SIMPLE] == ["CASE-A"]
        assert ids_a[Stratum.ERROR] == ["CASE-C"]
    finally:
        os.remove(path)


def test_pseudonymize_is_deterministic_and_redact_strips_selection():
    assert pseudonymize("CASE-A", salt="s") == pseudonymize("CASE-A", salt="s")
    assert pseudonymize("CASE-A", salt="s") != pseudonymize("CASE-A", salt="other")
    assert "<REDACTED>" in redact("Q? (Selected: SecretValue)")
    assert "<NUM>" in redact("serial 123456")


def test_build_real_scenarios_covers_classify_branches():
    path = _write_csv()
    try:
        sample = stratified_sample(path, seed=7, per_stratum=10, simple_max=3, medium_max=6)
        scns = build_real_scenarios(sample, salt="salt-test")
        names = {s.name for s in scns}
        assert {"real_simple", "real_medium", "real_complex", "real_error"} <= names
        err = next(s for s in scns if s.name == "real_error")
        assert err.expects_error is True
        # queries non-empty (except deliberate error edges) and pseudonyms attached
        for s in scns:
            assert len(s.case_pseudonyms) == len(s.get_queries())
    finally:
        os.remove(path)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("test_dataset OK")
