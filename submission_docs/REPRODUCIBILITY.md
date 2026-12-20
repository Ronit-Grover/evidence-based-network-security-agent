# Reproduction guide — three intentionally distinct procedures

**Status:** local artifacts verified. Public implementation and frozen RF release links are available; the separate historical evidence package requires controlled assessor access. Commands below are for assessors after receiving approved files. No refitting or new LLM evaluation was performed to prepare this package. Do not execute any historical training/evaluation command in the original permanent repository or research archive.

## A. Standalone local investigation (no full dataset, historical archive or Codex directory)
Tested macOS arm64 Apple M2, 8 GiB unified memory; Python 3.12.3, Ollama 0.40.16, Tectonic. Other hardware/OS combinations and future dependency/registry availability are not independently verified. Install Python and the matching Ollama release from https://ollama.com/ and Tectonic from https://tectonic-typesetting.github.io/ . Use an installation directory of your choice. Start Ollama separately only if it is not already running. Run from the root of the obtained reviewed implementation repository:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
# Release page: https://github.com/Ronit-Grover/evidence-based-network-security-agent/releases/tag/v1.0.0
# Download netslab-frozen-rf-v1.zip from the v1.0.0 release page first.
RF_RELEASE_ZIP="$HOME/Downloads/netslab-frozen-rf-v1.zip"
printf '%s  %s\n' '21f7a145f4f94a063559981caf6c4089ba8efb76640c97bef0b678f2b2ca0204' "$RF_RELEASE_ZIP" | shasum -a 256 -c -
mkdir -p .local
RF_RELEASE_DIR=$(mktemp -d "$PWD/.local/rf-release.XXXXXX")
unzip -q "$RF_RELEASE_ZIP" -d "$RF_RELEASE_DIR"
(cd "$RF_RELEASE_DIR" && shasum -a 256 -c SHA256SUMS.txt)
.venv/bin/python setup-artifacts.py "$RF_RELEASE_DIR"
shasum -a 256 part1_final/release/agent_inputs/detector.joblib
shasum -a 256 -c round_c/freeze.sha256
shasum -a 256 -c soc_report/presentation_final.sha256
ollama pull qwen3:4b-instruct
ollama create netslab-qwen3-4b -f Modelfile.local
```

**Do not proceed if the exact hashes differ.** The originally pulled source alias was `qwen3:4b-instruct`. The version-specific upstream page is https://ollama.com/library/qwen3:4b-instruct-2507-q4_K_M (Q4_K_M, approximately 2.5 GB). Qwen3-4B-Instruct-2507 Apache 2.0 model card and licence https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507 and https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/main/LICENSE. The source tag can drift; do not assume creating the alias from any variant yields the same manifest digest. If alias or blob differs, request authorized access to the exact original GGUF and associated manifest/config/template (not a substitute model). No LLM weight files are distributed by this preparation.

```sh
shasum -a 256 "$HOME/.ollama/models/blobs/sha256-85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9"
.venv/bin/python - <<'PY'
import json, urllib.request
tags=json.load(urllib.request.urlopen("http://127.0.0.1:11434/api/tags"))
expected="5208f207dd6900183705f975f7c5d495e11e8013aecd6178422628755bb42f64"
assert any(m["name"]=="netslab-qwen3-4b:latest" and m["digest"]==expected for m in tags["models"]), "Frozen model mismatch"
print("Exact Ollama alias verified")
PY
```

At packaging, the local running server metadata confirmed both the exact alias digest and original source tag digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0 (loopback /api/tags only; no inference). This does not prove future registry availability. The blob path assumes the macOS default model store; use the actual configured store otherwise. Weight SHA-256 is 85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9, 2,497,280,480 bytes; alias manifest SHA-256 above is a distinct identifier. RF SHA-256 is c3fa1568615e8f2616c200a601eb0bf04e7ba0296f810a6dfaf4eb38705add9a, 39,521,386 bytes. The contract is `part1_final/release/agent_inputs/detector_contract.json` and benign statistics `benign_reference.json`; `setup-artifacts.py` insists on hash equality to the local contract/reference before copying. Class order: benign, bruteforce, ddos, dos, probe, web. Required CSV schema: case_id + exactly 19 features in contract order. No labels, subtype, endpoint IP, UID or filename indicating the class. Never load an untrusted joblib even if the file is named correctly; verify against the trusted digest in the reviewed code/report.

Prepare local PDF cache with internet access once (no inference); use a new scratch location:

```sh
mkdir -p .local/tectonic-cache
setup_dir=$(mktemp -d "$PWD/.local/tectonic-setup.XXXXXX")
cp soc_report/cli_check_run/case-001/incident_report.tex "$setup_dir/"
TECTONIC_CACHE_DIR="$PWD/.local/tectonic-cache" tectonic "$setup_dir/incident_report.tex"
.venv/bin/python -B -m unittest discover -s part2/tests -v
export MPLCONFIGDIR="$PWD/.local/mpl" XDG_CACHE_HOME="$PWD/.local/cache"
export TECTONIC_CACHE_DIR="$PWD/.local/tectonic-cache"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
.venv/bin/python -B check-local.py
```

`check-local.py` uses the same saved demonstration's real local tools (RF, class-specific TreeSHAP, TF-IDF, inspection), checks recorded scores and validates stored trace, and compiles the report from saved evidence in scratch; no LLM call. It was verified in a pruned scratch copy using the previously installed pinned interpreter and cache, not a fresh external internet dependency install. Additional `round_c.dev_checks` needs the 12 archived Phase B `part2/results/fresh_validation_run/case-*/trace.jsonl` fixtures; these are absent from the clean repo. With authorized fixtures copied at exact paths: `.venv/bin/python -B -m round_c.dev_checks` — passed in that scratch copy. These are scripted validator tests, not live model benchmarks.

Sample standalone RF prediction:

```sh
mkdir -p runs-local
.venv/bin/python -B -m part1_final.predict --bundle part1_final/release/agent_inputs --input soc_report/cli_check_blind.csv --output "runs-local/rf-$(date +%Y%m%d-%H%M%S).csv"
./run-local.sh investigate --cases soc_report/cli_check_blind.csv --case-id flow-94a92ba9d9abafa1f0082834 --output "runs-local/assessor-$(date +%Y%m%d-%H%M%S)" --pdf
```
The sample is a held-out-from-training validation flow; it is not an additional final-test case. The investigation output path must be new, and the PDF/JSON/JSONL/index/metrics remain in the same case directory. No internet after downloading artifacts, pinned packages, Ollama and LaTeX resources. Tool-call schema and policy remain frozen in round_c/core.py; standard context 4096, corrective experiment 8192, temperature 0, seed 73, top_k 20, top_p .8, max output 150, stop tokens and budgets enforced in code.

## B. Detector methodology reproduction (no existing serialized RF required)
Source: NetsLab-5GORAN-IDD, F. A. Zadeh, A. Civciss, V. Ravihansa, C. Sandeepa and M. Liyanage, IEEE Data Descriptions 2, 348–357 (2025), https://doi.org/10.1109/IEEEDATA.2025.3614167 . Dataset https://www.kaggle.com/datasets/netslabdemo/netslab-5g-oran-idd; saved metadata v4 (2025-08-13), CC BY 4.0 https://creativecommons.org/licenses/by/4.0/. Download ONLY `Network_Dataset.csv` through the authorized Kaggle file interface (avoid the ~146 GB full collection). If using current Kaggle CLI with your own credentials (syntax: https://github.com/Kaggle/kaggle-cli/blob/main/docs/datasets.md):

```sh
mkdir -p data
kaggle datasets files netslabdemo/netslab-5g-oran-idd/4
kaggle datasets download netslabdemo/netslab-5g-oran-idd/4 -f Network_Dataset.csv -p data --unzip
# If downloaded as a ZIP rather than a flat CSV, extract just Network_Dataset.csv.
shasum -a 256 data/Network_Dataset.csv
```

Expected SHA-256: 656ff0fe4a5b2a4234a6916d2a24e57ba96a1302fb01f5ea3d32aea3090420f9. Local MD5 68d0a0c964a1134aca5bd1a287170315 matched checked Zenodo record; v4 metadata and exact source bytes are distinct provenance claims. If the downloaded bytes differ, request authorized exact original file access; no substitution. Kaggle live page did not expose readable license metadata to the web audit; the saved v4 API response is preserved. Do not transmit Kaggle credentials or redistribute the original collection automatically.

Exact frozen construction: 1,723,817 original rows (6 families); remove 4,336 conflicting-label rows over 663 signatures then 260,135 same-label duplicate rows; 1,459,346 retained. Group key source IP/destination IP/destination port/protocol, seed50 test 18% groups, seed1050 val 20% of remaining groups; 922,847/226,511/309,988 rows. Verify no group or UID intersections; no timestamps; training only median/mode, one-hot, 47 encoded columns, benign ref all 62,237 training benign records. Cap at 75k/class except retain all benign/bruteforce, seed73; 386,163 sampled, inverse sqrt class weighting. RF 96 trees, depth30, leaf2, max_features .5, Gini, bootstrap, random_state73, n_jobs3, exact estimator params recorded in verification.json. Uncalibrated scores use argmax. Preserve negative optimization results, exposed test caveat. 

**Future assessor command (training/evaluation only, not executed during packaging)** with the new auxiliary reproduction helper installed as `submission_docs/reproduce-rf.py`:

```sh
python3.12 -m venv .venv-rf
.venv-rf/bin/python -m pip install -r part1_final/requirements-part1.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 .venv-rf/bin/python -B submission_docs/reproduce-rf.py --csv data/Network_Dataset.csv --out "runs-local/rf-method-$(date +%Y%m%d-%H%M%S)"
```

This uses original functions `src.detector.make_pipeline`, `scripts.optimize_rf.partition/measure` and `part1_final.verify_release.make_benign_reference`; reconstructs and verifies partition and sample hashes, generates metrics and evaluator-only scores in new output, compares saved confusion and metrics, never exports/replaces the operational model. Only imports and --help were exercised in packaging; new training prohibited. Original seven-configuration and initial model procedures (archive disposable copy; future only):
```sh
# original baseline training implementation; avoid overwriting original outputs
python -B -m src.detector train --csv /path/to/Network_Dataset.csv --out fresh_baseline --train-cap 25000
# exact historical seven-config study: original artifacts/detector/metadata.json AND validation_cases.csv/test_cases.csv are required
python -B -m scripts.optimize_rf --csv /path/to/Network_Dataset.csv --out fresh_rf_study
# original rf_review training set and validation development data reconstruction:
python -B -m rf_review.prepare /path/to/Network_Dataset.csv rf_review/cache
# inspect rf_review/study.py, models.py, evaluate.py, select.py, diagnose.py; run ONLY in a disposable full archive as these write fixed paths.
```
The original baseline command runs its historical split search before fitting. The exact reference helper intentionally uses locked split and config. Model methodology reproduction and metric equivalence **do not establish byte-identical serialization**. The exact serialized 39,521,386-byte RF is available as the trusted [v1.0.0 release asset](https://github.com/Ronit-Grover/evidence-based-network-security-agent/releases/tag/v1.0.0); verify its SHA-256 and internal manifest as above.

## C. Complete historical verification and replay (authorized archive)
The permanent repository intentionally prunes several history files. Full read-only refit/replay uses the authorized complete workspace snapshot from archive (not the Codex workspace), exact CSV, frozen release and offline truth. Required: `artifacts/detector/{metadata.json,validation_cases.csv,test_cases.csv}`, `part1_final/release/{agent_inputs,evaluator_only,evidence}` including full CSVs/predictions/verification, source modules, and archived manifest paths. See `historical_archive_file_index.csv` for exact filenames and hashes. Do not pass evaluator data to the agent. Previous archived replay passed 536,499 validation/test rows, exact predictions and max difference 3.33e-16; no new replay was conducted now. The verifier requires existing model, does not export a model:

```sh
# in a disposable extracted authorized full archive
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 .venv-rf/bin/python -B -m part1_final.replay_release --csv /path/to/Network_Dataset.csv
```

**Offline rescoring from saved raw logs, no LLM:** do in a disposable copy with exact saved complete markers and offline labels. These commands overwrite offline summary files in the disposable copy only.
```sh
.venv/bin/python -B -m final_eval.score
.venv/bin/python -B -m efficiency_corrective.score
```
The original used separate `phase_a/shap_env`; reconstruct using pinned full requirements instead of shipping user-specific venv. Source `final_eval/env.sh` or `efficiency_corrective/env.sh` (archive). Original initial full comparator truncated to 2050 despite requested context 4096; do not portray it as fair. Future live replay, if desired, is separate and resource figures vary. No fresh cohort selection. All commands must be in two separate disposable complete snapshots (not symlinks); preserve original complete result directories and do not rerun training or experiment as part of submission preparation.

```sh
# disposable quality copy only:
source final_eval/env.sh
shasum -a 256 -c round_c/freeze.sha256
mv final_eval/runs final_eval/runs-original-preserved
.venv/bin/python -B -m final_eval.runner --output final_eval/runs
.venv/bin/python -B -m final_eval.score
# diagnostic is separate, not standard cohort:
.venv/bin/python -B -m round_c.cli batch --cases final_eval/demo.csv --output final_eval/omission_replay --diagnostic-no-retrieval
```

```sh
# separate disposable corrective copy, with ORIGINAL final_eval manifest and all referenced results still intact:
source efficiency_corrective/env.sh
shasum -a 256 -c round_c/freeze.sha256
mv efficiency_corrective/runs efficiency_corrective/runs-original-preserved
/usr/bin/caffeinate -i -s .venv/bin/python -B -m efficiency_corrective.runner
.venv/bin/python -B -m efficiency_corrective.score
```
The corrective runner checks every path in original `final_eval/evaluation_manifest.json` before running. It requires Ollama server logs at `$HOME/.ollama/logs/server.log` on macOS, actual prompt/slot log lines and nonrotation, exact full and compact warmups, and stored 24-case blinded cohort/schedule/selection. Do not skip those checks or manually alter models. If log format or context differs, stop and document; do not claim comparability. Standard study resource boundary includes LLM, tools, trace and context auditing; excludes setup/warmups and PDF export. One original interrupted case crosses restart; corrected study separate, matched and untruncated. 153 relevant context calls were saved with matching counts; two completion log lines absent. No direct power/energy readings.

For external full history grant the reviewed exact paths in the archive index via private access; the index itself is not a substitute for the files. Include the matching final and corrective raw traces, metrics, resource_samples.json, context_calls.jsonl, schedules, protocols, offline keys (separate evaluator-only access), original manifest files and development logs. Do not distribute personal logs wholesale; use the saved evaluation-scoped matched context lines and per-request logs. If authorized full snapshot cannot be provided, report reproduction scope as partial. The earlier archive-only READMEs are historical; this guide explains current installation and no longer treats Phase 2 as a proposal.
