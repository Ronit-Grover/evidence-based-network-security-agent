"""Run only after complete paired batch. Never invokes model."""
import csv,json,statistics as st,math
from pathlib import Path
from round_c.score import readcase,group,CLASSES
P=Path('efficiency_corrective');R=P/'runs'
def read(p):return json.loads(p.read_text())
def quant(xs,p):
    xs=sorted(xs);x=(len(xs)-1)*p;i=int(x);return xs[i]+(xs[min(i+1,len(xs)-1)]-xs[i])*(x-i)
def main():
    assert read(R/'complete.json')['investigations']==48
    raw=list(csv.DictReader((P/'blind.csv').open()));key=list(csv.DictReader((P/'offline/key.csv').open()));sched=read(P/'schedule.json')
    assert len(raw)==len(key)==24
    rows={'rf':[dict(mode='rf',case_id=t['case_id'],truth=t['label'],prediction=t['prediction'],correct=t['label']==t['prediction'],stratum=t['stratum']) for t in key]}
    for mode in ['compact','full']:
        z=[]
        for i,(t,x) in enumerate(zip(key,raw),1):
            path=R/mode/f'case-{i:03d}'
            assert (path/'done.json').exists()
            row=readcase(path,t,x,'bound')
            a=read(path/'assessment.json');m=read(path/'metrics.json');meta=read(path/'evaluation_metadata.json')
            events=list(map(json.loads,(path/'trace.jsonl').read_text().splitlines()));llm=[e for e in events if e['kind']=='llm']
            ctx=list(map(json.loads,(path/'context_calls.jsonl').read_text().splitlines()))
            row.update(mode=mode,index=i,first=sched[i-1]['first'],status=a['status'],llm_time_s=sum(e['latency_s'] for e in llm),api_eval_time_s=sum((e['result'].get('prompt_eval_duration',0)+e['result'].get('eval_duration',0))/1e9 for e in llm),cached_tokens=sum(c['cached_tokens'] or 0 for c in ctx),max_prompt_tokens=max(c['runtime_prompt_tokens'] for c in ctx),min_headroom=min(c['headroom'] for c in ctx),context_calls=len(ctx),context_verified=sum(c['context_ok'] for c in ctx),validation_valid=a['validation']['valid'],max_swap_mib=m['max_swap_used_mib'],pressure_after=m['memory_pressure_after'],residency_bytes=max(q['size'] for q in meta['residency']['models']),application_limit=a.get('limitation') if a['status']!='accepted' else None,margin=a['detector']['margin'] if a.get('detector') else None)
            z.append(row)
        rows[mode]=z
    strata=['all','balanced','challenge_low_margin']
    S={s:{k:group([r for r in v if s=='all' or r['stratum']==s]) for k,v in rows.items()} for s in strata}
    for s,b in S.items():
        for mode in ['compact','full']:
            x=[r for r in rows[mode] if s=='all' or r['stratum']==s];m=b[mode]
            for k in ['llm_time_s','api_eval_time_s','tool_time_s','wall_s','input_tokens','output_tokens']:
                m[k+'_median']=st.median(r[k] for r in x);m[k+'_total']=sum(r[k] for r in x)
            m['latency_iqr']=[quant([r['wall_s'] for r in x],v) for v in [.25,.75]]
            m['p95_latency']=quant([r['wall_s'] for r in x],.95)
            m['context_calls']=sum(r['context_calls'] for r in x);m['context_verified']=sum(r['context_verified'] for r in x)
            m['max_prompt_tokens']=max(r['max_prompt_tokens'] for r in x);m['minimum_output_headroom']=min(r['min_headroom'] for r in x)
            m['cached_tokens']=sum(r['cached_tokens'] for r in x)
            m['residency_bytes']=max(r['residency_bytes'] for r in x)
            m['max_swap_mib']=max((r['max_swap_mib'] for r in x if r['max_swap_mib'] is not None),default=None)
            m['validation_valid']=sum(r['validation_valid'] for r in x)
    c,f=rows['compact'],rows['full'];pairs=list(zip(c,f))
    diff={}
    for k in ['wall_s','input_tokens','output_tokens','llm_time_s','api_eval_time_s','tool_time_s','peak_harness_rss_mib','min_available_mib','llm_calls','tools_attempted']:
        cx=[a[k] for a,b in pairs];fx=[b[k] for a,b in pairs];delta=[b-a for a,b in zip(cx,fx)]
        diff[k]=dict(compact_mean=st.mean(cx),full_mean=st.mean(fx),mean_full_minus_compact=st.mean(delta),median_paired_full_minus_compact=st.median(delta),relative_reduction_pct=100*(sum(fx)-sum(cx))/sum(fx) if sum(fx) else None,compact_lower=sum(a<b for a,b in zip(cx,fx)),delta_iqr=[quant(delta,.25),quant(delta,.75)])
    pairquality=dict(compact_correct_full_wrong=sum(a['correct'] and not b['correct'] for a,b in pairs),full_correct_compact_wrong=sum(b['correct'] and not a['correct'] for a,b in pairs),same_decision=sum(a['prediction']==b['prediction'] for a,b in pairs))
    for mode in ['compact','full']:
        ps=[(a,b) for a,b in pairs if a['first']==mode];pairquality[mode+'_first']={'count':len(ps),'compact_median_s':st.median(a['wall_s'] for a,b in ps),'full_median_s':st.median(b['wall_s'] for a,b in ps),'median_difference_s':st.median(b['wall_s']-a['wall_s'] for a,b in ps)}
    # Audit first two random per class plus all errors/abstention/override cases.
    fixed=[]
    for cls in CLASSES:fixed += [r['index'] for r in c if r['truth']==cls and r['stratum']=='balanced'][:2]
    fixed += [r['index'] for r in c if r['stratum']=='challenge_low_margin']
    audit={mode:sorted(set(fixed+[r['index'] for r in rows[mode] if not r['correct'] or r['overrides_wrong'] or r['overrides_correct']])) for mode in ['compact','full']}
    data=dict(summary=S,rows=rows,paired_resources=diff,paired_quality=pairquality,audit_indices=audit)
    with (P/'offline/metrics.json').open('x') as f:json.dump(data,f,indent=2)
    for mode in ['compact','full']:
        with (P/'offline'/f'{mode}_cases.csv').open('x') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[mode][0]));w.writeheader();w.writerows(rows[mode])
    for mode,m in S['all'].items():print(mode,m['accuracy'],m['macro_f1'],m.get('completion'),m.get('median_s'),m.get('input_tokens'),m.get('bad'),m.get('checks'))
    print('paired',pairquality)
if __name__=='__main__':main()
