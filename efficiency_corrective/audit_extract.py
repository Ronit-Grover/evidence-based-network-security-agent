"""Extract source-backed audit packets; no LLM judge."""
from pathlib import Path
import json
P=Path('efficiency_corrective');m=json.loads((P/'offline/metrics.json').read_text())
for mode in ['compact','full']:
    results=[]
    for i in m['audit_indices'][mode]:
        r=m['rows'][mode][i-1];path=P/'runs'/mode/f'case-{i:03d}';a=json.loads((path/'assessment.json').read_text())
        trace=[json.loads(l) for l in (path/'trace.jsonl').read_text().splitlines()]
        inspect=next((x for x in trace if x['kind']=='tool' and x['tool']=='inspect' and x['status']=='ok'),None)
        observed={v['feature']:v['value'] for v in inspect['records'].values()} if inspect else {}
        base={k:r[k] for k in ['index','case_id','truth','rf','prediction','status','stratum','margin']}
        base.update(actual_observations=observed,limitation=a.get('limitation'),alternative=a.get('alternative'),incident_certainty=a.get('incident_certainty'),recommendation=a.get('recommendation'),flags=a.get('uncertainty_flags'),override_feature=a.get('override_feature'),cards=[])
        for c in a['cards']:
            source=a['evidence'][c['knowledge_id']]
            base['cards'].append(dict(family=c['target'],score=c['score'],baseline=c['base'],links=c['links'],source={k:source[k] for k in ['passage_id','title','url','text']}))
        results.append(base)
    with (P/'offline'/f'audit_{mode}.json').open('x') as f:json.dump(results,f,indent=2)
    with (P/'offline'/f'audit_{mode}.txt').open('x') as f:
        for x in results:
            f.write(f"#{x['index']:02} {x['stratum']} truth={x['truth']} RF={x['rf']} decision={x['prediction']} margin={x['margin']}\n")
            f.write('Observed: '+str(x['actual_observations'])+'\n')
            for c in x['cards']:f.write(f"{c['family']}: {c['score']:.6f} | "+str([(l['feature'],l['observed'],l['comparison'],l['delta']) for l in c['links']])+' | '+str(c['source'])+'\n')
            for k in ['limitation','alternative','incident_certainty','recommendation','flags','override_feature']:f.write(f'{k}: {x[k]}\n')
            f.write('\n')
