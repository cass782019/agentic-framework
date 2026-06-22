"""Build an anonymized, versioned subset of the SFDC flow dataset.

Streams the source (never full-loads), keeps the seeded stratified sample
(``evaluation.dataset``), writes the rows back with identifiers pseudonymized
(HMAC-SHA256, published salt) and free text redacted, plus a manifest with the
subset SHA-256 for bit-for-bit verification. Pure stdlib.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, Union

from ..evaluation.dataset import stratified_sample, pseudonymize, redact

_HEADER = ["Flow Log Number", "Status Description", "Case ID", "Step Number",
           "Step Name", "External ID", "Question Details"]


def sha256_file(path: Union[str, Path]) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_subset(source: Union[str, Path], out_dir: Union[str, Path], *,
                 seed: int = 20260622, salt: str = "salt-2026-06-22",
                 per_stratum: int = 200, simple_max: int = 5, medium_max: int = 12) -> Dict[str, Any]:
    sample = stratified_sample(source, seed=seed, per_stratum=per_stratum,
                               simple_max=simple_max, medium_max=medium_max)
    os.makedirs(out_dir, exist_ok=True)
    subset_path = os.path.join(out_dir, "sfdc_subset_anon.csv")
    strata: Dict[str, int] = {}
    with open(subset_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(_HEADER)
        for stratum, cases in sample.items():
            strata[stratum.value] = len(cases)
            for c in cases:
                cid = pseudonymize(c.case_id, salt=salt)
                fln = pseudonymize(c.flow_log_number, salt=salt)
                for s in c.steps:
                    eid = pseudonymize(s.external_id, salt=salt)
                    w.writerow([fln, c.status, cid, s.step_number,
                                redact(s.step_name), eid, redact(s.question_details)])
    subset_sha = sha256_file(subset_path)
    manifest = {
        "salt_id": salt, "seed": seed, "per_stratum": per_stratum,
        "hash_algo": "hmac-sha256", "anonymized": True,
        "redacted_columns": ["Step Name", "Question Details"],
        "strata": strata, "subset_sha256": subset_sha,
        "row_count": sum(strata.values()), "built_by": "agentic-framework 2.0.0",
    }
    manifest_path = os.path.join(out_dir, "subset_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
    with open(os.path.join(out_dir, "SALT.txt"), "w", encoding="utf-8") as fh:
        fh.write(salt + "\n")
    return {"subset": subset_path, "manifest": manifest_path,
            "subset_sha256": subset_sha, "strata": strata}


def main(argv=None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="build anonymized versioned subset")
    p.add_argument("--source", required=True)
    p.add_argument("--out", default=os.path.join("repro", "subset"))
    p.add_argument("--per-stratum", type=int, default=200)
    p.add_argument("--seed", type=int, default=20260622)
    p.add_argument("--salt", default="salt-2026-06-22")
    args = p.parse_args(argv)
    info = build_subset(args.source, args.out, seed=args.seed, salt=args.salt,
                        per_stratum=args.per_stratum)
    print(f"subset: {info['subset']} | strata={info['strata']} | sha256={info['subset_sha256'][:16]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
