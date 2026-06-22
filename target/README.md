# agentic-framework v2

Big Bang rewrite of the PoC harness into the "Unified Framework for Reliable Agentic Systems"
(Moralles et al. 2026), per `../_reversa_sdd/migration/handoff.md`.

- **Paradigm**: transformational — OO+DI synchronous core + event-driven async edges (A2A, coordination, improvement).
- **Topology**: package-by-capability, `src/` layout, Hexagonal (ports/adapters) at async edges.
- **Strategy**: Big Bang. The legacy (16 `.py` at the repo root) stays intact as the **parallel-run oracle** until parity.
- **Tooling**: uv (not pip).

## Layout

```
src/agentic_framework/
  platform/      event bus (+ outbox), ids, clock
  provenance/    directed provenance graph, PER-ACTOR context (no global singleton — closes DT-05)
  observability/ multi-level logging
  interop/       ToolTransport port + in_process (deterministic) / mcp (real) adapters + canonical tools
  agents/        single business logic + instrumentation decorator (parity by construction — RN-01)
  evaluation/    scenarios, MEASURED metrics, runner (repeats x transport)
  reporting/     data-driven reports
  governance/    guardrails/policy + reliability (policy violation rate, MTTD/MTTR)
  knowledge/     knowledge stores (SQLite repo + outbox)
  a2a/           agent-to-agent handoff (event-driven)
  coordination/  multi-agent coordination (event-driven, actor-isolated)
  improvement/   learning/improvement loop (event stream)
```

## Run

```
uv sync                 # core (stdlib only)
uv sync --extra all     # + mcp + viz + scipy (stats accelerator, optional)
uv run af-experiments --transport in_process --repeats 3
uv run af-report
uv run python -m pytest  # (use `python -m pytest`; the pytest.exe shim may be blocked by App Control)
```

The `in_process` transport requires no external dependency and is the deterministic oracle.
The `mcp` transport requires the `mcp` extra and Python >= 3.10.

## Feature 002 — publication simulation (real SFDC workload)

```
# full 8-component campaign on the real flow dataset (realistic latency by default; --fast = smoke)
uv run af-campaign --data ../dados/sfdc_flow_data.csv --transport both --repeats 10
# 4 core metrics only, real workload, via the runner
uv run af-experiments --workload real --data ../dados/sfdc_flow_data.csv
# paper artifacts from metrics_summary.json (v3): LaTeX/CSV tables, 300 DPI figures, Methods text
uv run af-export   --metrics results/metrics_summary.json
uv run af-methods  --metrics results/metrics_summary.json
# reproducibility package: anonymized versioned subset + bit-for-bit verify + one-command repro
uv run af-build-subset --source ../dados/sfdc_flow_data.csv --out repro/subset --per-stratum 200
uv run af-verify   --subset repro/subset/sfdc_subset_anon.csv --manifest repro/subset/subset_manifest.json
uv run af-reproduce --source ../dados/sfdc_flow_data.csv --seed 20260622
```

`metrics_summary.json` is **schema v3** (additive over v2): paired Wilcoxon + bootstrap
CI per condition, plus `provenance`/`components`/`labels`. MTTD/MTTR are
simulation-labelled and not headline; the headline reliability metric is the real
policy-violation rate. See `src/agentic_framework/repro/README.md`.
