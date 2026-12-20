"""Independent offline scorer. Reads labels only after all three batches have ended."""
import argparse,json,csv,math,statistics as st
from pathlib import Path
from collections import Counter
P=Path('round_c')
CLASSES=['benign','bruteforce','ddos','dos','probe','web']
def load(p):return json.loads(p.read_text())
def ratio(x,y):return x/y if y else None
def eq(x,y):
    try:return math.isclose(float(x),float(y),abs_tol=1e-10,rel_tol=1e-10)
    except (ValueError,TypeError):return x==y
def group(rows):
    n=len(rows)
    def total(k):return sum(r[k] for r in rows)
    per={};matrix=[]
    for c in CLASSES:
        support=sum(x['truth']==c for x in rows);pred=sum(x['prediction']==c for x in rows)
        tp=sum(x['truth']==x['prediction']==c for x in rows)
        per[c]=dict(precision=ratio(tp,pred),recall=ratio(tp,support),f1=ratio(2*tp,support+pred) if support else None,support=support)
        matrix.append([sum(r['truth']==c and r['prediction']==q for r in rows) for q in CLASSES+['insufficient','incomplete']])
    m=dict(n=n,correct=total('correct'),accuracy=total('correct')/n,macro_f1=st.mean(v['f1'] for v in per.values() if v['support']),per_class=per,confusion=matrix,
           fp=sum(r['truth']=='benign' and r['prediction'] in CLASSES[1:] for r in rows),benign=per['benign']['support'])
    m['FPR']=ratio(m['fp'],m['benign'])
    if rows[0]['mode']=='rf':return m
    for k in ['accepted','classified','abstain','failed','tools_complete','tools_ok','tools_attempted','refs','resolved','aligned','pairs','targets','checks','bad','overrides_correct','overrides_wrong','lost_correct','missed_correct','rejections','raw_correct','input_tokens','output_tokens','llm_calls','tool_time_s','extra_tool_cases','primary_links','primary_aligned','related','good_reports','review_calls','invalid_llm','shap_ok','forbidden_tools']:
        m[k]=total(k)
    m.update(accepted_accuracy=ratio(m['correct'],m['accepted']),classified_accuracy=ratio(m['correct'],m['classified']),coverage=m['classified']/n,completion=m['accepted']/n,
        wall_s=sum(r['wall_s'] for r in rows),median_s=st.median(r['wall_s'] for r in rows),mean_s=st.mean(r['wall_s'] for r in rows),sample_sd_s=st.stdev(r['wall_s'] for r in rows) if n>1 else None,
        peak_harness_mib=max(r['peak_harness_rss_mib'] for r in rows),available_min_mib=min(r['min_available_mib'] for r in rows),max_score_difference=max(r['score_diff'] for r in rows),max_residual=max(r['residual'] for r in rows))
    return m
