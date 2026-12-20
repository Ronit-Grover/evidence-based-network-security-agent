"""Development data only. Reduced signatures are descriptive, never classifier inputs."""
from .models import *
def summary(d):
    bf=d[d[LABEL]=='bruteforce']
    brief={}
    for c,x in d.groupby(LABEL):
        brief[c]=dict(rows=len(x),groups=x.group.nunique(),largest=x.group.value_counts().head(6).tolist(),
            services=x.service.value_counts().head(8).to_dict(),states=x.conn_state.value_counts().to_dict(),
            ports={str(i):n for i,n in x.dst_port.value_counts().head(8).items()},
            quantiles=x[['duration','src_pkts','dst_pkts','src_bytes','dst_bytes']].quantile([.1,.5,.9]).to_dict())
    return dict(classes=brief,ftp_ssh_service=int(bf.service.isin(['ftp','ssh']).sum()),
        bf_subtypes=bf.attack_type.value_counts().to_dict(),ports={str(p):d[(d.dst_port==p)&(d.conn_state==s)][LABEL].value_counts().to_dict()
          for p,s in [(8080,'SF'),(3478,'SF'),(21,'REJ'),(21,'SF')]})
def overlap(t,v):
    out={}
    for omit in [['src_port'],['src_port','duration'],['src_port','duration','dst_port']]:
        key=[c for c in FEATURES if c not in omit]
        a=pd.util.hash_pandas_object(t[key],index=False)
        b=pd.util.hash_pandas_object(v[key],index=False)
        out['without_'+'_'.join(omit)]={c:int(b.isin(a[t[LABEL]==c]).sum()) for c in CLASSES}
    return out
def errors(v,s):
    pred=np.array(CLASSES)[s.argmax(1)]
    ix=v[LABEL].eq('bruteforce')
    e=v[ix & (pred=='benign')]
    return dict(bf_as_benign=len(e),by_port={str(p):n for p,n in e.dst_port.value_counts().head(10).items()},
                bf_as_probe=int((ix&(pred=='probe')).sum()),bf_recall_by_port={str(p):[int((pred[ix & (v.dst_port==p)]=='bruteforce').sum()),int((ix & (v.dst_port==p)).sum())] for p in [8080,3478]})
if __name__=='__main__':
    t,v=data('train'),data('validation')
    m=joblib.load(BEST/'selected_model.joblib')['pipeline']
    s=np.load(CACHE/'current.npy')
    bf=v[v[LABEL]=='bruteforce']
    audit=dict(train=summary(t),validation=summary(v),overlap=overlap(t,bf),
               current_errors=errors(v,s),sample=summary(sample(t,'same')))
    save('diagnosis.json',audit)
    print(audit['overlap'],audit['current_errors'],flush=True)
    # Permute one raw column at a time on the full validation partition.
    y=codes(v); base=metrics(y,s)
    drops={}
    for c in ['dst_port','src_port','service','conn_state','duration','src_bytes','dst_bytes','http_status_error']:
        x=v[FEATURES].copy()
        x[c]=np.random.default_rng(413).permutation(x[c].to_numpy())
        z=metrics(y,m.predict_proba(x))
        drops[c]={'macro_f1_drop':base['macro_f1']-z['macro_f1'],'brute_f1_drop':base['per_class']['bruteforce']['f1']-z['per_class']['bruteforce']['f1']}
    save('permutation.json',drops)
    print(drops)
