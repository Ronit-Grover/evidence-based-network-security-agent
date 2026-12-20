"""Evaluator-only seeded sample; no calls to an agent or model."""
from pathlib import Path
import re,json,hashlib
import numpy as np,pandas as pd
P=Path('final_eval'); R=Path('part1_final/release')
seen=set(); files=[]
roots=[*Path('artifacts').glob('local*'),*Path('artifacts').glob('glm*'),Path('artifacts/fixed_cases'),Path('artifacts/paired_evaluation'),Path('artifacts/pilot_ollama_4096'),Path('part2/results'),Path('phase_a/results'),Path('round_c/runs'),Path('outputs')]
pattern=re.compile(r'\b(?:flow-[0-9a-f]{24}|test-\d{7}|val(?:idation)?-\d{7})\b')
for root in roots:
    if not root.exists():continue
    for f in root.rglob('*'):
        if f.is_file() and f.suffix in {'.json','.jsonl','.csv','.md','.txt','.log'} and f.stat().st_size<20_000_000:
            hits=set(pattern.findall(f.read_text(errors='replace')))
            if hits:seen.update(hits);files.append(str(f))
for f in [Path('round_c/blind.csv'),Path('round_c/demo.csv'),Path('round_c/development.csv')]:
    seen.update(pattern.findall(f.read_text()));files.append(str(f))
y=pd.read_csv(R/'evaluator_only/test_predictions.csv',float_precision='round_trip').set_index('case_id')
old=y.index.isin(seen)|y.prior_case_id.isin(seen)
excluded=y[old]; y=y[~old].copy()
rng=np.random.default_rng(2026121901)
s=np.sort(y.filter(like='score_').values,axis=1)
y['margin']=s[:,-1]-s[:,-2]
ids=list(rng.choice(y.index,18,replace=False)); strata={i:'random' for i in ids}
for c,g in y.drop(ids).groupby('label',sort=True):
    for i in rng.choice(g.index,5,replace=False):ids.append(i);strata[i]='balanced'
for c,g in y.drop(ids).groupby('label',sort=True):
    wrong=g[g.label!=g.prediction]
    i=rng.choice(wrong.index);ids.append(i);strata[i]='challenge_error'
    g=g.drop(i);h=g[g.margin<=g.margin.quantile(.25)]
    i=rng.choice(h.index);ids.append(i);strata[i]='challenge_low_margin'
rng.shuffle(ids)
assert len(ids)==len(set(ids))==60 and not set(ids)&set(excluded.index)
x=pd.read_csv(R/'agent_inputs/test_flows.csv',float_precision='round_trip').set_index('case_id')
x.loc[ids].reset_index().to_csv(P/'blind.csv',index=False,mode='x')
key=y.loc[ids].drop(columns='prior_case_id').reset_index();key['stratum']=key.case_id.map(strata)
key.to_csv(P/'offline/key.csv',index=False,mode='x')
r2=np.random.default_rng(2026121902); order=['compact']*30+['full']*30;r2.shuffle(order)
(P/'schedule.json').write_text(json.dumps([{'index':n,'case_id':i,'first':o} for n,(i,o) in enumerate(zip(ids,order),1)],indent=2))
# Additional previously unused validation row for warmup, demonstration and omission.
with (R/'agent_inputs/validation_flows.csv').open() as f:
    import csv
    z=csv.reader(f);header=next(z);row=next(r for r in z if r[0] not in seen)
with (P/'demo.csv').open('x') as f:csv.writer(f).writerows([header,row])
(P/'offline/selection.json').write_text(json.dumps({'seed':2026121901,'order_seed':2026121902,'eligible':len(y),'excluded_test_count':len(excluded),'excluded_legacy_ids':list(excluded.prior_case_id),'excluded_case_ids':list(excluded.index),'prior_files_examined_with_ids':files,'blind_sha256':hashlib.sha256((P/'blind.csv').read_bytes()).hexdigest(),'demo_id':row[0]},indent=2))
print('60 blind test flows, excluded',len(excluded),'prior test agent cases; demo',row[0])
