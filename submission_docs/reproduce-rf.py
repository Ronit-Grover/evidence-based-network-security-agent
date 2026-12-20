"""Future assessor-only reconstruction of the recorded RF methodology.
This helper does NOT acquire, replace or recreate the byte-identical operational
model. It imports the original frozen preparation/fit components. No training
was executed while preparing this helper; use only in a disposable output path.
Run from the reviewed implementation repository root.
"""
import argparse, hashlib, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
import numpy as np
import pandas as pd
from src.detector import CLASSES, FEATURES, LABEL, frame_groups, make_pipeline, sha256
from scripts.optimize_rf import partition, measure
from part1_final.verify_release import make_benign_reference
from sklearn.metrics import confusion_matrix

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    assert not args.out.exists(), "Choose a new output directory; do not overwrite"
    v=json.loads(Path("part1_final/release/evidence/verification.json").read_text())
    expected=v["partition"]
    assert sha256(args.csv)==expected["sha256"], "Wrong dataset bytes"
    d=pd.read_csv(args.csv,low_memory=False)
    assert len(d)==1723817 and set(d[LABEL])==set(CLASSES)
    sig=pd.util.hash_pandas_object(d[FEATURES],index=False)
    nu=d.groupby(sig)[LABEL].nunique()
    valid=~sig.isin(nu[nu>1].index)
    keep=valid & ~sig.duplicated()
    audit=dict(sha256=expected["sha256"],conflicting_signatures=int((nu>1).sum()),excluded_conflict_rows=int((~valid).sum()),duplicate_rows=int((valid & ~keep).sum()),retained=int(keep.sum()))
    d=d.loc[keep].reset_index(drop=True)
    groups=frame_groups(d)
    parts=partition(d)
    ids=[set(d.uid.iloc[i]) for i in parts]
    for j,i in enumerate(parts):
        assert not any(ids[j]&s for s in ids[:j])
        audit[("train","validation","test")[j]]=dict(rows=len(i),groups=int(groups.iloc[i].nunique()),index_sha256=hashlib.sha256(i.astype("<i8").tobytes()).hexdigest())
    assert audit==expected, "Partition differs"
    t=d.iloc[parts[0]]
    benign=make_benign_reference(t[t[LABEL]=="benign"][FEATURES])
    assert benign==json.loads(Path("part1_final/release/agent_inputs/benign_reference.json").read_text())
    x=pd.concat([g.sample(n=min(len(g),75000),random_state=73) for _,g in t.groupby(LABEL)])
    counts=x[LABEL].value_counts()
    assert counts.to_dict()==v["sample_counts"]
    assert hashlib.sha256(x.index.to_numpy(dtype="<i8").tobytes()).hexdigest()==v["sample_order_sha256"]
    weights={c:float(np.sqrt(len(x)/(len(CLASSES)*counts[c]))) for c in CLASSES}
    model=make_pipeline().set_params(model__max_depth=30,model__min_samples_leaf=2,model__max_features=0.5,model__class_weight=weights)
    assert model.named_steps["model"].get_params()==v["estimator_parameters"]
    start=time.perf_counter()
    model.fit(x[FEATURES],x[LABEL])
    elapsed=time.perf_counter()-start
    results={}
    args.out.mkdir(parents=True,exist_ok=False)
    for name,i in zip(("validation","test"),parts[1:]):
        result,pred,scores=measure(model,d.iloc[i],v["approved_reference"])
        # Offline assessor-only predictions; runtime input must be a separate blind CSV.
        tab=pd.DataFrame({"partition_row":np.arange(len(i)),"label":d[LABEL].iloc[i].to_numpy(),"prediction":pred})
        for j,c in enumerate(CLASSES):tab["score_"+c]=scores[:,j]
        tab.to_csv(args.out/(name+"_EVALUATOR_ONLY.csv"),index=False)
        saved=v["results"][name]
        result["matches_reported_confusion"]=result["confusion_matrix"]==saved["confusion_matrix"]
        result["matches_reported_metrics"]=all(abs(result[k]-saved[k])<1e-12 for k in ("accuracy","macro_f1","macro_precision","macro_recall","benign_false_positive_rate"))
        results[name]=result
    summary=dict(partition=audit,sample_counts=counts.to_dict(),fit_s=elapsed,results=results,note="Methodology reconstruction only; no exact frozen joblib exported. Test partition previously exposed.")
    (args.out/"methodology_reproduction.json").write_text(json.dumps(summary,indent=2))
    print(json.dumps({k:{m:r[m] for m in ("accuracy","macro_f1","matches_reported_confusion","matches_reported_metrics")} for k,r in results.items()},indent=2))
    if not all(r["matches_reported_confusion"] and r["matches_reported_metrics"] for r in results.values()):
        raise SystemExit("Recorded metrics did not reproduce; inspect environment and outputs. Do not replace frozen artifact.")
if __name__=="__main__": main()
