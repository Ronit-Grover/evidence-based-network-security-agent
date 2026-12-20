"""LaTeX checkpoint, generated after blind inference and offline scoring."""
from pathlib import Path
import json,statistics as st
from .report import PREFACE,escape,compile_pdf
R=Path('round_c')
def read(p):return json.loads((R/p).read_text())
data=read('offline/metrics.json')
summary=data['summary'];table=summary['all'];rows=data['rows'];seq=['rf','old','bound','contrast']
names=dict(rf='Random Forest',old='Phase B',bound='Bound evidence',contrast='Contrast + verify')
chosen=(R/'offline/chosen.txt').read_text().strip()
latex=[PREFACE,r'{\sffamily\small\bfseries\color{teal}UCD NETSLAB  /  VALIDATION STUDY\hfill 19 DECEMBER 2026\par}']
def title(s):latex.append(r'\titleline{'+escape(s)+'}')
def heading(s):latex.append(r'\heading{'+escape(s)+'}')
def p(s):latex.append(escape(s)+r'\par')
def page(s):latex.append(r'\newpage');title(s)
def grid(headers,lines):
    latex.append(r'{\small\begin{tabular}{@{}l'+'r'*(len(headers)-1)+r'@{}}\toprule')
    for i,line in enumerate([headers]+lines):
        latex.append(' & '.join(escape(str(x)) for x in line)+chr(92)*2)
        if i==0:latex.append(r'\midrule')
    latex.append(r'\bottomrule\end{tabular}\par}')
