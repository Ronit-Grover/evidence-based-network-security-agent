"""Single-flow RF models. All feature calculations are row-local."""
from .prepare import *
from src.detector import CAT,NUM,make_pipeline
from sklearn.preprocessing import FunctionTransformer
from sklearn.pipeline import Pipeline
import joblib, resource, time
CACHE=ROOT/'cache'
def data(k): return pd.read_pickle(CACHE/(k+'.pkl'))
def augment(x):
    z=x[FEATURES].copy()
    for side in ('src','dst'):
        size=x[side+'_ip_bytes']
        n=x[side+'_pkts'].clip(lower=1)
        z[side+'_wire_per_packet']=size/n
        z[side+'_payload_per_packet']=x[side+'_bytes']/n
        z[side+'_payload_share']=x[side+'_bytes']/size.clip(lower=1)
    for field in ('pkts','ip_bytes'):
        a,b=x['src_'+field],x['dst_'+field]
        z[field+'_response_share']=b/(a+b).clip(lower=1)
    z['both_payload']=((x.src_bytes>0)&(x.dst_bytes>0)).astype(int)
    z['empty_exchange']=((x.src_bytes==0)&(x.dst_bytes==0)).astype(int)
    return z
def peak():
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=='darwin' else 1024),2)
def metrics(y,s,scale=(1.,1.)):
    pred=(s*np.array([*scale,1,1,1,1])).argmax(1)
    cm=np.bincount(6*y+pred,minlength=36).reshape(6,6)
    n=cm.sum(1); tp=cm.diagonal(); totals=cm.sum(0)
    p=tp/totals.clip(min=1); r=tp/n.clip(min=1); f=2*tp/(n+totals).clip(min=1)
    return dict(scale=list(scale),accuracy=tp.sum()/len(y),macro_f1=f.mean(),macro_precision=p.mean(),
                macro_recall=r.mean(),benign_fpr=1-r[0],confusion_labels=CLASSES,confusion_matrix=cm.tolist(),
                per_class={c:dict(precision=p[i],recall=r[i],f1=f[i],support=n[i]) for i,c in enumerate(CLASSES)})
def codes(d):return pd.Categorical(d[LABEL],categories=CLASSES).codes.astype('int64')
def sample(d,scheme):
    pieces=[]
    for _,g in d.groupby(LABEL):
        w=None
        if scheme=='diverse' and len(g)>75000:
            w=g.groupby('group').group.transform('size').astype(float)**(-.5)
        if w is None:
            pieces.append(g.sample(n=min(len(g),75000),random_state=73))
        else:
            # Exponential race for sequential weighted draws without replacement.
            keys=np.random.default_rng(73).exponential(size=len(g))/w.to_numpy()
            pieces.append(g.iloc[np.argsort(keys)[:75000]])
    return pd.concat(pieces)
def fit(name,cfg):
    t=data('train')
    v=data('validation')
    x=sample(t,cfg['sampling'])
    counts=x[LABEL].value_counts()
    weights={c:np.sqrt(len(x)/(6*counts[c])) for c in CLASSES}
    weights['bruteforce']*=cfg['bf']
    if cfg['group_weight']:
        raw=x.groupby([LABEL,'group']).group.transform('size').astype(float).pow(-.25)
        sw=(raw/raw.groupby(x[LABEL]).transform('mean')).clip(.25,4.)
        sw/=sw.groupby(x[LABEL]).transform('mean')
    else: sw=None
    params=dict(max_depth=cfg['depth'],min_samples_leaf=cfg['leaf'],min_samples_split=cfg['split'],
                max_features=cfg['features'],random_state=cfg['seed'],class_weight=weights,n_estimators=cfg['trees'],n_jobs=3)
    if cfg['file']:
        file=Path(cfg['file'])
        bundle=joblib.load(file)
        m=bundle['pipeline']
        assert len(m[-1].estimators_)==96
        fit_s=None
    else:
        m=make_pipeline().set_params(**{'model__'+k:a for k,a in params.items()})
        if cfg['shape']:
            cols=augment(x.iloc[:1]).columns
            m[0].transformers[0]=('num',m[0].transformers[0][1],[c for c in cols if c not in CAT])
            m=Pipeline([('shape',FunctionTransformer(augment)),*m.steps])
        start=time.perf_counter()
        m.fit(x[FEATURES],x[LABEL],model__sample_weight=sw)
        fit_s=time.perf_counter()-start
        file=CACHE/(name+'.joblib')
        b=t[t[LABEL]=='benign']
        ref={c:float(b[c].median()) if c in NUM else str(b[c].mode()[0]) for c in FEATURES}
        bundle=dict(pipeline=m,reference=ref,features=FEATURES,classes=list(m.classes_))
    assert list(m.classes_)==CLASSES
    start=time.perf_counter()
    s=m.predict_proba(v[FEATURES])
    infer=time.perf_counter()-start
    y=codes(v)
    rec=metrics(y,s)
    if name=='current':
        prev=json.loads((BEST/'study.json').read_text())
        assert rec['confusion_matrix']==prev['candidates'][-1]['confusion_matrix']
        fit_s=prev['candidates'][-1]['fit_s']
    if name=='original':
        assert rec['confusion_matrix']==json.loads((OLD/'metrics.json').read_text())['validation']['confusion_matrix']
        fit_s=json.loads((OLD/'training_resources.json').read_text())['model_fit_s']
    if not cfg['file']: joblib.dump(bundle,file,compress=2)
    names=m.named_steps['preprocess'].get_feature_names_out()
    imp=dict(sorted(zip(names,m[-1].feature_importances_),key=lambda p:-p[1]))
    rec.update(name=name,fit_s=fit_s,inference_s=infer,process_peak_mib=peak(),model_bytes=file.stat().st_size,
               actual_parameters=m[-1].get_params(),importance=imp,
               sampled=(json.loads((OLD/'metadata.json').read_text())['sampled_training_counts'] if name=='original' else counts.to_dict()))
    np.save(CACHE/(name+'.npy'),s)
    save(name+'.json',rec)
    print(name, *(round(a,5) for a in [rec['accuracy'],rec['macro_f1'],rec['per_class']['benign']['f1'],rec['per_class']['bruteforce']['f1'],rec['benign_fpr']]),flush=True)
if __name__=='__main__':
    # Use importable transformation names in serialized candidate pipelines.
    from rf_review.models import fit
    name=sys.argv[1]
    fit(name,read('protocol.json')['models'][name])
