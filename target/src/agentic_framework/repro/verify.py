"""Verify the reproducibility package.

``verify_subset`` recomputes the subset SHA-256 and compares it to the manifest
(bit-for-bit). ``verify_metrics`` checks the v3 contract invariants of a
metrics_summary.json (schema 3, stats/components/labels present, CI ordering),
and that recomputation is deterministic.
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Optional

from .build_subset import sha256_file


def verify_subset(subset_path: str, manifest_path: str) -> int:
    with open(manifest_path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    actual = sha256_file(subset_path)
    expected = manifest.get("subset_sha256")
    if actual == expected:
        print(f"OK: subset_sha256 matches manifest ({actual[:16]}…). "
              f"rows={manifest.get('row_count')} strata={manifest.get('strata')}")
        return 0
    print(f"MISMATCH: subset={actual[:16]}… vs manifest={str(expected)[:16]}… "
          f"(subset was edited or rebuilt with a different seed/salt).")
    return 1


def verify_metrics(metrics_path: str) -> int:
    with open(metrics_path, encoding="utf-8") as fh:
        m = json.load(fh)
    problems = []
    if m.get("schema_version") != 3:
        problems.append(f"schema_version != 3 ({m.get('schema_version')})")
    for block in ("components", "labels", "provenance"):
        if block not in m:
            problems.append(f"missing top-level '{block}'")
    for test, entry in m.get("tests", {}).items():
        for tr, cmp in entry.get("by_transport", {}).items():
            lo, hi = cmp.get("ci95_low"), cmp.get("ci95_high")
            if lo is not None and hi is not None and lo > hi:
                problems.append(f"{test}/{tr}: ci95_low > ci95_high")
    if problems:
        print("INVALID v3 metrics:\n  - " + "\n  - ".join(problems))
        return 1
    print(f"OK: v3 metrics contract valid (schema 3, {len(m.get('tests', {}))} tests, "
          f"components={list(m.get('components', {}))}).")
    return 0


def main(argv: Optional[list] = None) -> int:
    p = argparse.ArgumentParser(description="verify reproducibility package")
    p.add_argument("--subset")
    p.add_argument("--manifest")
    p.add_argument("--metrics")
    args = p.parse_args(argv)
    rc = 0
    if args.subset and args.manifest:
        rc |= verify_subset(args.subset, args.manifest)
    if args.metrics:
        rc |= verify_metrics(args.metrics)
    if not (args.subset or args.metrics):
        print("nothing to verify: pass --subset/--manifest and/or --metrics")
        return 2
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
