# Reproducibility package — feature 002 (publication simulation)

One-command, deterministic reproduction of the publication metrics from a fixed
seed and a published salt. The original `dados/sfdc_flow_data.csv` (643k rows) is
**never** versioned; only the anonymized subset + manifest + salt are.

## What each command regenerates

| Command | Produces |
|---------|----------|
| `uv run af-build-subset --source ../dados/sfdc_flow_data.csv --out repro/subset --per-stratum 200 --seed 20260622` | `sfdc_subset_anon.csv` (identifiers HMAC-SHA256-hashed, free text redacted) + `subset_manifest.json` (`subset_sha256`, seed, salt id, strata) + `SALT.txt` |
| `uv run af-campaign --data ../dados/sfdc_flow_data.csv --repeats 10` | `results/metrics_summary.json` v3 (4 core metrics + 8 components + stats + provenance) |
| `uv run af-report` / `af-visualize` / `af-export` / `af-methods` | report, dashboard, LaTeX/CSV table + 300 DPI figures, Methods text |
| `uv run af-reproduce --source ../dados/sfdc_flow_data.csv --seed 20260622` | the whole chain above, then verifies |

## Verification

**Bit-for-bit (the subset):**
```bash
uv run af-verify --subset repro/subset/sfdc_subset_anon.csv \
                 --manifest repro/subset/subset_manifest.json
# OK: subset_sha256 matches manifest (…). rows=600 strata={simple:200, …}
```
Recomputes the subset SHA-256 and compares it to the manifest. A mismatch means
the subset was edited or rebuilt with a different seed/salt.

**Contract (the metrics):**
```bash
uv run af-verify --metrics results/metrics_summary.json
# OK: v3 metrics contract valid (schema 3, N tests, components=[…]).
```
Checks schema_version == 3, presence of `provenance`/`components`/`labels`, and
CI ordering. Structural fields are deterministic under the fixed seed; wall-time
fields are reported with confidence intervals (not bit-for-bit).

## The published salt

`SALT.txt` holds the salt referenced by `salt_id` in the manifest and in the
metrics `provenance.dataset`. Publishing it is intentional: the paper must be
reproducible, and the salt is **light de-identification** for reproducibility,
not a cryptographic secret. The base dataset is not distributed, and free-text
columns (`Question Details`, `Step Name`) are redacted before hashing, so the
published subset carries no re-linkable identifiers or customer text.

## Determinism

Same `(seed, salt, per_stratum, source)` ⇒ same 600 cases in the same order
(ranking by `SHA-256(seed:case_id)` + fixed-size heap, invariant to read
order/OS). The bootstrap CI uses its own fixed seed. Trace structure, ids and
the parity oracle are deterministic under `FakeClock`/`DeterministicIds`.
