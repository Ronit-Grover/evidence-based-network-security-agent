"""Use the recorded RF decision rule on blind input rows. No labels required."""
import argparse,joblib
from pathlib import Path
import numpy as np
import pandas as pd
def predict(bundle,rows):
    m=bundle['pipeline']
    s=m.predict_proba(rows[bundle['features']])
    decision=s*np.array([*bundle['decision_scale'],1.,1.,1.,1.])
    result=pd.DataFrame({'prediction':m.classes_[decision.argmax(1)]})
    if 'case_id' in rows:result.insert(0,'case_id',rows.case_id.to_numpy())
    for i,c in enumerate(m.classes_):result['score_'+c]=s[:,i]
    return result
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('csv',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--model',type=Path,default=Path(__file__).with_name('rf_part1.joblib'))
    args=parser.parse_args()
    predict(joblib.load(args.model),pd.read_csv(args.csv,low_memory=False)).to_csv(args.output,index=False,mode='x')
