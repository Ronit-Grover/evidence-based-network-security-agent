# Local validation study

Run from the NetsLab repository root. This is an additive checkpoint. It uses the existing frozen Part 1 agent inputs, Phase A Python environment, and unchanged Phase B tools and corpus. No test set, hosted credentials, model downloads, or web requests are needed by the investigation command. The runtime contacts only the Ollama service on 127.0.0.1:11434. Start the local Ollama service beforehand. The scripts use the installed alias netslab-qwen3-4b:latest and check the original model digest. The source is Qwen3-4B-Instruct-2507 Q4_K_M, Apache 2.0, https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507 and https://ollama.com/library/qwen3:4b-instruct. Use the original GGUF/Ollama manifest for a byte-identical replay. The Python package versions are in the environment snapshot. Do not load untrusted joblib files.

## Single fresh investigation and offline report

After the batch has been scored, from the project root use the following one command. The output directory must be new. The shipped example is an additional validation row excluded from the 20-case comparison. Its label was not retrieved.

```sh
phase_a/shap_env/bin/python -B -m round_c.cli investigate --cases round_c/demo.csv --case-id flow-a6309ec3313a29b105d0e11d --configuration "$(cat round_c/offline/chosen.txt)" --output round_c/replay-demo
```

The command uses the existing local runtime, loads the detector, executes tools, validates the evidence and writes JSONL, JSON, Markdown, LaTeX and PDF. It unloads the model at exit. For PDF export, install Tectonic on PATH and pre-cache the TeX resources on a new host. On this Mac, the existing Tectonic executable and cache are used with --only-cached. Set TECTONIC_CACHE_DIR if relocating the cache. The report generator retains TeX source and PDF status on compiler failure. It does not fall back to an online compiler.

## Repeat the comparison

Use a fresh output directory. Keep offline/key.csv outside the runtime inputs. The original Phase B command and both candidates use the same order. The old command reads neither class labels nor metadata. The run script uses --keep-model between experiments.

```sh
source round_c/env.sh
shasum -a 256 -c round_c/freeze.sha256
.venv/bin/python -m round_c.dev_checks
phase_a/shap_env/bin/python -m part2.cli batch --cases round_c/blind.csv --output round_c/repeat/old --keep-model
bash round_c/run.sh round_c/repeat
.venv/bin/python -m round_c.score --runs round_c/repeat --out round_c/offline/repeat-metrics.json
ollama stop netslab-qwen3-4b:latest
```

The provided blind CSV is the frozen sample. To regenerate from scratch use round_c/sample.py in a clean project copy without previous blind.csv and offline/key.csv. The evaluator script reads the separate validation prediction file and samples the new IDs before the live investigations. It excludes previous validation cases. Only run round_c/demodata.py in the same way on a clean copy to recreate the demo row. Use round_c/diagnose.py for the historical validation audit. The orchestration helpers are preserved for transparency. after.sh waits for the original run paths and is not the replay interface.

## Controlled removal

```sh
phase_a/shap_env/bin/python -B -m round_c.cli batch --cases round_c/demo.csv --configuration "$(cat round_c/offline/chosen.txt)" --output round_c/repeat-failure --diagnostic-no-retrieval
```

The injection occurs inside the retrieval wrapper. Both failed attempts must be visible, and absent passages cannot support an accepted assessment. This diagnostic is separate from standard results.

## Evidence and interpretation

Each tool event contains the actual call ID, case-scoped records, UTC time, arguments, duration and status. TF-IDF ranks the fixed local corpus in part2/knowledge/passages.json. The retrieval wrapper requires a family-relevant passage among the top two results. DoS and DDoS share mechanism context. A single flow does not identify distribution. The SHAP tool produces all classes in one exact call, checks additivity against RF scores, then the binder associates the two highest and lowest signed contributions with the corresponding measured input and reference. This is grouped SHAP after summing encoded columns, not a model retrained on original categories. Candidate modes share the binder. The case input omits IPs, UIDs, timestamps and evaluator fields.

All three local agents use the same environment. The Phase B baseline has its original loop ceiling and may repeat invalid actions. The candidate action menu is narrower: Qwen determines the order within the inspect/detect pair and the explain/retrieve pair, selects scope, may request an additional hypothesis and decides the class or abstention. The harness enforces the two stages. Class alternatives use a programmatic observation and signed contribution, with contextual confirmation by the same model. The gate is a heuristic. There is no discovery of new independent sensors. A successful structural audit cannot demonstrate that a web exploit, credential guess, sweep or outage actually occurred. A reported severity is a triage recommendation only.

See protocol.md, offline/metrics.json and the study PDF for analysis, cohort composition, thresholds, caveats and scoring. The historical and scripted replay checks are diagnostics only. The separate test partition remains outside this checkpoint.

## Archive contents and exclusions

The checkpoint contains the study, the unchanged Phase B runtime modules and corpus, the preprocessing contract, benign reference, and dependency snapshots. Restore it alongside the original project in a separate working directory. For inference, provide the original trusted detector.joblib at part1_final/release/agent_inputs and the existing Qwen model. These weights and the Python environment are not duplicated. Full sampling and historical audits additionally require the original validation release, Phase A files and Phase B development traces. The artifact manifest covers the files shipped in the archive. Old artifacts in the original workspace were read without modification.

Use the selected agent on the four old development errors only for regression checking. The development CSV follows the original Phase B row order 1, 2, 3, 12. From the project root after sourcing round_c/env.sh, run

```sh
phase_a/shap_env/bin/python -m round_c.cli batch --cases round_c/development.csv --configuration "$(cat round_c/offline/chosen.txt)" --output round_c/replay-regression
```

Treat the historical regressions and missing-tool experiment separately from both the fresh sample and any final evaluation. For all metrics use the saved case IDs and statuses, not estimates from text narratives. JSONL timestamps may change on replay. Provider prefix reuse, macOS memory state, thermal state and decoder behavior can affect measured speed and sometimes generated actions.
