"""Data-driven Methods-section generator. Every quantity comes from the
provenance/config of the JSON — no hardcoded result numbers (GAP-06). Declares
MTTD/MTTR as secondary, simulation-labelled proxies (RN-20)."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from .report import load_metrics


def generate_methods(metrics: Dict[str, Any]) -> str:
    prov = metrics.get("provenance", {})
    cfg = prov.get("config", {})
    ds = prov.get("dataset")
    repeats = cfg.get("repeats", "N")
    transports = cfg.get("transports", [])
    seed = prov.get("seed", "fixed")

    if ds:
        workload = (
            f"a stratified subset of {ds.get('source_rows', 'the')} real flow-execution records "
            f"(SFDC support flows), sampling {ds.get('per_stratum', 'N')} records per stratum across "
            f"strata {list(ds.get('strata', {}))}. Records were de-identified via HMAC-SHA256 keyed on "
            f"a published salt ('{ds.get('salt_id', 'salt')}'); free-text fields were redacted")
    else:
        workload = "synthetic canonical scenarios (simple/medium/complex/error)"

    return (
        f"We evaluated the framework on {workload}. Each scenario ran {repeats} repeats under "
        f"transports {transports}, pairing baseline and framework executions on (unit, repeat). "
        f"Instrumentation overhead is the paired mean relative difference; statistical significance was "
        f"assessed with the Wilcoxon signed-rank test (exact for small n) and 95% percentile bootstrap "
        f"confidence intervals of the mean paired delta (seed {seed}). Deterministic mode (fixed clock "
        f"and identifiers) yields byte-identical traces, enabling a legacy parity oracle. The headline "
        f"reliability metric is the measured policy-violation rate; detection/recovery latencies "
        f"(MTTD/MTTR) are reported only as secondary, simulation-labelled proxies and are not headline "
        f"claims.")


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="data-driven Methods text generator")
    p.add_argument("--metrics", default=os.path.join("results", "metrics_summary.json"))
    p.add_argument("--out", default=os.path.join("results", "export"))
    args = p.parse_args(argv)
    metrics = load_metrics(args.metrics)
    if metrics is None:
        return 1
    text = generate_methods(metrics)
    os.makedirs(args.out, exist_ok=True)
    for ext in ("md", "tex"):
        with open(os.path.join(args.out, f"methods.{ext}"), "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    print(text)
    print(f"\nsaved: {args.out}/methods.{{md,tex}}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
