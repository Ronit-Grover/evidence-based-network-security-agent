"""Scorer. No network/API. Requires complete paired batch before opening key."""
import json,csv,statistics as st,math
from pathlib import Path
from collections import Counter
from round_c.score import readcase,group,CLASSES,ratio
P=Path('final_eval');R=P/'runs'
def read(p):return json.loads(p.read_text())
def quant(xs,p):
    xs=sorted(xs)
    if not xs:return None
    x=(len(xs)-1)*p;i=int(x);return xs[i]+(xs[min(i+1,len(xs)-1)]-xs[i])*(x-i)
def main():
    assert read(R/'complete.json')['investigations']==120
    assert all(len(list((R/m).glob('case-*/assessment.json')))==60 for m in ['compact','full'])
    raw=list(csv.DictReader((P/'blind.csv').open()));key=list(csv.DictReader((P/'offline/key.csv').open()))
    schedule=read(P/'schedule.json')
    assert len(raw)==len(key)==60
    rows={'rf':[dict(mode='rf',case_id=t['case_id'],truth=t['label'],prediction=t['prediction'],correct=t['label']==t['prediction'],stratum=t['stratum']) for t in key]}
    for mode in ['compact','full']:
        rows[mode]=[]
        for i,(t,r) in enumerate(zip(key,raw),1):
            path=R/mode/f'case-{i:03d}'
            row=readcase(path,t,r,'bound')
            row.update(mode=mode,index=i,first=schedule[i-1]['first'])
            e=[json.loads(l) for l in (path/'trace.jsonl').read_text().splitlines()]
            m=read(path/'metrics.json');a=read(path/'assessment.json')
            llms=[x for x in e if x['kind']=='llm'];rr=[x for x in e if x['kind']=='representation']
            row.update(wall_s=m['wall_s'],llm_time_s=sum(x['latency_s'] for x in llms),max_prompt_tokens=max((x.get('result',{}).get('prompt_eval_count',0) for x in llms),default=0),llm_eval_tokens=sum(x.get('result',{}).get('eval_count',0) for x in llms),shap_residual=row['residual'],max_swap_mib=m['max_swap_used_mib'],max_prompt_bytes=max((x['prompt_bytes'] for x in rr),default=max((len(x['prompt'].encode()) for x in llms),default=0)),status=a['status'],flags=a.get('uncertainty_flags',[]),margin=a['detector']['margin'] if a.get('detector') else None,execution_limitation=a['limitation'] if a['status']!='accepted' else None)
            # Evidence references must resolve to actual call records and numerical assertions match locked source rows.
            row['validation_valid']=a['validation']['valid']
            row['full_prompt_logged']=mode=='compact' or len(rr)==len(llms)
            if mode=='full':assert row['full_prompt_logged']
            rows[mode].append(row)
    strata=['all','random','balanced','challenge','challenge_error','challenge_low_margin']
    def subset(arr,s):return [x for x in arr if s=='all' or x['stratum']==s or (s=='challenge' and x['stratum'].startswith('challenge_'))]
    summary={s:{k:group(subset(v,s)) for k,v in rows.items()} for s in strata}
    for s,b in summary.items():
        for m in ['compact','full']:
            x=subset(rows[m],s);z=b[m]
            z['tool_time_median_s']=st.median(v['tool_time_s'] for v in x)
            z['llm_time_median_s']=st.median(v['llm_time_s'] for v in x)
            z['wall_iqr_s']=[quant([v['wall_s'] for v in x],i) for i in [.25,.75]]
            z['wall_p95_s']=quant([v['wall_s'] for v in x],.95)
            z['max_context_tokens']=max(v['max_prompt_tokens'] for v in x)
            z['max_prompt_bytes']=max(v['max_prompt_bytes'] for v in x)
            z['max_swap_mib']=max((v['max_swap_mib'] for v in x if v['max_swap_mib'] is not None),default=None)
            z['complete_structural']=sum(v['validation_valid'] for v in x)
    compact,full=rows['compact'],rows['full']
    comparisons={'compact_correct_full_wrong':sum(c['correct'] and not f['correct'] for c,f in zip(compact,full)),'full_correct_compact_wrong':sum(f['correct'] and not c['correct'] for c,f in zip(compact,full)), 'same_decision':sum(c['prediction']==f['prediction'] for c,f in zip(compact,full)), 'median_paired_delta_full_minus_compact_s':st.median(f['wall_s']-c['wall_s'] for c,f in zip(compact,full)), 'paired_faster_compact':sum(c['wall_s']<f['wall_s'] for c,f in zip(compact,full))}
    for order in ['compact','full']:
        rel=[(c,f) for c,f in zip(compact,full) if c['first']==order]
        comparisons[order+'_first']={'count':len(rel),'compact_median_s':st.median(c['wall_s'] for c,f in rel),'full_median_s':st.median(f['wall_s'] for c,f in rel),'median_paired_delta_s':st.median(f['wall_s']-c['wall_s'] for c,f in rel)}
    # Prespecified audit subset: first two balanced per class in randomized schedule,
    # first three random and first three challenged, plus errors/nondecisions/overrides.
    fixed=[]
    for cls in CLASSES:fixed += [v['index'] for v in compact if v['stratum']=='balanced' and v['truth']==cls][:2]
    fixed += [v['index'] for v in compact if v['stratum']=='random'][:3]
    fixed += [v['index'] for v in compact if v['stratum'].startswith('challenge_')][:3]
    audit={'fixed_indices':sorted(set(fixed))}
    for mode in ['compact','full']:
        audit[mode]=sorted(set(fixed+[v['index'] for v in rows[mode] if not v['correct'] or v['overrides_correct'] or v['overrides_wrong'] or v['abstain'] or v['failed']]))
    data=dict(summary=summary,rows=rows,order=CLASSES+['insufficient','incomplete'],comparisons=comparisons,audit=audit)
    with (P/'offline/metrics.json').open('x') as f:json.dump(data,f,indent=2)
    fields=['index','case_id','stratum','truth','rf','prediction','status','correct','accepted','classified','abstain','failed','overrides_correct','overrides_wrong','tools_complete','refs','resolved','pairs','aligned','targets','checks','bad','wall_s','input_tokens','output_tokens','llm_calls','tool_time_s','peak_harness_rss_mib','min_available_mib','first']
    for m in ['compact','full']:
        with (P/'offline'/f'{m}_cases.csv').open('x') as f:
            w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows[m])
    for s,b in summary.items():
        for k,x in b.items():print(s,k,x['correct'],x['n'],round(x['macro_f1'],3),x.get('accepted'),x.get('aligned'),x.get('pairs'),x.get('bad'),x.get('median_s'))
    print(comparisons)
if __name__=='__main__':main()
