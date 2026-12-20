# Final held-out agent evaluation — frozen Bound Evidence
Read `protocol.md` for the prespecified design. All existing training, validation, detector, and agent artifacts remain in their original directories. No changes to `round_c/core.py`, prompts, decision policy, tools, or selected Random Forest. The primary submitted architecture remains compact Bound, even if the full comparator happens to score higher. The final results are for researcher review, not a new model-selection round.

## Requirements
Apple Silicon M2 / 8 GB unified RAM; Ollama 0.40.16; existing local model `netslab-qwen3-4b:latest`, digest 5208f207dd6900183705f975f7c5d495e11e8013aecd6178422628755bb42f64; 4096 context, raw ChatML schema. See `environment.txt`, Phase A setup and `part1_final` instructions. Existing `phase_a/shap_env/bin/python` Python environment with TreeSHAP. No internet required after setup.

## Reproducibility (from project root)
Original run:
```shell
source final_eval/env.sh
shasum -a 256 -c round_c/freeze.sha256
phase_a/shap_env/bin/python -m final_eval.select   # once only; already saved, do not reselect
phase_a/shap_env/bin/python -m final_eval.runner  # new final_eval/runs; existing output protected
phase_a/shap_env/bin/python -m final_eval.score   # only after complete.json; evaluator-only
phase_a/shap_env/bin/python -m final_eval.audit_extract
```
For exact cohort rerun, use existing label-free files and schedule; do not rerun selection:
```shell
source final_eval/env.sh
phase_a/shap_env/bin/python -m final_eval.runner --output final_eval/replay
```
The scorer expects original `runs`; keep replay results separate; use a separate copy of this evaluation folder to score a replay. `round_c.cli` is the normal single-command interface. For a new non-final diagnostic/demo directory:
```shell
CASE=$(tail -1 final_eval/demo.csv | cut -d, -f1)
phase_a/shap_env/bin/python -m round_c.cli investigate --cases final_eval/demo.csv --case-id "$CASE" --output final_eval/demo_replay --pdf
phase_a/shap_env/bin/python -m round_c.cli batch --cases final_eval/demo.csv --output final_eval/omission_replay --diagnostic-no-retrieval
```
The paired harness instantiates the frozen Trial for compact; full only adds the complete permitted observed-feature/reference table, score record, grouped attribution matrix and retrieved passages to the already existing compact request. Actual expanded prompts are recorded in representation events immediately before each request. No extra tools/evidence, class targets, actions or final policy are added to Trial.work. Full is a diagnostic comparator, not a separately optimized agent. Both use the same context and sampling settings; order is randomized and counterbalanced. No result caching; Ollama may reuse shared prefixes. External process enumeration was denied by sandbox; resident estimate from Ollama /api/ps and Python process RSS and unified system available memory are separately logged, not added. Cold initialization and excluded warmup separately recorded, no PDF/JSON formatting beyond live reproducible trace/assessment/metric writes inside per-case wall. The initial preflight monitor failed due to unavailable process enumeration and was interrupted before evaluating any cases; retained logs. 
Evidence-only `blind.csv`, `demo.csv`, and `schedule.json` are runtime inputs; `offline/` contains labels, stratum, scores, and evaluation-only truth and should never be passed to CLI or placed in model messages. All eval JSON, assessment, reports, exact prompts, traces, and sampled resources are retained separately. 

## Interrupted original run
See interruption.md. The first run completed 103/120 investigations before its process stopped. The saved partial case 52 compact was archived and the remaining 17 investigations completed by `python -m final_eval.resume` (once). A read-only `--check-only` validates complete artifacts, and the resumed run refuses to start if existing complete results do not form a prefix of the original locked schedule. The stored final cohort and original order remain identical. The original and resumed runtime segment are analyzed separately; pair 52 crosses the restart. No duplicate evaluation or adjustment of frozen policy. `resume_01/verified_after.json` records preservation of the original 103 complete results. `segment_analysis.py` provides runtime sensitivity checks after scoring. 

## Context audit and limitations
The actual Ollama server warning lines were matched to the saved LLM call time envelopes after evaluation using `context_audit.py`. It confirmed 60 full final requests truncated to 2050 tokens; compact had no matched warnings. Runtime context residency reported 4096, but warnings establish effective per-request limit. Intended full requests were 4846–5409 tokens, and the reported prompt counts are the actually evaluated truncated prompts. Treat the result as a context-overflow stress comparator, **not** a fair untruncated full-versus-compact quality experiment. Do not tune on the final cases. A new, preregistered, context-fit efficiency baseline on separate agent-unseen cases would be needed for an unconfounded comparison, if the author approves. No energy estimate claimed because powermetrics requires administrative privilege. Semantic audit packets and direct qualitative review notes are in offline/; the author should verify the qualitative judgements. No model judge used.

## Package
The study ZIP contains the new evaluation artifacts, trace/resource logs, scripts, freeze hashes, and a copy of the exact frozen implementation source and detector contract/benign reference. The large frozen model and data remain in the original Part 1 release, which is needed to reproduce tool execution. No hosted API dependencies or API secrets are included. Evaluation-only labels/key stay in offline/; do not use them when running the agent. 
