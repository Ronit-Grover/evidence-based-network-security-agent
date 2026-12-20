"""Extra paired diagnostics. Run only after scoring."""
from pathlib import Path
import json,statistics,collections
R=Path('round_c')
read=lambda f:json.loads(f.read_text())
d=read(R/'offline/metrics.json')
audit={}
for name in ['old','bound','contrast']:
    lines=[];orders=collections.Counter()
    for i,r in enumerate(d['rows'][name],1):
        path=R/'runs'/name/f'case-{i:03}'
        a=read(path/'assessment.json');events=list(map(json.loads,(path/'trace.jsonl').read_text().splitlines()))
        actions=[];extra=[];res=[]
        for ev in events:
            if ev['kind']=='llm':
                try:
                    action=json.loads(ev['response'] if name=='old' else ev['result']['response'])['action']
                    actions.append(action)
                except Exception:actions.append('invalid')
            if ev['kind']=='tool' and ev.get('tool')=='retrieve':extra.append(ev['arguments']['topics'])
        orders[','.join(r['tool_order'])]+=1
        lines.append(dict(index=i,truth=r['truth'],rf=r['rf'],prediction=r['prediction'],stratum=r['stratum'],actions=actions,queries=extra,
           margin=a['detector']['margin'],flags=a.get('uncertainty_flags'),alternative_support=a.get('override_feature'),aligned=r['aligned'],pairs=r['pairs'],primary_feature=a.get('cards',[{'links':[{}]}])[0]['links'][0].get('feature') if a.get('cards') else None))
    audit[name]=dict(tool_orders=orders,decisions=lines)
    print(name,orders)
    for row in lines:
        if row['rf']!=row['truth'] or row['prediction']!=row['rf'] or len(row['queries'])>1:print(row['index'],row['truth'],row['rf'],row['prediction'],row['actions'])
for mode in ['bound','contrast']:
    a=d['rows'][mode];b=d['rows']['old']
    audit[mode]['comparison']=dict(faster_count=sum(x['wall_s']<y['wall_s'] for x,y in zip(a,b)),corrected=sum(x['correct'] and not y['correct'] for x,y in zip(a,b)),regressed=sum(y['correct'] and not x['correct'] for x,y in zip(a,b)),median_paired_delta_s=statistics.median(x['wall_s']-y['wall_s'] for x,y in zip(a,b)))
(R/'offline/trace_audit.json').write_text(json.dumps(audit,indent=2))
