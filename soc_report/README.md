# SOC incident report (presentation-only extension)

This directory adds a deterministic LaTeX renderer, separate from the frozen
`round_c/report.py`. The adapter calls the original `round_c.cli.main()` with
only its renderer callback substituted. No detector, tool, prompt, model,
decision policy, validation rule or evaluation result is changed. There are no
new LLM calls in rendering. All prior 2,227 manifest entries match.

## Run on the Mac

From the project root:

```sh
source soc_report/env.sh
phase_a/shap_env/bin/python -m soc_report.cli investigate \
  --cases soc_report/cli_check_blind.csv \
  --case-id flow-94a92ba9d9abafa1f0082834 \
  --output "soc_report/my_run_$(date +%Y%m%d_%H%M%S)" --pdf
```

Use another compatible blind CSV and opaque case ID for another flow. Existing
Ollama and project Python environment are required; no internet after setup.
The existing CLI refuses output directories that already exist. Batch mode
works with the same adapter. The original frozen CLI still produces its
original report, intentionally. Model initialization and residency checks
remain those of the original CLI (4096 context, compact Bound Evidence).

Each case directory contains the original JSON assessment, metrics and trace
plus incident_report.pdf, incident_report.tex, incident_report.md,
report_evidence_index.json and report_render_audit.json. The source compiles
offline using the existing cached Tectonic packages, as in the original CLI.
To regenerate only presentation from an already completed case:

```sh
source soc_report/env.sh
phase_a/shap_env/bin/python -m soc_report.render_saved soc_report/demo_run/case-001
```

## Demonstration and checks

- Seeded blind validation draw 2026121908, not selected using labels or scores.
  Excluded listed past case IDs and matching string-form feature vectors.
  DDoS suspected; RF score 0.944238083; all tools complete; 19/19 references,
  9/9 observation links and target mappings; 8.752 s investigation wall time.
- First end-to-end call completed the investigation, but PDF compilation
  failed due to unavailable cached array.sty; after removal, a missing math
  font also failed compilation. Both were presentation-only failures.
  The successful report was regenerated from saved evidence, without
  re-investigation. Logs preserved.
- A second seeded blind draw 2026121909 (excluding the first) verifies the
  corrected single-command integration. Web suspected; RF score 0.923611111;
  13/13 references, 6/6 links and target mappings, 5.556 s investigation wall
  time. CLI exited zero and saved PDF, TeX, JSON and trace. No ground truth
  inspected; neither run belongs to final evaluation cohorts.
- Both 4-page PDFs rendered and every page visually inspected. The fourth
  page is a dedicated audit appendix rather than crowding the narrative.
- Archived outcomes for six families, an abstention and incomplete tool run
  compiled, and generated references, RF charts and signed card numbers
  checked against traces. No archived cases were reinvestigated.
- Run verification: `phase_a/shap_env/bin/python -m soc_report.verify_render`.
  Render regression copies only evidence into this directory; original
  files untouched. `python3 soc_report/verify_frozen.py` checks all previous
  manifests. See verification_results.json, integrity.json and freeze logs.

## Interpretation limits

All scores are uncalibrated. SHAP values are grouped feature attribution, not
causation. Benign percentiles are descriptive, not attack thresholds. The PDF
rounds display values but the full exact trace and evidence index retain
numeric precision and all 114 class-feature attribution records when explain
succeeds. Only the primary explained class appears in the full flow table;
reviewed alternatives are shown with separate class-specific selected links.
Reference IDs are compact with the run prefix documented, and may be
resolved exactly in the accompanying index. The renderer cannot infer
unobserved attack mechanisms, ground truth, causality or incident impact;
guidance comes from the actual frozen retrieval, observations and existing
class guidance. A validation pass is not proof that the classification is
correct. Memory usage is sampled, not energy; unavailable swap remains
unavailable. The new report does not measure or alter evaluation accuracy.

## Final presentation revision (approved four-page structure)

The renderer now separates the four executive questions, expands key
abbreviations, identifies feature names alongside raw identifiers, treats
IP protocol numbers as categorical identifiers (saved numeric reference
statistics retained for replication), and uses three-decimal headline
scores with exact stored class scores in the technical appendix. The primary
class register prints full-precision SHAP and reference values; all exact
records remain in the unchanged evidence JSON. Memory statistics are
displayed in binary units and missing readings remain unavailable.

Both approved demonstrations were regenerated from saved traces, not
reinvestigated. Both four-page PDFs were visually checked; all 19 features,
six scores, 114 attribution records, prior trace hashes and validation
references were checked. All 2,227 prior manifest entries matched.
The initial revision's PDFs, LaTeX, evidence views and renderer remain in
presentation_v1/. The finalized renderer is soc_report/renderer.py.
See presentation_final_verification.json and presentation_final.sha256.
