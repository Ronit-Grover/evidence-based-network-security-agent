"""Normalize previous and new results into comparable machine-readable tables."""
from .models import *
def exports():
    lock=read('lock.json')
    p=read('protocol.json')
    tables=[];detail=[];matrix=[]
    def add(round_,name,split,q,fit=None,infer=None,mem=None):
        cm=np.array(q['confusion_matrix'])
        assert cm.shape==(6,6)
        tp=np.diag(cm); n=cm.sum(axis=1); f=2*tp/(n+cm.sum(0)).clip(min=1)
        assert abs(q['accuracy']-tp.sum()/n.sum())<1e-9 and abs(q['macro_f1']-f.mean())<1e-9
        tag=dict(study=round_,model=name,partition=split)
        tables.append(dict(**tag,accuracy=q['accuracy'],macro_f1=q['macro_f1'],benign_f1=f[0],bruteforce_f1=f[1],benign_fpr=1-tp[0]/n[0],fit_s=fit,inference_s=infer,worker_peak_mib=mem))
        for i,c in enumerate(CLASSES):
            detail.append(dict(**tag,label=c,precision=tp[i]/max(1,cm[:,i].sum()),recall=tp[i]/n[i],f1=f[i],support=n[i]))
            matrix.append(dict(**tag,true=c,**dict(zip(CLASSES,cm[i]))))
    early=Path('artifacts/rf_experiments')
    old=json.loads((OLD/'metrics.json').read_text())
    prior=json.loads((BEST/'study.json').read_text())
    for q in json.loads((early/'validation_comparison.json').read_text())['candidates']:
        add('early',q['name'],'validation',q)
    h=json.loads((early/'history_validation.json').read_text())
    add('early','history','validation',h)
    for q in prior['candidates']:add('prior',q['name'],'validation',q,q['fit_s'],q['inference_s'])
    for k in list(p['models'])+[k+'_137' for k in lock['seed_check']]:
        q=read(k+'.json')
        add('review',k,'validation',q,q['fit_s'],q['inference_s'],q['process_peak_mib'])
    for q in read('decisions.json'):
        add('decision',str(q['scale']),'validation',q)
    add('review','locked','validation',lock['validation'])
    add('early','original','test',old['test'])
    add('early','deeper','test',json.loads((early/'candidate_test_metrics.json').read_text()))
    add('prior','current','test',prior['test'],infer=prior['test']['inference_s'])
    q=read('test.json')
    add('review','locked','test',q,infer=q['inference_s'])
    for name,items in [('comparison',tables),('per_class',detail),('confusion',matrix)]:
        pd.DataFrame(items).to_csv(OUT/(name+'.csv'),index=False)
if __name__=='__main__':exports()
