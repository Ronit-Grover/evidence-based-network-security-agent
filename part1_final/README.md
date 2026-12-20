# NetsLab — Part 1 frozen reference detector

Approved December 18, 2026. Operational reference: `rf75_more_features`
(`netslab-rf75-mf50-depth30-seed73-v1`). No new hyperparameter choice.
Part 2 remains an architecture **proposal only**.

## Directory boundary

- `part1_final/release/agent_inputs/`: frozen detector, feature/class contract,
  training-only benign reference, blinded flow tables. Future tools must scope
  access to the current case. Only trusted joblib artifacts should be loaded.
- `part1_final/release/evaluator_only/`: labels, per-flow predictions, scores and
  prior case ID mappings. Never give this directory to the agent.
- `part1_final/release/evidence/`: provenance, full metrics, original profile,
  reproducibility checks, independent RF study results (including unsuccessful
  variants), and preservation records. Never use this retrospective error
  analysis as live evidence or as a prompt example with ground truth.
- `part1_final/NetsLab_Part1_Final.pdf`: LaTeX finalization record.
- `part1_final/NetsLab_Part2_Architecture.pdf`: LaTeX design draft; no execution.
- `src/detector.py`, `scripts/optimize_rf.py`, `rf_review/prepare.py`:
  preserved code dependencies for the read-only replay. The old optimizer and
  verification exporter are included for provenance; do not invoke them when
  simply replaying the release.
- Source CSV is not redistributed. Supply the same local file with SHA-256
  656ff0fe4a5b2a4234a6916d2a24e57ba96a1302fb01f5ea3d32aea3090420f9.

## Full read-only reproduction

From the root of the extracted archive, with Python 3.12.3, install the exact
environment in `requirements-part1.txt` into a virtual environment. Use the
existing project environment on the original Mac if available. Then:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 python -B -m part1_final.replay_release \
  --csv /absolute/path/to/Network_Dataset.csv
```

The command checks the source hash, partitions, model hash, preprocessing,
benign reference, fitted sample, labels, opaque case ordering, every class
score and every confusion matrix. It does not write or overwrite any model or
results. The byte-identical stored model is authoritative; a refit can differ
in floating-point summation at numerical rounding level.

## Standalone inference (no LLM)

```sh
python -B -m part1_final.predict \
  --bundle part1_final/release/agent_inputs \
  --input part1_final/release/agent_inputs/test_flows.csv \
  --output fresh_test_predictions.csv
```

The input must have exactly the frozen schema. Output is a new file (existing
files are rejected). Six probability estimates are uncalibrated; the selected
class is the unmodified argmax. For future agent integration, invoke the model
on only the authorized case. This standalone command is not the agent.

## Prior experiments

The original project directories remain intact. The independent review archive,
including its validation-winning model, scripts and detailed results, was
previously saved as NetsLab_RF_Study.zip (private research archive).
The previous RF review is mirrored in this bundle. All 406 inventoried prior
files were hash-checked against the pre-release snapshot (see preservation
check). The archive does not duplicate every earlier experimental model or
historical trace; keep the original project and the independent study archive.

## Dataset and proposed model references

- https://www.kaggle.com/datasets/netslabdemo/netslab-5g-oran-idd
- https://doi.org/10.1109/IEEEDATA.2025.3614167
- https://ollama.com/library/qwen3%3A4b-instruct-2507-q4_K_M
- https://huggingface.co/zai-org/GLM-5.3-Flash
- https://build.nvidia.com/z-ai/glm-5-3-flash/build

Kaggle metadata version 4 is documented separately from the local file checksum.
The test partition was previously inspected, and the human approval of the
reference followed comparisons on that partition. The final selection is not
an independent holdout result. There is no claim of fresh generalization.