def pct(x):return '--' if x is None else f'{x*100:.1f}%'
def ff(x):return '--' if x is None else f'{x:.3f}'
def count(m,k):return f"{m[k]}/{m['n']}"
title('Can paired evidence improve investigation quality?')
p('Ronit Grover  |  Local Qwen3-4B, frozen six-class detector  |  Validation only')
heading('Main result')
w=table[chosen];old=table['old'];rf=table['rf']
p(f"{names[chosen]} ranked first among the two candidates under the stated selection rule. It returned {w['correct']} correct decisions in 20 investigations. The same rows yielded {rf['correct']} correct detector predictions and {old['correct']} correct Phase B decisions. The candidates were selected on this validation set. Generalization remains untested.")
grid(['Method','Overall','Random','Difficult','Macro F1','Benign FP'],[[names[k],count(table[k],'correct'),count(summary['random'][k],'correct'),count(summary['challenge'][k],'correct'),ff(table[k]['macro_f1']),f"{table[k]['fp']}/{table[k]['benign']}"] for k in seq])
heading('Why the previous agent failed')
p('Phase A copied a feature and sign correctly in all 12 Qwen3-4B probes, yet a response described 189 source bytes as high against a benign median of 1,108. Another attributed a benign explanation to brute force. The later typed replay passed only four contracts. Of 12 attempts, six copied an observation incorrectly and seven failed decision consistency. These failures can overlap.')
p('In the historical Phase B validation runs, both failed DoS investigations requested DDoS with DoS attributions five times each. Their final four prompts and schemas were identical. The independent ID fields also allowed unrelated observation and attribution pairs on five accepted reports. Compact mode stripped the reference values from the reasoning context.')
p('The two previous detector errors differed. A DDoS example scored zero for that family and failed the runner-up restriction. On a brute-force example the benign lead was only 0.015, yet the agent requested only benign evidence. One connection could not resolve login repetition or source distribution. These observations motivate paired hypotheses but do not isolate intrinsic model capability.')
heading('Study design')
p('Seed 619032. Exclude 24 previously used validation IDs, draw 14 rows uniformly without replacement, then draw one remaining row per true class from its bottom quartile of RF score margins. Shuffle and hide the label, scores and stratum from the agent. All three agents recompute the detector. The held-out test partition was not evaluated. Unique validation IDs do not establish independence across sessions or host groups.')
p('Overall accuracy counts abstentions and incomplete runs as misses. Macro F1 averages over supported true classes. The random subset estimates ordinary performance imprecisely. The combined cohort deliberately includes six difficult examples. With 20 cases a single change shifts accuracy by five percentage points. No statistical superiority or 90% population guarantee follows.')
heading('What changed on the same rows')
p('The bound agent classified 20/20 cases, compared with 19/20 for Phase B and 18/20 for contrast. It was faster than Phase B on all 20 paired runs. Median latency dropped from 30.68 to 7.59 seconds and total input tokens fell by 71.3%. The Python process used more memory. These measurements include no direct energy data.')
p('The only benign case had 289 source bytes, below the benign median of 1,108. Those bytes raised the RF DDoS score by 0.107. A positive contribution does not imply high traffic volume. Retrieving benign guidance did not reverse the false alarm. The two DDoS misses ranked that family below the leading pair. Neither expanded its search to DDoS.')
page('Decision quality and evidence integrity')
heading('All 20 validation cases')
grid(['Method','Accepted','Correct / accepted','Abstain','Failed','Overrides + / -'],[[names[k],count(m,'accepted'),f"{m['correct']}/{m['accepted']}",m['abstain'],m['failed'],f"{m['overrides_correct']} / {m['overrides_wrong']}"] for k in seq[1:] for m in [table[k]]])
p('Accepted includes explicit insufficient-evidence decisions. Coverage counts only classified flows. A correct override fixes an RF error. An incorrect override selects the wrong alternate family. The offline files also distinguish previously correct RF decisions lost to failed investigations.')
heading('F1 by traffic family')
grid(['Family','Support']+[names[k] for k in seq],[[c,rf['per_class'][c]['support']]+[ff(table[k]['per_class'][c]['f1']) for k in seq] for c in data['order'][:6]])
p('The attached metrics include precision, recall, support and confusion matrices. False positives count attack decisions on benign records. Undecided records are tracked separately and contribute false negatives for their actual class.')
heading('Evidence audit')
grid(['Method','All tools','Calls OK','Resolved','SHAP target','Aligned','Field errors'],[[names[k],count(m,'tools_complete'),f"{m['tools_ok']}/{m['tools_attempted']}",f"{m['resolved']}/{m['refs']}",f"{m['targets']}/{m['pairs']}",f"{m['aligned']}/{m['pairs']}",f"{m['bad']}/{m['checks']}"] for k in seq[1:] for m in [table[k]]])
p('Resolved means that the ID and value match a successful execution record. Aligned counts identical observation and attribution feature names. The new renderer includes several features for each hypothesis, so its link count is higher. The old agent cites one pair per assessment. See the data for a one-primary-link-per-case comparison.')
p('Field errors check selected traffic values, detector outputs, attribution values and targets, and passage titles, text and URLs against the originating data. The new format also checks linked data and class baselines. This is a structured factual audit, with different denominators across formats. It cannot establish correctness of a security inference or the absence of unsupported prose.')
heading('How the alternatives work')
p('Both use the same frozen forest and grouped TreeSHAP. Qwen selects tool order in pairs, chooses comparison scope, may request another retrieval, and selects a provisional family or abstains. An override also requires an explicit observed field with a positive contribution greater for the challenger and a contextual verification call. This is a heuristic. SHAP and RF scores are dependent.')
p('Contrast additionally shows the three largest signed feature differences and asks the same Qwen model to reconsider when the top-two score gap is at most 0.25 or the draft differs from the RF. The verification pass is correlated with the draft. It supplies no independent evidence.')
page('Resource measurements and limitations')
heading('Investigation boundary')
grid(['Method','Median s','Mean s','Input','Output','LLM calls','Tool s','RSS MiB'],[[names[k],f"{m['median_s']:.2f}",f"{m['mean_s']:.2f}",m['input_tokens'],m['output_tokens'],m['llm_calls'],f"{m['tool_time_s']:.2f}",f"{m['peak_harness_mib']:.1f}"] for k in seq[1:] for m in [table[k]]])
p('Token counts, tool time and LLM calls are batch totals. Case latency includes tool computation, retrieval and model requests. It excludes setup, report compilation and the separate offline scorer. RSS is the highest sampled Python process value during cases. Model allocations use shared memory and cannot be added to process RSS to infer an independent hardware peak.')
grid(['Method','Tools init s','Warm-up s','Startup RSS MiB','Min available MiB'],[[names[k],f"{s['tools_init_s']:.2f}",f"{s['model_warmup_s']:.2f}",f"{s['peak_harness_rss_mib']:.1f}",f"{table[k]['available_min_mib']:.1f}"] for k in seq[1:] for s in [read(f'runs/{k}/startup.json')]])
p('Apple M2 MacBook Air, 8 GB unified memory. Ollama serves the existing Qwen3-4B-Instruct-2507 Q4_K_M locally with 4,096 context, temperature zero and seed 73. Phase B ran first after cold loading. Both candidates reused the resident model and initialized their own Python tools. Single sequential batches reduce competing memory use. Prefix reuse, thermal variation and run order can affect latency. No direct energy or isolated runner peak measurements were available.')
heading('Model selection and next gate')
p('The stated ranking uses overall accuracy, then six-class macro F1, acceptance, structural evidence quality and median latency. The two new approaches share the evidence binder and differ in both contrast information and verification. Their comparison cannot separate those two changes. The prior 94.64% RF number comes from a different, previously inspected test set.')
for line in (R/'offline/review.txt').read_text().splitlines():
    if line.strip():p(line)
heading('Reproducibility')
p('See README.md, freeze.sha256, offline/metrics.json, the development audit and the per-run trace files. The demo and controlled failure are separate from the 20 scored rows. This document is a validation checkpoint. The next held-out evaluation requires approval.')
latex.append(r'\end{document}')
path=R/'NetsLab_Validation_Comparison.tex';path.write_text('\n'.join(latex));compile_pdf(path)
