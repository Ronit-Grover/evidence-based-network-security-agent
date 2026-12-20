"""Perform selection using validation data only. Write a hashed lock before any test inspection."""
from .study import *
from sklearn.model_selection import GroupShuffleSplit
def f(z,c):return z['per_class'][c]['f1']
def qualifies(z,b):
    return z['accuracy']>=b['accuracy'] and all(f(z,c)>=f(b,c)-(.005 if i<2 else .01) for i,c in enumerate(CLASSES))
def key(z):return z['macro_f1'],f(z,'bruteforce'),z['accuracy']
def select():
    p=read('protocol.json')
    assert not (OUT/'lock.json').exists()
    z={k:read(k+'.json') for k in p['models']}
    b=z['current']
    eligible=[k for k in z if qualifies(z[k],b)]
    top=max(eligible,key=lambda k:key(z[k]))
    print('Eligible',eligible,'winner',top,flush=True)
    chosen=top
    check={}
    if top!='current':
        for k in ['current',top]:
            cfg=dict(p['models'][k],seed=137,file=None)
            # Run in an independent worker to keep memory measurements comparable.
            if not (OUT/(k+'_137.json')).exists():
                subprocess.run([sys.executable,'-B','-c',
                    'from rf_review.models import fit; fit('+repr(k+'_137')+', '+repr(cfg)+')'],check=True)
            check[k]=read(k+'_137.json')
        for field in ['accuracy','macro_f1']:
            gain=(z[top][field]-b[field]+check[top][field]-check['current'][field])/2
            if gain<0 or (gain==0 and field=='macro_f1'):chosen='current'
    v=data('validation')
    y=codes(v)
    halves=list(next(GroupShuffleSplit(n_splits=1,test_size=.5,random_state=p['group_seed']).split(v,groups=v.group)))
    s=np.load(CACHE/(chosen+'.npy'))
    ref=z[chosen]
    opts=[]
    for scale in [[1,1]]+p['adjustments']:
        r=metrics(y,s,scale)
        parts=[metrics(y[i],s[i],scale) for i in halves]
        r['halves']=parts
        r['eligible']=scale==[1,1] or (qualifies(r,b) and r['macro_f1']>=ref['macro_f1']+.001 and all(a['macro_f1']>c['macro_f1'] for a,c in zip(parts,opts[0]['halves'])))
        opts.append(r)
    save('decisions.json',opts)
    selected=max((r for r in opts if r['eligible']),key=key)
    source=p['models'][chosen]['file'] or CACHE/(chosen+'.joblib')
    bundle=joblib.load(source)
    bundle.update(decision_scale=selected['scale'],decision_rule='Argmax of raw scores times [benign,bruteforce,1,1,1,1]',study_id=chosen)
    final=ROOT/'rf_part1.joblib'
    joblib.dump(bundle,final,compress=3)
    save('lock.json',dict(eligible=eligible,raw_top=top,seed_check=list(check),chosen=chosen,scale=selected['scale'],
        validation={k:x for k,x in selected.items() if k!='halves'},model_sha256=sha256(final),bytes=final.stat().st_size,protocol_sha256=sha256(OUT/'protocol.json')))
    print('Locked',chosen,selected['scale'],key(selected))
if __name__=='__main__':select()
