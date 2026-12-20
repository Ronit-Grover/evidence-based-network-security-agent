"""Extract audit packets; semantic judgements must be based on source text and evidence, not an LLM judge."""
from pathlib import Path
import json,csv
P=Path('final_eval');m=json.loads((P/'offline/metrics.json').read_text())
for mode in ['compact','full']:
    records=[]
    for i in m['audit'][mode]:
        r=m['rows'][mode][i-1]
        path=P/'runs'/mode/f'case-{i:03d}'
        a=json.loads((path/'assessment.json').read_text())
        trace=[json.loads(l) for l in (path/'trace.jsonl').read_text().splitlines()]
        inspect=next((x for x in trace if x['kind']=='tool' and x['tool']=='inspect' and x['status']=='ok'),None)
        observed={v['feature']:v['value'] for v in inspect['records'].values()} if inspect else {}
        base={'index':i,'case_id':r['case_id'],'stratum':r['stratum'],'truth':r['truth'],'RF':r['rf'],'decision':r['prediction'],'confidence_margin':r['margin'],'status':r['status'],'actual_observations':observed,'limitations':a.get('limitation'),'alternative':a.get('alternative'),'incident_certainty':a.get('incident_certainty'),'recommendation':a.get('recommendation'),'uncertainty_flags':a.get('uncertainty_flags'),'cards':[]}
        for c in a['cards']:
            source=a['evidence'][c['knowledge_id']]
            base['cards'].append({'family':c['target'],'score':c['score'],'base':c['base'],'links':c['links'],'source':{k:source[k] for k in ['passage_id','title','url','text']}})
        records.append(base)
    with (P/'offline'/f'audit_{mode}.json').open('x') as f:json.dump(records,f,indent=2)
    with (P/'offline'/f'audit_{mode}.txt').open('x') as f:
        for x in records:
            f.write(f"\n#{x['index']:02d} {x['stratum']} truth={x['truth']} RF={x['RF']} decision={x['decision']} margin={x['confidence_margin']}\n")
            f.write('Observations: '+str(x['actual_observations'])+'\n')
            for c in x['cards']:
                f.write(f"  {c['family']} score={c['score']:.4f}: "+'; '.join(f"{l['feature']}={l['observed']} ({l['comparison']}; {l['delta']:+.5f})" for l in c['links'])+' | '+c['source']['passage_id']+' '+c['source']['text']+'\n')
            for k in ['limitations','alternative','incident_certainty','recommendation','uncertainty_flags']:f.write(f"{k}: {x[k]}\n")
