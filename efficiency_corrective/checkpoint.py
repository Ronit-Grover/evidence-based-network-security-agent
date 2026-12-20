"""Corrective experimental checkpoint only, not the final exercise report."""
import json,statistics as st
from pathlib import Path
from round_c.report import PREFACE,escape,compile_pdf
P=Path('efficiency_corrective');d=json.loads((P/'offline/metrics.json').read_text());a=d['summary']['all'];c=a['compact'];f=a['full'];rf=a['rf'];p=d['paired_resources'];q=d['paired_quality'];sem=json.loads((P/'offline/semantic_review.json').read_text())
def line(s):return escape(str(s))+r'\par'+'\n'
def head(s):return r'\heading{'+escape(s)+'}\n'
def title(s):return r'\titleline{'+escape(s)+'}\n'
def page(s):return '\\newpage\n'+title(s)
def pct(v):return '--' if v is None else f'{v*100:.2f}%'
def num(v,n=3):return '--' if v is None else f'{v:.{n}f}'
def tab(h,rs):
 z=r'{\small\begin{tabular}{@{}l'+'r'*(len(h)-1)+r'@{}}\toprule'+'\n'
 z+=' & '.join(map(escape,h))+r'\\\midrule'+'\n'
 for row in rs:z+=' & '.join(escape(str(x)) for x in row)+r'\\'+'\n'
 return z+r'\bottomrule\end{tabular}}\par'+'\n'
out=PREFACE+title('Corrective efficiency study')
out+=line('NetsLab | Ronit Grover | December 19, 2026 | Experimental checkpoint for review, not the final submission report.')
out+=head('Context failure resolved empirically')
out+=line('Original 4,096-token slot: intended full prompts 4,846--5,409 tokens exceeded the slot; 60/60 full decisions truncated to 2,050 tokens and abstained. Thus that comparison is a preserved context-overflow failure, not a fair quality comparison. 2,050 was an observed overflow target, not a demonstrated configured capacity. The corrected 8,192-token slot processed 4,999 tokens in a direct excluded warmup; both live warmups passed. All scored requests were inspected through Ollama server log envelopes and API counters.')
out+=tab(['Context check','Compact','Full'],[['Verified requests',f"{c['context_verified']}/{c['context_calls']}",f"{f['context_verified']}/{f['context_calls']}"],['Max prompt tokens',c['max_prompt_tokens'],f['max_prompt_tokens']],['Min output headroom',c['minimum_output_headroom'],f['minimum_output_headroom']]])
out+=line('Same Qwen3-4B-Instruct-2507 Q4_K_M digest, Ollama 0.40.16, M2 8 GB, original Bound policy and four tools, RF/TreeSHAP/TF-IDF, generation settings and budgets. Full adds all returned raw-feature/reference rows, scores, grouped SHAP contributions, and passages to the compact task. This is a redundant full representation, not an optimized full encoding. Both use the same 8,192 context and 150 max output tokens.')
out+=head('Matched quality results (24 new cases)')
out+=tab(['Metric','RF only','Compact','Full'],[['Accuracy',pct(rf['accuracy']),pct(c['accuracy']),pct(f['accuracy'])],['Correct',f"{rf['correct']}/24",f"{c['correct']}/24",f"{f['correct']}/24"],['Macro F1',num(rf['macro_f1']),num(c['macro_f1']),num(f['macro_f1'])],['Benign FPR',pct(rf['FPR']),pct(c['FPR']),pct(f['FPR'])],['Coverage','100%',pct(c['coverage']),pct(f['coverage'])],['Accepted','--',c['accepted'],f['accepted']],['Abstain / incomplete','0 / 0',f"{c['abstain']} / {c['failed']}",f"{f['abstain']} / {f['failed']}"]])
out+=line(f"Matched decisions equal {q['same_decision']}/24. Compact uniquely correct {q['compact_correct_full_wrong']}; full uniquely correct {q['full_correct_compact_wrong']}. Correct/incorrect RF overrides respectively: compact {c['overrides_correct']}/{c['overrides_wrong']}, full {f['overrides_correct']}/{f['overrides_wrong']}. All non-decisions are counted as incorrect.")
out+=line('Class-balanced diagnostic cohort: four per family (three seeded uniform, one bottom-margin-quartile flow), no earlier agent IDs or prior final raw vectors, all unique; 12 orders each, class-stratified. No population prevalence inference. RF test partition previously inspected. API input contains no label or strata. Same bound decisions; no post-test tuning.')
out+=page('Class results and evidence')
for m,k in [(rf,'RF only'),(c,'Compact'),(f,'Full')]:
 out+=head(k)
 out+=tab(['Family','Support','Precision','Recall','F1'],[[cls,m['per_class'][cls]['support'],num(m['per_class'][cls]['precision']),num(m['per_class'][cls]['recall']),num(m['per_class'][cls]['f1'])] for cls in ['benign','bruteforce','ddos','dos','probe','web']])
