# Energy-Efficient AI Agent for Evidence-Based Network Intrusion Investigation

Academic code exercise for UCD NetsLab. A lightweight, fully local tool-using system investigates a single blinded network flow and returns traceable provisional security assessments. It is an academic prototype, not a production intrusion detection or incident confirmation system.

## Research objectives and contributions
1. **Six-class detector:** group-disjoint training/validation/test preparation and a lightweight Random Forest, with detailed failure analysis rather than accuracy alone.
2. **Local Bound Evidence agent:** actual traffic inspection, RF prediction, class-specific TreeSHAP explanation and TF-IDF knowledge retrieval. The custom Python harness constrains action selection, binds observation and attribution IDs before final classification, validates evidence and produces an auditable SOC report.
3. **Matched compact representation:** task-specific evidence selection reduces input-token consumption and latency while retaining complete underlying traces. An equal-context paired diagnostic comparison explicitly corrects the unsuccessful truncated initial comparator.

[System architecture (vector PDF)](submission_docs/agent_architecture.pdf)

```text
Blinded flow -> Python Bound Evidence <- local Qwen3-4B via Ollama
              |  inspect   detect  explain  retrieve
              v
        actual evidence records + class-specific cards
              -> deterministic validator -> assessment JSON / JSONL trace / SOC PDF
Offline evaluator keys -> separate scoring only (never runtime prompt)
```

## Principal findings

| Experiment | Result | Scope |
|---|---|---|
| Frozen RF | 96.94% validation accuracy; 94.64% test; test macro F1 .7907 | 226,511 validation and 309,988 previously inspected test rows; later retention informed by exposed test |
| RF benign / brute force | F1 .6721 / .2189; benign test FPR 25.39% | Severe minority error, group shift |
| Final quality | RF 48/60 vs. agent 47/60; macro F1 .7581 vs. .7453 | New agent-unseen cases from inspected detector test partition; random/balanced/challenge mixture |
| Random subgroup | RF and agent 17/18 | Small random subset, not whole-cohort accuracy |
| Evidence | 60/60 complete, 264/264 successful tools, 1,011/1,011 refs, 474/474 pairs, 0/4,686 checked atomic mismatches | Structural and numerical fidelity; qualitative semantic errors remain |
| Corrective comparison | Same 24 decisions; 19/24 correct each; median 45.42→11.81 s; input tokens 160,709→37,920 | 74.0% lower median latency, 76.4% fewer input tokens; same 8192 context, no detected truncation in 153 requests |

No classification uplift or measured energy/carbon savings are claimed. Incorrect override, FTP-group errors, benign traffic ambiguity and failed context comparison are preserved. Class scores are not calibrated probabilities of actual attack. SHAP attribution describes model behaviour, not attack causation. Single-flow records lack packet payload, authentication and population-level attack evidence. Semantic audit was assistant-supported and author-approved, not independently rated. Hosted GLM attempts timed out historically; no proprietary or hosted backend in final agent.

## Hardware and quick start

Tested MacBook Air M2, 8 GiB unified RAM, macOS arm64, Python 3.12.3, Ollama 0.40.16, Qwen3-4B-Instruct-2507 GGUF Q4_K_M (2,497,280,480 bytes), Tectonic for PDF. Python pinned dependencies in requirements.txt. The open Qwen licence is Apache 2.0. No Ollama weights, venv, cache, raw dataset or serialized detector committed automatically.

