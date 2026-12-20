"""Build an evidence-backed Phase B LaTeX checkpoint from saved measurements."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent; R=ROOT/'results'
def esc(s):
    d={'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}
    return ''.join(d.get(c,c) for c in str(s))
def main():
    x=json.loads((R/'fresh_validation_metrics.json').read_text());m=x['metrics'];n=m['n_expected'];rows=x['rows']
    start=json.loads((R/'fresh_validation_run/startup.json').read_text()); cold=json.loads((R/'dev_smoke_retry/startup.json').read_text())
    def ratio(k):return f"{m[k]}/{n} ({100*m[k]/n:.1f}\\%)"
    pre=r'''\documentclass[10pt,letterpaper]{article}
\usepackage[margin=.76in,footskip=.38in]{geometry}
\usepackage{booktabs,xcolor}
\definecolor{navy}{HTML}{19344A}
\definecolor{teal}{HTML}{006962}
\setlength{\parindent}{0pt}
\setlength{\parskip}{5pt}
\setlength{\emergencystretch}{2em}
\newcommand{\head}[2]{{\sffamily\small\bfseries\color{teal} NETSLAB / PHASE B \hfill #1\par}\vspace{3pt}{\color{navy}\hrule}\vspace{8pt}{\sffamily\LARGE\bfseries\color{navy}#2\par}\vspace{3pt}}
\newcommand{\sub}[1]{\par\vspace{4pt}{\sffamily\large\bfseries\color{teal}#1\par}\nopagebreak}
\begin{document}
\head{19 DECEMBER 2026}{Local agent implementation and validation}
Ronit Grover \hfill Phase B checkpoint --- not final evaluation
\sub{Scope and hosted comparator}
The exact frozen 94.64\% test reference Random Forest and its preprocessing
were preserved. Phase A Qwen3-4B/Ollama, TreeSHAP, and TF-IDF were retained.
GLM-5.3-Flash appeared in the NVIDIA endpoint catalogue; two authorized
sanitized Phase A requests timed out after 80.71 and 50.67 s (the second
streamed with low reasoning effort). No hosted classifications, contract
scores, latencies of successful responses or token measurements are available.
Do not infer relative capability from these service failures.
\sub{Failure analysis and design changes}
In Phase A, Qwen3-4B got 8/12 correct while RF got 9/12. All 12 met the
syntactic evidence contract, yet prose could misstate feature magnitude or
apply an attribution to a different class. Thus syntax alone did not ensure
semantic faithfulness. The historical 24-case sample intentionally contained
two RF-correct and two RF-incorrect cases per class, fixing its RF accuracy at
12/24; the agent got 10/24. This is a difficulty-selected cohort, not a population
estimate. LLM capability versus evidence/prompt effects cannot be isolated
without the failed hosted comparison and additional controlled tests.
The new custom harness executes four real tools; it exposes only allowed
actions and scoped identifiers, checks class-specific SHAP and additivity,
uses a deterministic renderer, supports abstention, and bounds optional
follow-ups. A guarded alternative requires the second-ranked RF class within
0.25 margin, a positive attribution for that class matching an observation,
and alternative-specific guidance. This is a heuristic, not calibration or
causal proof. Nine guard unit tests passed, including a permitted alternative,
abstention, invalid identifier, wrong class and unauthorized action.
\sub{Validation protocol}
Seed 19373; one seeded random and one bottom-margin-quartile validation
case per class, excluding all twelve Phase A cases. Labels and precomputed
predictions held in evaluator-only file; no test cases accessed. The sample is
stratified and difficulty-enriched, not representative of traffic prevalence.
The frozen action logic was evaluated sequentially on one local Ollama model.
A failed final contract or abstention counts against exact-label accuracy.
'''
    pre+=r'\sub{Measured fresh validation results}'+'\n'
    pre+=r'\begin{tabular}{@{}ll@{}}\toprule Metric & Result\\\midrule'+'\n'
    kv=[('RF-only accuracy',f"{m['rf_correct_expected']}/{n} ({100*m['rf_correct_expected']/n:.1f}\\%)"),('Agent exact-label accuracy',ratio('agent_correct')),('Accepted assessments',ratio('accepted')),('All four tools completed',ratio('all_tools')),('Accepted assessments with valid refs',f"{m['valid_refs']}/{m['accepted']}"),('Abstentions / incomplete',f"{m['abstained']} / {m['execution_failure']}"),('Correct / incorrect overrides',f"{m['correct_override']} / {m['incorrect_override']}"),('Tool successes / attempts',f"{m['tool_successes']} / {m['tool_attempts']}"),('Median wall time',f"{m['median_wall_s']:.2f} s"),('Total input / output tokens',f"{m['total_input_tokens']:,} / {m['total_output_tokens']:,}"),('Minimum available RAM',f"{m['min_available_mib']:.1f} MiB"),('Peak harness RSS',f"{m['peak_harness_rss_mib']:.1f} MiB")]
    for k,v in kv:pre+=esc(k)+' & '+v+chr(92)*2+'\n'
    pre+=r'\bottomrule\end{tabular}'+'\n'
    pre+=r'\newpage\head{19 DECEMBER 2026}{Case results and operation}'+'\n'
    pre+=r'\sub{Individual case decisions (validation only)}'+'\n'+r'\begin{tabular}{@{}rllllr@{}}\toprule Index & Truth & RF & Agent & Status & Seconds\\\midrule'+'\n'
    for i,r in enumerate(rows,1):
        pre+=' & '.join(map(esc,[i,r['true'],r['rf_prediction'],r['agent_class'] or '--','accepted' if r['accepted'] else 'incomplete',f"{r['wall_s']:.1f}"]))+chr(92)*2+'\n'
    pre+=r'\bottomrule\end{tabular}'+'\n'
    pre+=r'\sub{Evidence checks and hardware}'+'\n'
    pre+=f"Among accepted assessments, {m['attribution_target_valid']} had target-consistent attributions, {m['observation_matches_attribution_feature']} matched the selected observation feature to the attribution feature, and {m['knowledge_topic_related']} selected a related retrieval topic. These checks do not prove a network incident. Factual values are rendered from stored evidence rather than authored prose; semantic adequacy still requires manual review. Cold startup had {cold['initial']['available_mib']:.1f} MiB available before tool load, {cold['memory_after']['available_mib']:.1f} MiB after model warmup. Ollama reported 3,181,631,242 bytes allocation, not separately measured peak runner RSS. Warm batch init took {start['tools_init_s']:.2f} s for tools and {start['model_warmup_s']:.2f} s for model warmup. Swap telemetry unavailable. Sequential execution, persistent explainer, 4096 context and unloading at exit reduce overhead but do not guarantee enough physical memory on every machine.\n"
    pre+=r'''\sub{Reproduction and remaining limitations}
Use the saved Python package, original Part 1 release folder, existing Phase A
SHAP environment and local model. Run the CLI on a blind CSV; the offline
evaluator is separate. See the checkpoint README for commands and artifact
paths. Evidence JSON, report source, chronological traces and raw timing records
are retained. No final test evaluation or full versus compact paired benchmark
has been performed in this phase. Do not claim a representative accuracy or
that a correlation or attribution proves an attack. Single flow data cannot
establish repeated FTP credentials, scans, distributed senders, service harm or
web payload exploitation. The accuracy gate was not met: two DoS cases attempted DDoS conclusions with
DoS-specific attributions and timed out at the call budget; two RF mistakes
were preserved. The next candidate should bind final-class and attribution IDs
in the same action, so invalid cross-class pairs are not selectable, and require
an actual observation for the attributed feature. Validate separately before
any final held-out evaluation. No change to the decision logic was made after
seeing these fresh case labels.
\end{document}
'''
    (ROOT/'NetsLab_Phase_B_Checkpoint.tex').write_text(pre)
if __name__=='__main__':main()