out+=head('Trace and factual validation')
out+=tab(['Metric','Compact','Full'],[['All required tools',f"{c['tools_complete']}/24",f"{f['tools_complete']}/24"],['Successful tools',f"{c['tools_ok']}/{c['tools_attempted']}",f"{f['tools_ok']}/{f['tools_attempted']}"],['Resolved refs',f"{c['resolved']}/{c['refs']}",f"{f['resolved']}/{f['refs']}"],['Observation/SHAP mapping',f"{c['aligned']}/{c['pairs']}",f"{f['aligned']}/{f['pairs']}"],['Class/SHAP mapping',f"{c['targets']}/{c['pairs']}",f"{f['targets']}/{f['pairs']}"],['Factual mismatches/checks',f"{c['bad']}/{c['checks']}",f"{f['bad']}/{f['checks']}"]])
out+=line('Factual mismatch rate uses atomic numerical/source checks on accepted reports, not a universal hallucination or semantic correctness score. Undefined class precision shown as --.')
out+=page('Paired measurements')
out+=tab(['Resource measure','Full','Compact','Reduction'],[
 ['Median wall (s)',num(f['median_s'],2),num(c['median_s'],2),pct(1-c['median_s']/f['median_s'])],
 ['Mean wall (s)',num(f['mean_s'],2),num(c['mean_s'],2),pct(1-c['mean_s']/f['mean_s'])],
 ['Total input tokens',f['input_tokens'],c['input_tokens'],pct(1-c['input_tokens']/f['input_tokens'])],
 ['Total output tokens',f['output_tokens'],c['output_tokens'],pct(1-c['output_tokens']/f['output_tokens'])],
 ['Total LLM time (s)',num(f['llm_time_s_total'],2),num(c['llm_time_s_total'],2),pct(1-c['llm_time_s_total']/f['llm_time_s_total'])],
 ['Total tools time (s)',num(f['tool_time_s_total'],2),num(c['tool_time_s_total'],2),pct(1-c['tool_time_s_total']/f['tool_time_s_total'])],
 ['LLM calls',f['llm_calls'],c['llm_calls'],pct(1-c['llm_calls']/f['llm_calls'])],
 ['Tool calls',f['tools_attempted'],c['tools_attempted'],pct(1-c['tools_attempted']/f['tools_attempted'])],
 ['Peak sampled Python RSS MiB',num(f['peak_harness_mib'],1),num(c['peak_harness_mib'],1),'--'],
 ['Minimum available RAM MiB',num(f['available_min_mib'],1),num(c['available_min_mib'],1),'--'],
 ['Model allocation GB',num(f['residency_bytes']/1e9,3),num(c['residency_bytes']/1e9,3),'--'],
 ['Cached input tokens',f['cached_tokens'],c['cached_tokens'],'--']])
out+=line(f"Compact faster in {p['wall_s']['compact_lower']}/24 pairs. Median paired latency difference {p['wall_s']['median_paired_full_minus_compact']:.2f} s; paired difference IQR {p['wall_s']['delta_iqr'][0]:.2f}--{p['wall_s']['delta_iqr'][1]:.2f} s. Median paired input-token difference {p['input_tokens']['median_paired_full_minus_compact']:.0f}. Wall-time IQR compact {c['latency_iqr'][0]:.2f}--{c['latency_iqr'][1]:.2f} s; full {f['latency_iqr'][0]:.2f}--{f['latency_iqr'][1]:.2f} s.")
out+=tab(['Execution order','Compact median (s)','Full median (s)'],[[k+' first',num(q[k+'_first']['compact_median_s'],2),num(q[k+'_first']['full_median_s'],2)] for k in ['compact','full']])
out+=line('Duration includes LLM, tools/retrieval, trace/metrics and symmetric log verification; report export and cold initialization excluded. One resident model and tool instance, balanced order, no result caching; prefix caching counted. Sustained fanless load and background apps may affect timing. Cold probe min sampled available RAM 19.8 MiB; steady inference succeeded but model memory pressure remains high. Model allocation is not total peak memory. OS restrictions prevent complete process/VRAM/swap monitoring.')
out+=line('Energy unavailable. Nonprivileged powermetrics required superuser privileges in earlier check. Neither fewer tokens nor shorter elapsed time is a measured energy saving.')
out+=page('Scientific interpretation and review gate')
out+=head('Qualitative evidence review')
for s in sem['notes']:out+=line(s)
out+=head('Prior frozen findings (not pooled)')
out+=line('RF validation 96.94%, test 94.64%, test macro F1 0.7907; benign F1 0.6721 and brute-force F1 0.2189. Group-based split; prior test exposure; no timestamp use. Historical agent 10/24 on enriched obsolete-RF cases. Phase A 8/12 matched validation reasoning; Phase B 8/12, 10 accepted. Bound validation 17/20 (RF 17/20, old agent 16/20); compact final quality 47/60, matched RF 48/60, random stratum 17/18 both. Final compact quality had 60/60 completed, 1,011/1,011 refs, 474 aligned pairs, 0/4,686 factual mismatches, one incorrect override. Prior controlled omission exposed missing knowledge without fabricating citations.')
out+=head('Submission readiness')
out+=line('Parts 1--3 complete as implemented: frozen detector and preprocessing, four real local tools, bounded agent, evidence IDs and validated structured incident reports. Part 4 quality and corrected context-fit resource comparison completed on their separate fixed cohorts. Semantic judgements need author sign-off; flow-level evidence cannot establish credential attempts, scans, exploit payload, distributed sources, or service loss.')
out+=line('Mandatory remaining deliverables: six-page main report plus references/appendix; <=5-minute live demo with local model ID, actual tool results/call IDs, evidence-linked final assessment and comparison; accessible repository with source, environment, license/model/data instructions, raw logs and reproduction commands; sample PDF/JSON/trace as separate artifacts. No final report/preparation or additional optimization in this study.')
out+=line('Discuss figures next: architecture with tools and offline label boundary; group-split detector pipeline; per-class/confusion results; paired latency/tokens and quality panel; one actual evidence-to-conclusion trace with uncertainty or failure. Detailed matrices/raw traces in appendix/repo. See readiness.md for requirement-by-requirement checklist.')
out+=line('Reproduce using README.md; all new script, protocol, blind cohort, offline key, schedule, preflight logs, exact per-request server context checks, trace JSONL, raw memory samples and offline scoring included in separate study ZIP. Prior artifacts checked unchanged.')
path=P/'NetsLab_Corrective_Efficiency_Checkpoint.tex';path.write_text(out+r'\end{document}'+'\n');compile_pdf(path)
