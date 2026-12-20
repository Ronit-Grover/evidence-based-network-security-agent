"""Only after selection. Verify the lock and compare predictions on the old test. No fitting."""
from .models import *
from .prepare import reconstruct
def paired(d,old,new):
    y=codes(d)
    g=d.group.factorize()[0]
    n=g.max()+1
    def flatten(pred):return np.bincount(g*36+y*6+pred,minlength=n*36).reshape(n,36)
    def values(cm):
        a=cm.reshape(6,6);tp=np.diag(a); f=2*tp/(a.sum(0)+a.sum(1)).clip(min=1)
        return np.array([tp.sum()/a.sum(),f.mean(),f[0],f[1],1-tp[0]/a[0].sum()])
    a,b=flatten(old),flatten(new)
    rng=np.random.default_rng(304)
    z=[]
    for _ in range(500):
        w=np.bincount(rng.integers(n,size=n),minlength=n)
        z.append(values(w@b)-values(w@a))
    return dict(groups=int(n),reps=500,seed=304,delta='selected minus current, paired resampling of whole groups; descriptive only',
        intervals={k:np.quantile(np.array(z)[:,i],[.025,.975]).tolist() for i,k in enumerate(['accuracy','macro_f1','benign_f1','bf_f1','benign_fpr'])})
def profile(x):
    return dict(rows=len(x),groups=x.group.nunique(),group_sizes=x.group.value_counts().head(10).tolist(),
        subtypes=x.attack_type.value_counts().to_dict(),states=x.conn_state.value_counts().to_dict(),services=x.service.value_counts().to_dict(),
        common=[dict(zip(['proto','conn_state','dst_port','src_pkts','dst_pkts','src_bytes','dst_bytes'],k),rows=n) for k,n in x.groupby(['proto','conn_state','dst_port','src_pkts','dst_pkts','src_bytes','dst_bytes']).size().nlargest(6).items()])
def main():
    lock=read('lock.json')
    path=ROOT/'rf_part1.joblib'
    assert lock['model_sha256']==sha256(path) and lock['protocol_sha256']==sha256(OUT/'protocol.json')
    assert not (OUT/'test.json').exists()
    d,idx,audit=reconstruct(sys.argv[1])
    assert audit==read('partition.json')
    x=d.iloc[idx[2]].copy()
    del d
    ids=verify_cases(x,'test',OLD)
    old=pd.read_csv(BEST/'test_evaluator_only.csv')
    assert old.case_id.equals(ids) and np.array_equal(old.label,x[LABEL])
    oldpred=pd.Categorical(old.prediction,categories=CLASSES).codes.astype(int)
    oldcm=np.bincount(codes(x)*6+oldpred,minlength=36).reshape(6,6)
    assert oldcm.tolist()==json.loads((BEST/'study.json').read_text())['test']['confusion_matrix']
    bundle=joblib.load(path)
    assert bundle['decision_scale']==lock['scale']
    m=bundle['pipeline']
    v=data('validation')
    assert metrics(codes(v),m.predict_proba(v[FEATURES]),lock['scale'])['confusion_matrix']==lock['validation']['confusion_matrix']
    start=time.perf_counter()
    s=m.predict_proba(x[FEATURES])
    pred=(s*np.array([*lock['scale'],1,1,1,1])).argmax(1)
    elapsed=time.perf_counter()-start
    assert np.allclose(s.sum(1),1) and np.isfinite(s).all()
    result=metrics(codes(x),s,lock['scale'])
    result.update(inference_s=elapsed,model_sha256=lock['model_sha256'],exploratory=True,rows=len(x),process_peak_mib=peak())
    frame=pd.DataFrame(dict(case_id=ids,label=x[LABEL].to_numpy(),prediction=np.array(CLASSES)[pred]))
    for i,c in enumerate(CLASSES):frame['score_'+c]=s[:,i]
    frame.to_csv(OUT/'test_evaluator_only.csv',index=False)
    save('test.json',result)
    print(result,flush=True)
    err=(codes(x)==1)&(oldpred==4)
    pre=x[err]
    diag={'prior_misses':profile(pre),'new_misses':profile(x[(codes(x)==1)&(pred==4)]),
        'new_predictions_for_prior_misses':dict(zip(CLASSES,np.bincount(pred[err],minlength=6))),
        'test_bf':profile(x[codes(x)==1])}
    t=sample(data('train'),'same')
    for omit in [['src_port','duration'],['src_port','duration','dst_port']]:
        columns=[c for c in FEATURES if c not in omit]
        sig=pd.util.hash_pandas_object(t[columns],index=False)
        b=pd.util.hash_pandas_object(pre[columns],index=False)
        diag['same_except_'+'_'.join(omit)]={c:int(b.isin(sig[t[LABEL]==c]).sum()) for c in CLASSES}
    # Inspect exact support for the most frequent error pattern after model lock.
    pattern=diag['prior_misses']['common'][0]
    for key,a in [('sample',t),('train',data('train')),('validation',v)]:
        mask=np.ones(len(a),dtype=bool)
        for k,value in pattern.items():
            if k!='rows':mask&=a[k].to_numpy()==value
        diag[key+'_pattern']=a.loc[mask,LABEL].value_counts().to_dict()
    save('error_audit.json',diag)
    save('group_sensitivity.json',dict(test=paired(x,oldpred,pred),
        validation=paired(v,np.load(CACHE/'current.npy').argmax(1),(np.load(CACHE/(lock['chosen']+'.npy'))*np.array([*lock['scale'],1,1,1,1])).argmax(1))))
if __name__=='__main__':main()