Install the exact trusted RF artifact separately from the [v1.0.0 frozen Random Forest release](https://github.com/Ronit-Grover/evidence-based-network-security-agent/releases/tag/v1.0.0). Download **netslab-frozen-rf-v1.zip** from the release assets (the GitHub-generated source archives do not contain the detector). The detector is 39,521,386 bytes; SHA-256: c3fa1568615e8f2616c200a601eb0bf04e7ba0296f810a6dfaf4eb38705add9a. Verify the release ZIP and its internal manifest before installation. The repository alone does not contain the model; the exact Qwen artifact and local dependencies are also required. Do not load untrusted serialized objects. See [Reproducibility](submission_docs/REPRODUCIBILITY.md) for complete commands, exact alias and GGUF hashes, model sources, local setup, offline PDF cache, unit tests and historical replay. Use new output paths.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
# Download netslab-frozen-rf-v1.zip from the v1.0.0 release page first.
RF_RELEASE_ZIP="$HOME/Downloads/netslab-frozen-rf-v1.zip"
printf '%s  %s\n' '21f7a145f4f94a063559981caf6c4089ba8efb76640c97bef0b678f2b2ca0204' "$RF_RELEASE_ZIP" | shasum -a 256 -c -
mkdir -p .local
RF_RELEASE_DIR=$(mktemp -d "$PWD/.local/rf-release.XXXXXX")
unzip -q "$RF_RELEASE_ZIP" -d "$RF_RELEASE_DIR"
(cd "$RF_RELEASE_DIR" && shasum -a 256 -c SHA256SUMS.txt)
.venv/bin/python setup-artifacts.py "$RF_RELEASE_DIR"
ollama pull qwen3:4b-instruct
ollama create netslab-qwen3-4b -f Modelfile.local
# Verify exact hashes, local Ollama alias and PDF cache as described in REPRODUCIBILITY.md.
shasum -a 256 -c round_c/freeze.sha256
.venv/bin/python -B -m unittest discover -s part2/tests
./run-local.sh investigate --cases soc_report/cli_check_blind.csv --case-id flow-94a92ba9d9abafa1f0082834 --output "runs-local/assessor-$(date +%Y%m%d-%H%M%S)" --pdf
```

See existing [web incident PDF](soc_report/NetsLab_SOC_Web_Investigation_Final.pdf), [DDoS incident PDF](soc_report/NetsLab_SOC_DDoS_Investigation_Final.pdf), and matching web [assessment](soc_report/cli_check_run/case-001/assessment.json), [trace](soc_report/cli_check_run/case-001/trace.jsonl), [evidence index](soc_report/cli_check_run/case-001/report_evidence_index.json) after authorization of derived files. Outputs include trace and resource records, with explicit alternatives and uncertainty.

## Data, detector and evidence methods

NetsLab-5GORAN-IDD: https://www.kaggle.com/datasets/netslabdemo/netslab-5g-oran-idd , saved Kaggle v4 metadata (13 August 2025), [dataset descriptor](https://doi.org/10.1109/IEEEDATA.2025.3614167), CC BY 4.0. Download only the exact Network_Dataset.csv; check the recorded SHA-256 (guide). Filter conflicts/duplicates, split by endpoint-pair/port/protocol groups, train-only median/mode and one-hot preprocessing, capped sampling and class weighting. No chronology without timestamps; group separation does not prove independent campaigns. Original code, metrics and failed alternatives are preserved; operational 94.64% detector retained without retraining. See [traceability map](submission_docs/REPORT_ARTIFACT_MAP.md).

The 19 observed fields and class scores are retrieved from actual tools. TreeSHAP explains each class-specific uncalibrated RF score with additive signed contributions. Local TF-IDF over eight source-attributed passages returns security guidance. LLM selects actions from a bounded schema, may request follow-up and abstain; validator checks all required tools, case-scoped IDs and matching observations/classes. No uncited observation or unexecuted tool claim should pass structural validation, yet structural validity does not guarantee scientific interpretation.

## Repository layout

| Path | Purpose |
|---|---|
| src/, scripts/, rf_review/ | Historical detector preparation, training, negative experiments, metrics |
| part1_final/ | Frozen model contract, benign statistics, trusted artifact installer dependencies, evaluation/replay |
| part2/agent.py, part2/knowledge/passages.json | Executable inspection, detector, TreeSHAP and TF-IDF; source-attributed passages |
| round_c/core.py, cli.py, freeze.sha256 | Frozen Bound Evidence schemas, prompts, policy, validator, runtime metrics |
| soc_report/ | Frozen final PDF renderer, sample report/assessment/trace |
| phase_a/, part2/, round_c/ | Development provenance, no hosted runtime dependency |
| final_eval/, efficiency_corrective/ | Fixed cohorts/protocols, raw traces, resource data, scoring scripts; labels only in offline evaluation |
| submission_docs/ | This guide, report-to-artifact map, license/availability, reproduction helper |
| runs-local/ | New local outputs; ignored by Git |

## Reproduction scope and attribution

- [Reproducibility guide](submission_docs/REPRODUCIBILITY.md): quick-start, standalone methodology reconstruction, and complete historical archive verification/replay.
- [Report artifact map](submission_docs/REPORT_ARTIFACT_MAP.md): every report page, table, figure and related source/result/log paths.
- [Publication and access decisions](submission_docs/PUBLICATION_DECISIONS.md): author approval required; no secret, raw dataset, evaluator keys or archive dump to public Git.
- [Knowledge sources](submission_docs/KNOWLEDGE_AND_DEPENDENCIES.md): passage IDs, primary-source URLs, external package evidence and licences.
- Original report is six main pages plus references and appendices. The research archive preserves negative results and exact source hashes. The controlled assessor evidence package is shared separately with named assessors, subject to distribution approval; it includes offline evaluation keys that must never enter the agent runtime. The public repository is not a complete historical archive. All proposed public data/trace distributions are subject to approval. The author must select the code licence. No licence is automatically granted by this README.
