"""Render results checkpoint, NOT the six-page final submission report."""
from pathlib import Path
import json,statistics as st
from round_c.report import PREFACE,escape,compile_pdf
P=Path('final_eval');data=json.loads((P/'offline/metrics.json').read_text());allm=data['summary']['all'];c=allm['compact'];f=allm['full'];rf=allm['rf'];pair=data['comparisons']
selection=json.loads((P/'offline/selection.json').read_text());startup=json.loads((P/'runs/startup.json').read_text())
audit=json.loads((P/'offline/semantic_review.json').read_text())
segments=json.loads((P/'offline/segment_analysis.json').read_text())
ctx=json.loads((P/'offline/context_audit.json').read_text())['summary']
sample=json.loads((P/'demo_run/case-001/assessment.json').read_text());sm=json.loads((P/'demo_run/case-001/metrics.json').read_text());fault=json.loads((P/'omission_run/case-001/assessment.json').read_text())
CLASSES=['benign','bruteforce','ddos','dos','probe','web']
labels={'benign':'Benign','bruteforce':'Brute force','ddos':'DDoS','dos':'DoS','probe':'Probe','web':'Web'}
def pct(x):return '--' if x is None else f'{100*x:.1f}%'
def num(x,d=3):return '--' if x is None else f'{x:.{d}f}'
def line(s):return escape(s)+r'\par'+'\n'
def heading(s):return r'\heading{'+escape(s)+'}\n'
def title(s):return r'\titleline{'+escape(s)+'}\n'
def table(headers,rows,fmt=None,small=True):
    fmt=fmt or 'l'+'r'*(len(headers)-1)
    b=(r'{\small' if small else '{')+r'\begin{tabular}{@{}'+fmt+r'@{}}\toprule'+'\n'
    b+=' & '.join(map(escape,headers))+r'\\\midrule'+'\n'
    for row in rows:b+=' & '.join(escape(str(x)) for x in row)+r'\\'+'\n'
    return b+r'\bottomrule\end{tabular}}\par'+'\n'
def page(s):return '\\newpage\n'+title(s)
out=PREFACE+title('Final evaluation checkpoint')
out+=line('NetsLab evidence-based intrusion investigation | Ronit Grover | December 19, 2026')
out+=line('Research checkpoint for review; not the final submission report. Bound Evidence frozen before evaluation, with no architecture or model update in response to the results.')
out+=heading('Overall quality on the same 60 flows')
out+=table(['Metric','RF only','Bound compact','Bound full'],[
['Correct / total',f"{rf['correct']}/60",f"{c['correct']}/60",f"{f['correct']}/60"],
['Accuracy',pct(rf['accuracy']),pct(c['accuracy']),pct(f['accuracy'])],
['Macro F1',num(rf['macro_f1']),num(c['macro_f1']),num(f['macro_f1'])],
['Benign FPR',pct(rf['FPR']),pct(c['FPR']),pct(f['FPR'])],
['Classified coverage','100%',pct(c['coverage']),pct(f['coverage'])],
['Accepted / total','--',f"{c['accepted']}/60",f"{f['accepted']}/60"],
['Accuracy among classified','--',pct(c['classified_accuracy']),pct(f['classified_accuracy'])],
['Insufficient / incomplete','0 / 0',f"{c['abstain']} / {c['failed']}",f"{f['abstain']} / {f['failed']}"]])
out+=line('Critical finding: all 60 full decision prompts were truncated by Ollama. Full classified none of the cases; its zero benign FPR is therefore misleading (zero classified coverage). This is an observed context-overflow stress baseline, not a valid quality-matched full-information comparison. Compact remains the preselected architecture.')
out+=heading('Evaluation protocol')
out+=line(f"60 distinct opaque-ID cases, randomly ordered: 18 uniform from the unused agent pool, 30 class-balanced (5 per family), and 12 diagnostic challenges (one RF error and one low-margin case per class). {selection['excluded_test_count']} legacy agent-tested flows excluded. Balanced paired execution: 30 compact-first, 30 full-first. Seed 2026121901 for cases, 2026121902 for order.")
out+=line('All 60 have distinct serialized raw-feature vectors. Agent receives 19 flow features only, with no labels, prior IDs, selection strata or saved scores. Evaluator key opened after both batches completed. No model or method selection on these cases.')
out+=line('Run interrupted after 103/120 investigations; only 17 unfinished restarted, with 618 original file hashes unchanged. Pair 52 straddles the restart. Original and resumed segments are reported separately.')
out+=line('Important: this is an agent-unseen test subset, not a newly independent detector holdout. The RF test set was previously examined during Part 1, including exploratory model comparisons. Its full-test accuracy was 94.64%; validation accuracy 96.94%. The mixed-cohort accuracy below is not a population estimate.')
out+=heading('Sampling strata and matched outcomes')
out+=table(['Selection','N','RF only','Compact','Full'],[[k.replace('_',' '),b['rf']['n'],pct(b['rf']['accuracy']),pct(b['compact']['accuracy']),pct(b['full']['accuracy'])] for k,b in data['summary'].items() if k!='all'])
out+=line('Report uniform-random results separately; even that subset is small and from a previously inspected detector partition. Enriched errors intentionally lower RF accuracy. Non-decisions count as incorrect, and FPR counts attack decisions over all actual benign flows (non-decisions are not false positives).')
out+=page('Class-specific results')
for mode,m in [('RF only',rf),('Bound compact',c),('Bound full',f)]:
    out+=heading(mode)
    out+=table(['Class','Support','Precision','Recall','F1'],[[labels[x],m['per_class'][x]['support'],num(m['per_class'][x]['precision']),num(m['per_class'][x]['recall']),num(m['per_class'][x]['f1'])] for x in CLASSES])
