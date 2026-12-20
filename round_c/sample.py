"""Offline only. Preserve the existing split. Never send strata, labels or cached scores to a model."""
from pathlib import Path
import numpy as np,pandas as pd,json,hashlib
r=Path('round_c'); release=Path('part1_final/release')
old=pd.concat([pd.read_csv(p) for p in ('phase_a/results/validation_probe_blind.csv','part2/results/fresh_validation_blind.csv')])
x=pd.read_csv(release/'agent_inputs/validation_flows.csv',float_precision='round_trip').set_index('case_id')
y=pd.read_csv(release/'evaluator_only/validation_predictions.csv').set_index('case_id').drop(old.case_id)
rng=np.random.default_rng(619032)
p=np.sort(y.filter(like='score_').values,axis=1)
y['margin']=p[:,-1]-p[:,-2]
random=list(rng.choice(y.index,14,replace=False))
hard=[]
for label,g in y.drop(random).groupby('label',sort=True):
 h=g[g.margin<=g.margin.quantile(.25)]
 hard.append(rng.choice(h.index))
ids=random+hard
rng.shuffle(ids)
assert len(set(ids))==20 and set(ids).isdisjoint(old.case_id)
x.loc[ids].reset_index().to_csv(r/'blind.csv',mode='x',index=False)
y['stratum']=np.where(y.index.isin(random),'random','challenge')
y.loc[ids].drop(columns='prior_case_id').reset_index().to_csv(r/'offline/key.csv',mode='x',index=False)
print('20 fresh blind rows, seed 619032',hashlib.sha256((r/'blind.csv').read_bytes()).hexdigest())
