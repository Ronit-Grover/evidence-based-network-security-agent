"""Evaluator-only. Lock fresh cohort and schedule before batch."""
from pathlib import Path
import json,hashlib,re
import numpy as np,pandas as pd
P=Path('efficiency_corrective');R=Path('part1_final/release')
old=json.loads(Path('final_eval/offline/selection.json').read_text())
ex=set(old['excluded_case_ids'])
ex.update(pd.read_csv('final_eval/blind.csv').case_id)
y=pd.read_csv(R/'evaluator_only/test_predictions.csv').set_index('case_id')
x=pd.read_csv(R/'agent_inputs/test_flows.csv').set_index('case_id')
# Exclude exact raw vectors in former final 60, using pandas row hashes on same-column dataset.
prior=pd.read_csv('final_eval/blind.csv').set_index('case_id')
prhash=set(pd.util.hash_pandas_object(prior.astype(x.dtypes.to_dict()),index=False))
hashes=pd.util.hash_pandas_object(x,index=False)
ex.update(hashes[hashes.isin(prhash)].index)
y=y[~y.index.isin(ex)].copy()
scores=np.sort(y.filter(like='score_').values,axis=1);y['margin']=scores[:,-1]-scores[:,-2]
rng=np.random.default_rng(2026121903);rng2=np.random.default_rng(2026121904)
ids=[];strata={};first={};seenhash=set()
for c,g in y.groupby('label',sort=True):
    draws=[]
    for j in range(4):
        h=g[~g.index.isin(draws)]
        h=h[~hashes.loc[h.index].isin(seenhash)]
        if j==3:h=h[h.margin<=h.margin.quantile(.25)]
        i=rng.choice(h.index);draws.append(i);seenhash.add(hashes[i]);strata[i]='balanced' if j<3 else 'challenge_low_margin'
    order=['compact','compact','full','full'];rng2.shuffle(order)
    first.update(zip(draws,order));ids.extend(draws)
rng2.shuffle(ids)
assert len(ids)==len(set(ids))==len(seenhash)==24 and not set(ids)&ex
x.loc[ids].reset_index().to_csv(P/'blind.csv',index=False,mode='x')
key=y.loc[ids].drop(columns='prior_case_id').reset_index();key['stratum']=key.case_id.map(strata)
key.to_csv(P/'offline/key.csv',index=False,mode='x')
(P/'schedule.json').write_text(json.dumps([dict(index=n,case_id=i,first=first[i]) for n,i in enumerate(ids,1)],indent=2))
(P/'offline/selection.json').write_text(json.dumps(dict(seed=2026121903,order_seed=2026121904,eligible=len(y),excluded_ids_count=len(ex),duplicates_excluded_against_prior_60=True,blind_sha256=hashlib.sha256((P/'blind.csv').read_bytes()).hexdigest(),schedule_sha256=hashlib.sha256((P/'schedule.json').read_bytes()).hexdigest()),indent=2))
print('Locked 24 distinct blinded rows; 4 per class; 12 each execution order.')
