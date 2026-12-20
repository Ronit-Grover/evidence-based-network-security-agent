# Phase A — local feasibility checkpoint (no agent implementation)

Run from the original project root. All scripts read frozen Part 1 artifacts at
`part1_final/release`. Do not move evaluator-only data into any agent runtime.
The original prototype is not edited. The Phase A scripts are experimental
probes, not an implementation of an autonomous investigation.

## Reproduce

The archive includes the observed results. Before reproducing, copy the
checkpoint to a fresh working project or rename `phase_a/results` to a
new, dated archive, then create an empty `phase_a/results`. No prior results
should be overwritten. Preserve the original project .venv pinned environment.

```sh
mkdir -p phase_a/results phase_a/config phase_a/mplcache phase_a/cache
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export MPLCONFIGDIR="$PWD/phase_a/mplcache" XDG_CACHE_HOME="$PWD/phase_a/cache"
.venv/bin/python -m venv phase_a/shap_env
.venv/bin/python -B - <<'PY'
import pathlib
site=pathlib.Path("phase_a/shap_env/lib/python3.12/site-packages")
(site/"frozen_detector_dependencies.pth").write_text(str(pathlib.Path(".venv/lib/python3.12/site-packages").resolve())+"\n")
PY
phase_a/shap_env/bin/python -m pip install shap==0.54.1 slicer==0.0.8 tqdm==4.70.2
.venv/bin/python -B phase_a/prepare_probes.py
phase_a/shap_env/bin/python -B phase_a/shap_probe.py shap_solo
.venv/bin/python -B phase_a/runtime_probe.py --backend ollama
.venv/bin/python -B phase_a/runtime_probe.py --backend llamacpp
# If direct Metal startup fails, retain failure log; CPU fallback:
.venv/bin/python -B phase_a/runtime_probe.py --backend llamacpp_cpu
.venv/bin/python -B phase_a/prepare_reasoning.py
.venv/bin/python -B phase_a/reasoning_probe.py --backend ollama
# Optional small-model comparison; one download if not already available:
ollama pull qwen3:1.7b
.venv/bin/python -B phase_a/reasoning_probe.py --backend ollama --model qwen3:1.7b
.venv/bin/python -B phase_a/compact_actions.py
.venv/bin/python -B phase_a/typed_assessment_probe.py
.venv/bin/python -B phase_a/summarize.py
```

The already-installed Ollama primary tag `netslab-qwen3-4b:latest` points
to Qwen3-4B-Instruct-2507 Q4_K_M. Direct llama.cpp uses the same blob
from the local Ollama store; adjust the path only if the original verified
weight blob is installed elsewhere. Exact GGUF digest recorded in
`runtime_probe.py`, and both model manifests/modelfiles retained. Local-only
HTTP endpoints bound to loopback. The benchmark unloads the tested model
between conditions; do not load other models concurrently. Runtime versions
and package snapshots are retained in config. The initial direct Metal
failure is recorded and CPU results are not GPU-to-GPU comparisons.

The standalone SHAP probe verifies checksum, class mapping, encoded and
grouped attributions, score reconstruction and unseen category behavior.
SHAP uses an isolated virtual environment inheriting frozen dependencies
read-only via a .pth file; the original Python environment is unchanged.

`results/validation_probe_evaluator_only.json` and `results/summary.json`
are **offline evaluation only**. The model sees only the synthetic fixture
or actual blind evidence bundle. The typed replay is an explicitly exposed
validation diagnostic, not an independent or final model-quality experiment.

Raw JSONL files include full backend returns, requests and sampled memory
observations. Backend RSS permissions were limited; reported resident
allocation is not a peak GPU or system memory measurement. CPU child peak
RSS, SHAP worker peak RSS and system available-memory samples are separate.

Do not count invalid contracts as correct decisions. No actual four-tool
autonomous integration or offline-disconnection demonstration occurred in
Phase A.