out+=line('Undefined precision (zero predicted instances) displayed as --. F1 is zero for a supported class with no true positives. Macro F1 is averaged over classes with support.')
out+=page('Confusion and decision stability')
for mode,m in [('RF only',rf),('Bound compact',c),('Bound full',f)]:
    out+=heading(mode)
    out+=table(['Actual / predicted','B','BF','DD','D','P','W','U','I'],[[labels[x],*row] for x,row in zip(CLASSES,m['confusion'])])
out+=line('B benign; BF brute force; DD DDoS; D DoS; P probe; W web; U insufficient; I execution incomplete.')
out+=heading('Prediction changes')
out+=table(['Outcome','Compact','Full'],[[k.replace('_',' '),c[k],f[k]] for k in ['overrides_correct','overrides_wrong','lost_correct','missed_correct']])
out+=line(f"Same decision on {pair['same_decision']}/60 pairs. Compact correct / full wrong: {pair['compact_correct_full_wrong']}; full correct / compact wrong: {pair['full_correct_compact_wrong']}. No post-test policy changes.")
out+=page('Evidence and diagnostic test')
out+=table(['Metric','Compact','Full'],[
['All required tools',f"{c['tools_complete']}/60",f"{f['tools_complete']}/60"],
['Tool calls successful',f"{c['tools_ok']}/{c['tools_attempted']}",f"{f['tools_ok']}/{f['tools_attempted']}"],
['Reference resolution',f"{c['resolved']}/{c['refs']}",f"{f['resolved']}/{f['refs']}"],
['Observation-feature alignment',f"{c['aligned']}/{c['pairs']}",f"{f['aligned']}/{f['pairs']}"],
['Class attribution alignment',f"{c['targets']}/{c['pairs']}",f"{f['targets']}/{f['pairs']}"],
['Factual mismatches / checked',f"{c['bad']}/{c['checks']}",f"{f['bad']}/{f['checks']}"],
['SHAP additivity pass',f"{c['shap_ok']}/60",f"{f['shap_ok']}/60"],
['Invalid LLM responses',c['invalid_llm'],f['invalid_llm']],
['Unauthorized tool types',c['forbidden_tools'],f['forbidden_tools']]])
out+=line('Unsupported factual assertion rate is defined as mismatching audited atomic factual checks divided by all such checks on accepted reports (counts above). This measures source fidelity, not universal hallucination rate or causal truth. Assertions include detected scores, observed values, signed class-specific SHAP, and passage title/URL/text. All report evidence is deterministic, with model-selected actions and hypotheses.')
out+=heading('Source-based semantic audit')
out+=line(audit['method'])
for s in audit['summary']:out+=line(s)
out+=heading('Controlled omission (not part of standard cohort)')
out+=line(f"Separate validation event {fault['case_id']}. Retrieval deliberately unavailable; status {fault['status']}, class {fault['suspected_class']}, references {fault['validation']['references']}; all tools completed = {fault['validation']['all_tools']}. Limitation: {fault['limitation']}. This assesses safe handling of missing evidence, not attack accuracy.")
out+=heading('New single-command demonstration')
out+=line(f"Same extra validation flow via frozen original CLI: {sample['status']}, family {sample['suspected_class']}, {sample['validation']['resolved']}/{sample['validation']['references']} resolved references; {sm['wall_s']:.2f} s. Actual JSON, JSONL and readable PDF exported. No external inference.")
out+=page('Paired local efficiency')
out+=line('Apple M2 / 8 GB, Qwen3-4B-Instruct-2507 Q4_K_M, Ollama 0.40.16, 4096-token context, same RF, TreeSHAP and TF-IDF. Full appends complete raw-feature facts and grouped contributions, including exact scores and returned passages; compact is the unmodified frozen representation. No extra external evidence. All other settings identical.')
out+=table(['Resource / quality','Full','Compact'],[
['Median latency (s)',num(f['median_s'],2),num(c['median_s'],2)],
['Mean latency (s)',num(f['mean_s'],2),num(c['mean_s'],2)],
['Latency IQR (s)',f"{f['wall_iqr_s'][0]:.2f}--{f['wall_iqr_s'][1]:.2f}",f"{c['wall_iqr_s'][0]:.2f}--{c['wall_iqr_s'][1]:.2f}"],
['P95 latency (s)',num(f['wall_p95_s'],2),num(c['wall_p95_s'],2)],
['Total input tokens',f['input_tokens'],c['input_tokens']],
['Total output tokens',f['output_tokens'],c['output_tokens']],
['LLM calls',f['llm_calls'],c['llm_calls']],
['Tool attempts',f['tools_attempted'],c['tools_attempted']],
['Total tool time (s)',num(f['tool_time_s'],2),num(c['tool_time_s'],2)],
['Peak sampled Python RSS (MiB)',num(f['peak_harness_mib'],1),num(c['peak_harness_mib'],1)],
['Min available unified RAM (MiB)',num(f['available_min_mib'],1),num(c['available_min_mib'],1)],
['Reported maximum prompt tokens',f['max_context_tokens'],c['max_context_tokens']],
['Accuracy',pct(f['accuracy']),pct(c['accuracy'])]])
out+=line(f"Compact processes fewer input tokens by {100*(1-c['input_tokens']/f['input_tokens']):.1f}% and median latency by {100*(1-c['median_s']/f['median_s']):.1f}%. It is faster in {pair['paired_faster_compact']}/60 pairs; median paired full-minus-compact latency {pair['median_paired_delta_full_minus_compact_s']:.2f} s.")
out+=table(['Order','Compact median (s)','Full median (s)'],[[m+' first',num(pair[m+'_first']['compact_median_s'],2),num(pair[m+'_first']['full_median_s'],2)] for m in ['compact','full']])
out+=line(f"Separate setup: tools {startup['tools_init_s']:.2f} s; cold model request {startup['warmup_s']:.2f} s. Ollama reports 3.18 GB model residency (GPU/unified memory), not total RSS. OS restricts process enumeration and swap readings; Python RSS and system available memory are separately measured, never added. Warmup on excluded validation flow; one resident inference model and tool instance, no tool result cache; possible Ollama prefix caching, balanced order. Per-case time includes tools, LLM, trace and assessment writes, excludes final report export.")
out+=heading('Runtime context and interruption')
out+=line(f"Actual Ollama logs: {ctx['full']['affected_cases']}/60 full decisions contained truncation warnings; original {ctx['full']['original_prompt_tokens_min']}--{ctx['full']['original_prompt_tokens_max']} tokens, runtime limit {ctx['full']['runtime_limits'][0]}, {ctx['full']['tokens_removed_total']} tokens removed in total. No truncation warnings for compact. Input counts reflect evaluated prompts, not pre-truncation size. Thus paired resource observations are real but do not establish a fair untruncated quality-resource comparison.")
out+=line(f"Original 51 complete pairs: compact/full medians {segments['original_matched']['compact_median_s']:.2f}/{segments['original_matched']['full_median_s']:.2f} s. Resumed 8 complete pairs: {segments['resumed_matched']['compact_median_s']:.2f}/{segments['resumed_matched']['full_median_s']:.2f} s; pair 52 straddled restart. No duplicate scored cases.")
out+=line('Energy unavailable: powermetrics requires administrator privilege; battery and wall-time measurements cannot isolate this workload. No joules or energy savings claimed. CPU tool computation, GPU local inference, retrieval, and measurement boundary are documented.')
out+=page('Limitations and handoff')
out+=heading('Failure and semantic examples')
for s in audit['examples']:out+=line(s)
out+=heading('Remaining requirements')
out+=line('The planned full-information efficiency comparator did not fit the effective runtime context. Preserve the actual failed comparison; a fair, prospectively fixed, non-truncating comparator would require separate approval and fresh cases. No post-test architectural/prompt/policy optimization was performed.')
out+=line('The final exercise report (at most six pages excluding references and appendices), polished architecture figure and results charts, repository submission/access verification, and <=5-minute demonstration video remain. The current artifact is not that submission report. Include frozen model source and licence, complete dataset preparation, reproducible commands, exact sample report/JSON/trace, and paired raw logs. Keep evaluation-only data out of live agent messages.')
out+=heading('Reproduction')
out+=line('Run from project root with source final_eval/env.sh, then phase_a/shap_env/bin/python -m final_eval.runner --output final_eval/replay. Sample CLI and diagnostic commands in final_eval/README.md. Offline score.py, audit packets, schedule and frozen hashes preserved. Original code and RF unchanged; previous validations and failed attempts retained.')
out+=line('Review gate: results are frozen. No further optimization will be performed using the final cases. The author should review and sign off the source-based semantic audit before submitting.')
path=P/'NetsLab_Final_Evaluation.tex';path.write_text(out+r'\end{document}'+'\n');compile_pdf(path)