def readcase(path,t,raw,mode):
    a=load(path/'assessment.json');m=load(path/'metrics.json');events=[json.loads(x) for x in (path/'trace.jsonl').read_text().splitlines()]
    assert a['case_id']==t['case_id']==raw['case_id']
    old=mode=='old'; label=a['suspected_class'] or 'incomplete'; accepted=a['status']=='accepted';cl=label in CLASSES
    rf=t['prediction'];truth=t['label'];det=a['detector']
    diff=max(abs(det['scores'][c]-float(t['score_'+c])) for c in CLASSES) if det else 1
    tools=[e for e in events if e['kind']=='tool'];ok=[e for e in tools if (e['success'] if old else e['status']=='ok')]
    names=[e['action'].split(':')[0] if old else e['tool'] for e in ok];required={'inspect','detect','retrieve','explain'}
    ids={};sh=None;guesses=[];review=0
    for e in events:
        if e['kind']=='llm':
            try:act=json.loads(e['response'] if old else e['result']['response'])['action']
            except Exception:continue
            if act.startswith('finish:'):guesses.append(act.split(':')[1])
            if act.startswith('select_'):guesses.append(act[7:])
            if act=='insufficient' or act in CLASSES:guesses.append(act)
            if 'Verify the provisional' in e.get('prompt',''):review+=1
    for e in ok:
        if old:
            y=e['output'];name=e['action'].split(':')[0]
            if name=='detect':ids[y['id']]={k:v for k,v in y.items() if k!='id'}
            elif name=='explain':ids.update(y['selected']);sh=y['full_shap']
            else:ids.update(y)
        else:
            ids.update(e['records'])
            if e['tool']=='explain':sh=e['details']
    refs=a['evidence'];resolved=sum(i in ids and ids[i]==v for i,v in refs.items())
    checks=[]
    def check(condition):checks.append(bool(condition))
    links=[];related=False
    if accepted:
        if old:
            pick=a['selected_action'];o=refs[pick['observation']];e=refs[pick['attribution']];k=refs[pick['knowledge']]
            links=[(o,e,label if cl else rf)]
            related=k['passage_id'].startswith(PREFIX[label if cl else rf])
        else:
            for card in a['cards']:
                c=card['target'];source=refs[card['knowledge_id']]
                check(eq(card['score'],det['scores'][c]));check(eq(card['base'],sh['baseline'][c]))
                check(card['passage_id']==source['passage_id'] and source['topic']==c)
                for x in card['links']:
                    o=refs[x['observation_id']];e=refs[x['attribution_id']]
                    check(x['feature']==o['feature']==e['feature']);check(eq(x['delta'],e['delta']));check(eq(o['value'],x['observed']))
                    links.append((o,e,c))
            related=refs[a['cards'][0]['knowledge_id']]['passage_id'].startswith(PREFIX[label if cl else rf])
        for c in CLASSES:check(eq(det['scores'][c],float(t['score_'+c])))
        check(det['prediction']==rf)
        for o,e,target in links:
            check(eq(o['value'],raw[o['feature']]))
            check(eq(e['value'] if old else e['delta'],sh['grouped'][e['feature']][e['target']]))
            check(e['target']==target)
            if not old:check(eq(e['observed'],raw[e['feature']]))
        for rec in refs.values():
            if 'passage_id' in rec:
                original=KB[rec['passage_id']]
                for fld in ['text','title','url']:check(rec[fld]==original[fld])
    aligned=sum(o['feature']==e['feature'] for o,e,c in links)
    targets=sum(e['target']==c for o,e,c in links)
    first=links[0] if links else None
    residual=sh['max_additivity_residual'] if sh else 1.
    r=dict(case_id=t['case_id'],truth=truth,mode=mode,stratum=t['stratum'],rf=rf,prediction=label,correct=label==truth,accepted=accepted,classified=cl,abstain=label=='insufficient',failed=not accepted,
        overrides_correct=cl and label!=rf and label==truth,overrides_wrong=cl and label!=rf and label!=truth,lost_correct=cl and rf==truth and label!=rf,missed_correct=not accepted and rf==truth,
        raw_correct=bool(guesses and guesses[-1]==truth),tools_complete=required<=set(names),tools_ok=len(ok),tools_attempted=len(tools),extra_tool_cases=len(tools)>4,tool_order=names,forbidden_tools=len(set(names)-required),refs=len(refs),resolved=resolved,
        pairs=len(links),targets=targets,aligned=aligned,primary_links=int(bool(first)),primary_aligned=int(bool(first and first[0]['feature']==first[1]['feature'])),related=related,checks=len(checks),bad=checks.count(False),
        good_reports=accepted and aligned==targets==len(links) and bool(links) and related and all(checks) and resolved==len(refs),
        score_diff=diff,residual=residual,shap_ok=residual<=1e-5,review_calls=review,invalid_llm=sum(e['kind']=='llm' and e.get('status')=='invalid' for e in events),
        **{k:m[k] for k in ['wall_s','llm_calls','input_tokens','output_tokens','peak_harness_rss_mib','min_available_mib','tool_time_s']},rejections=sum(e['kind']=='rejection' for e in events))
    return r
PREFIX={'benign':'K-CONN-','bruteforce':'K-BRUTE-','probe':'K-PROBE-','web':'K-WEB-','dos':'K-DOS-','ddos':'K-DOS-'}
KB={k['passage_id']:k for k in load(Path('part2/knowledge/passages.json'))}
def main():
    p=argparse.ArgumentParser();p.add_argument('--runs',type=Path,default=P/'runs');p.add_argument('--out',type=Path,default=P/'offline/metrics.json')
    args=p.parse_args()
    for mode in ['old','bound','contrast']:
        assert (args.runs/mode/'shutdown.json').exists() and len(list((args.runs/mode).glob('case-*/assessment.json')))==20
    key=list(csv.DictReader((P/'offline/key.csv').open()));raw=list(csv.DictReader((P/'blind.csv').open()))
    assert len(key)==len(raw)==20
    rows={'rf':[dict(mode='rf',truth=t['label'],prediction=t['prediction'],correct=t['label']==t['prediction'],stratum=t['stratum']) for t in key]}
    for mode in ['old','bound','contrast']:rows[mode]=[readcase(args.runs/mode/f'case-{i:03}',t,r,mode) for i,(t,r) in enumerate(zip(key,raw),1)]
    summary={s:{k:group([r for r in v if s=='all' or r['stratum']==s]) for k,v in rows.items()} for s in ['all','random','challenge']}
    data=dict(summary=summary,rows=rows,order=CLASSES+['insufficient','incomplete'])
    with args.out.open('x') as f:json.dump(data,f,indent=2)
    for s,b in summary.items():
        for k,x in b.items():print(s,k,x['correct'],x['n'],round(x['macro_f1'],3),x.get('accepted'),x.get('aligned'),x.get('pairs'),x.get('bad'),x.get('median_s'))
if __name__=='__main__':main()
