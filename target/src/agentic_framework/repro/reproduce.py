"""One-command reproduction: build the anonymized subset, run the campaign from a
fixed seed over it, regenerate report/export/methods, and verify."""

from __future__ import annotations

import os
from typing import List, Optional

from .build_subset import build_subset
from .verify import verify_subset, verify_metrics
from ..evaluation.dataset import stratified_sample, build_real_scenarios
from ..evaluation.campaign import run_campaign


def reproduce(source: str, out_root: str = "repro_out", *, seed: int = 20260622,
              salt: str = "salt-2026-06-22", per_stratum: int = 200,
              transports=("in_process",), repeats: int = 10) -> int:
    subset_dir = os.path.join(out_root, "subset")
    info = build_subset(source, subset_dir, seed=seed, salt=salt, per_stratum=per_stratum)

    # campaign over the ANONYMIZED subset (re-sample from it; already small)
    sample = stratified_sample(info["subset"], seed=seed, per_stratum=per_stratum)
    scenarios = build_real_scenarios(sample, salt=salt)
    metrics_path = os.path.join(out_root, "metrics_summary.json")
    dprov = {"source": str(source), "anonymized": True, "salt_id": salt,
             "per_stratum": per_stratum, "strata": info["strata"],
             "subset_sha256": info["subset_sha256"]}
    run_campaign(scenarios, transports=list(transports), repeats=repeats, seed=seed,
                 out_path=metrics_path, dataset_provenance=dprov)

    from ..reporting.report import load_metrics
    from ..reporting.export import export_all
    from ..reporting.methods import generate_methods
    metrics = load_metrics(metrics_path)
    if metrics is not None:
        export_dir = os.path.join(out_root, "export")
        export_all(metrics, export_dir)
        os.makedirs(export_dir, exist_ok=True)
        with open(os.path.join(export_dir, "methods.md"), "w", encoding="utf-8") as fh:
            fh.write(generate_methods(metrics) + "\n")

    rc = verify_subset(info["subset"], info["manifest"]) | verify_metrics(metrics_path)
    print("REPRODUCE OK" if rc == 0 else "REPRODUCE: verification FAILED")
    return rc


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="one-command reproducibility")
    p.add_argument("--source", required=True)
    p.add_argument("--out", default="repro_out")
    p.add_argument("--seed", type=int, default=20260622)
    p.add_argument("--salt", default="salt-2026-06-22")
    p.add_argument("--per-stratum", type=int, default=200)
    p.add_argument("--transport", choices=["in_process", "mcp", "both"], default="in_process")
    p.add_argument("--repeats", type=int, default=10)
    args = p.parse_args(argv)
    transports = ["in_process", "mcp"] if args.transport == "both" else [args.transport]
    return reproduce(args.source, args.out, seed=args.seed, salt=args.salt,
                     per_stratum=args.per_stratum, transports=transports, repeats=args.repeats)


if __name__ == "__main__":
    raise SystemExit(main())
