"""Verify the frozen cohort and cache only development data. Run as a module from the project root."""
import sys, json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from src.detector import FEATURES, LABEL, CLASSES, sha256, frame_groups
from scripts.optimize_rf import partition, verify_cases

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results'
OLD=Path('artifacts/detector')
BEST=Path('artifacts/rf_optimization')
def save(name,o):
    OUT.mkdir(exist_ok=True)
    (OUT/name).write_text(json.dumps(o,indent=2,default=lambda x:x.item()))
def read(name): return json.loads((OUT/name).read_text())
def reconstruct(path):
    meta=json.loads((OLD/'metadata.json').read_text())
    assert sha256(Path(path))==meta['sha256']
    d=pd.read_csv(path,low_memory=False)
    assert len(d)==meta['raw_rows'] and set(d[LABEL])==set(CLASSES)
    sig=pd.util.hash_pandas_object(d[FEATURES],index=False)
    nu=d.groupby(sig)[LABEL].nunique()
    valid=~sig.isin(nu[nu>1].index)
    keep=valid & ~sig.duplicated()
    audit=dict(sha256=meta['sha256'],conflicting_signatures=int((nu>1).sum()),excluded_conflict_rows=int((~valid).sum()),
               duplicate_rows=int((valid & ~keep).sum()),retained=int(keep.sum()))
    d=d.loc[keep].reset_index(drop=True)
    assert len(d)==meta['post_dedup_rows']
    d['group']=frame_groups(d)
    split=partition(d)
    ids=[set(d.uid.iloc[i]) for i in split]
    for j,i in enumerate(split):
        assert not any(ids[j]&s for s in ids[:j])
        k=['train','validation','test'][j]
        assert d[LABEL].iloc[i].value_counts().to_dict()==meta['split_counts'][k]
        audit[k]=dict(rows=len(i),groups=d.group.iloc[i].nunique(),index_sha256=hashlib.sha256(i.astype('<i8').tobytes()).hexdigest())
    return d,split,audit
if __name__=='__main__':
    d,(t,v,_),audit=reconstruct(sys.argv[1])
    print(audit,flush=True)
    verify_cases(d.iloc[v],'validation',OLD)
    save('partition.json',audit)
    cache=Path(sys.argv[2])
    cache.mkdir(exist_ok=True)
    for key,idx in [('train',t),('validation',v)]:
        x=d.iloc[idx].drop(columns=['src_ip','dst_ip','traffic_type','uid']).copy()
        x.to_pickle(cache/(key+'.pkl'))
        for c in ['bruteforce','benign','probe']:
            a=x[x[LABEL]==c]
            print(key,c,len(a),'groups',a.group.nunique(),'top groups',a.group.value_counts().head(5).tolist())
            print(a.groupby(['attack_type','proto','service','conn_state','dst_port']).size().nlargest(8).to_string())
            print(a.groupby(['proto','conn_state','src_pkts','dst_pkts','src_bytes','dst_bytes']).size().nlargest(6).to_string())
