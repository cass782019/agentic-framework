"""Feature 002: runner CLI — --workload real path + --simulate-tool-failure ordering."""

import os
import tempfile

from agentic_framework.evaluation.runner import main


def test_simulate_failure_does_not_require_real_csv():
    # the self-contained failure demo must exit BEFORE building the real workload,
    # so a bogus --data path with --workload real must NOT abort it (blocker fix).
    rc = main(["--simulate-tool-failure", "--workload", "real", "--data", "/no/such.csv"])
    assert rc == 0


def test_real_workload_missing_csv_is_graceful():
    out = os.path.join(tempfile.gettempdir(), "af_runner_cli_test.json")
    rc = main(["--workload", "real", "--data", "/no/such.csv", "--out", out])
    assert rc == 1            # actionable error, not an unhandled exception


if __name__ == "__main__":
    test_simulate_failure_does_not_require_real_csv()
    test_real_workload_missing_csv_is_graceful()
    print("test_runner_cli OK")
