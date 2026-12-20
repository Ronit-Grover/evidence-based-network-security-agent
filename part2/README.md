# NetsLab Phase B checkpoint

This directory is additive. The frozen Part 1 model lives in `part1_final/release/agent_inputs/`; Phase A files remain unchanged. Qwen3-4B-Instruct-2507 Q4_K_M under Ollama is the primary runtime; Qwen3-1.7B is rejected on Phase A evidence-contract quality. Hosted GLM is optional and never used by the local investigation CLI.

## Reproduce
From repository root, with Ollama already running and the installed model available:

```sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
# New output path on each run. Individual investigation generates report source and attempts offline PDF.
phase_a/shap_env/bin/python -m part2.cli investigate --cases part2/results/fresh_validation_blind.csv --case-id <opaque-case-id> --output part2/results/demo-new
# Blind batch (no evaluator inputs)
phase_a/shap_env/bin/python -m part2.cli batch --cases part2/results/fresh_validation_blind.csv --output part2/results/fresh-new
# Offline evaluator, only after blind inference has finished
.venv/bin/python -m part2.evaluate --run part2/results/fresh-new --truth part2/results/fresh_validation_evaluator_only.json --out part2/results/fresh-new-metrics.json
.venv/bin/python -m unittest discover -s part2/tests -v
```

Tool schema allowlists action names, case-scoped observed/attribution/knowledge IDs, finite tool and model calls. Dynamic availability requires all four tool types before optional extra explanations and retrieval. The model selects tools, topics, target classes, references, and final hypothesis/abstention. A class-specific SHAP residual must be below 1e-5; source class order and encoder feature list verified. Actual tool execution only; no shell/network commands, no arbitrary file paths requested by model. Knowledge and categorical values are treated as data. Final text is rendered deterministically from tool records and limited mechanism cautions. This prevents free-form hallucinated facts but does not establish semantic validity or attack causation.

Override guard is a transparent *provisional policy*, not a statistically optimized threshold: second-ranked class, score margin <= .25, a matching observed feature with positive attribution for that alternative, and guidance retrieved specifically for alternative. Abstention always possible after tool coverage. The policy does not require copying RF and does not regard probability as calibrated. Single flow cannot demonstrate a scan sequence, credential attempt, traffic distribution, impact, or exploit payload.

Fresh cohort: seed 19373, 12 separate validation rows, one ordinary seeded random and one bottom-margin-quartile row per true class, excluding all 12 previous Phase A cases; label-based stratification is evaluator-only. This is a small diagnostic sample, not a prevalence-weighted estimate. Frozen RF predictions and labels are stored separately from blind case input. No final test data accessed. Historical 24-case cohort selected two RF correct and two incorrect per class, fixing RF baseline at 12/24 by construction.

Hosted comparison: only sanitized Phase A evidence, no labels/IPs/UIDs/timestamps; original opaque ID remapped. Two attempts with documented settings, including low reasoning streaming retry; timeouts preserved. Model catalogue availability differs from successful inference. No hosted results are used for agent tuning.

Memory: 4,096 context, one resident Ollama runner, sequential case processing, persistent RF/SHAP, no full dataset in inference process, monitor system free/available and harness RSS; unload this model at exit. Swap counter not available under sandbox. Runner allocation is Ollama-reported, not measured peak GPU/RSS; shared memory cannot be summed naively. Cold loading produces low headroom; no claim of universal stability. Close memory-heavy apps before demo. Offline PDF generation uses cached Tectonic resources; errors are saved, never hidden.
