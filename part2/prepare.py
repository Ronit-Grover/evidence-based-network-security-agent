"""Select validation cases only; evaluator and blind files remain separate."""
from pathlib import Path
import json,hashlib,csv
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'part2/results'; A=ROOT/'part1_final/release/agent_inputs'; E=ROOT/'part1_final/release/evaluator_only'
def main():
    old=json.loads((ROOT/'phase_a/results/validation_probe_evaluator_only.json').read_text()); exclude={r['case_id'] for r in old}
    y=pd.read_csv(E/'validation_predictions.csv'); y=y[~y.case_id.isin(exclude)].copy()
    cols=[c for c in y if c.startswith('score_')]
    scores=np.sort(y[cols].to_numpy(),axis=1); y['margin']=scores[:,-1]-scores[:,-2]
    rng=np.random.default_rng(19373); rows=[]
    for label,g in y.groupby('label',sort=True):
        r=g.loc[rng.choice(g.index)]; rows.append(dict(case_id=r.case_id,label=label,prediction=r.prediction,selection='seeded_random',margin=r.margin))
        h=g[(g.case_id!=r.case_id)&(g.margin<=g.margin.quantile(.25))]
        r=h.loc[rng.choice(h.index)]; rows.append(dict(case_id=r.case_id,label=label,prediction=r.prediction,selection='bottom_margin_quartile',margin=r.margin))
    rng.shuffle(rows); ids=[r['case_id'] for r in rows]; assert len(set(ids))==12 and not set(ids)&exclude
    x=pd.read_csv(A/'validation_flows.csv'); x=x.set_index('case_id').loc[ids].reset_index()
    contract=json.loads((A/'detector_contract.json').read_text()); assert list(x)==contract['required_columns']
    x.to_csv(OUT/'fresh_validation_blind.csv',index=False,mode='x')
    with (OUT/'fresh_validation_evaluator_only.json').open('x') as f: json.dump(rows,f,indent=2)
    hist=pd.read_csv(ROOT/'artifacts/paired_evaluation/ollama/baseline/case_results.csv')
    table=[]
    for label,g in hist.groupby('true_label'):
        table.append({'label':label,'n':len(g),'rf_correct':int((g.detector_class==g.true_label).sum()),'agent_correct':int((g.agent_class==g.true_label).sum())})
    (OUT/'historical_sampling_audit.json').write_text(json.dumps({'source':'src/select_cases.py and fixed historical case_results.csv','class_counts':table,'rf_correct':sum(r['rf_correct'] for r in table),'agent_correct':sum(r['agent_correct'] for r in table),'interpretation':'Two correct and two errors selected per class using labels and detector output. 50% RF is constructed; not representative of the held-out population. Historical set not reused for new testing.'},indent=2))
    print('Fresh blind selection:',len(ids),'Historical counts:',table)
if __name__=='__main__':main()
