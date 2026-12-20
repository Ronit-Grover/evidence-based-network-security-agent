"""Post-lock descriptive audit of errors in saved predictions only."""
from .models import *
def pattern(x):
    return ((x.proto=='tcp')&(x.conn_state=='REJ')&(x.src_pkts==1)&(x.dst_pkts==1)&(x.src_bytes==0)&(x.dst_bytes==0))
if __name__=='__main__':
    assert read('test.json')['model_sha256']==read('lock.json')['model_sha256']
    x=pd.read_csv(OLD/'test_cases.csv')
    a=pd.read_csv(BEST/'test_evaluator_only.csv')
    b=pd.read_csv(OUT/'test_evaluator_only.csv')
    assert a.case_id.equals(x.case_id) and a.case_id.equals(b.case_id)
    keep=pattern(x)&(x.dst_port==6969)&(a.label=='bruteforce')&(a.prediction=='probe')
    d=data('train')
    out={}
    for k,v in [('train',d),('fitted',sample(d,'same')),('validation',data('validation'))]:
        simple=v[pattern(v)]
        out[k]=dict(without_port=simple[LABEL].value_counts().to_dict(),port_only=v[v.dst_port==6969][LABEL].value_counts().to_dict(),
                    same_port=simple[simple.dst_port==6969][LABEL].value_counts().to_dict())
    for k,v in [('prior',a),('locked',b)]:
        out[k]=dict(predictions=v[keep].prediction.value_counts().to_dict(),
                    median_scores=v.loc[keep,['score_probe','score_bruteforce']].median().to_dict(),
                    bf_as_benign=int(((v.label=='bruteforce')&(v.prediction=='benign')).sum()))
    # Aggregate path support in the existing forest, without using any test labels for fitting.
    m=joblib.load(BEST/'selected_model.joblib')['pipeline']
    tx=m[0].transform(x.loc[keep,FEATURES])
    use=np.zeros(m[-1].n_features_in_)
    for tree in m[-1].estimators_:
        freq=np.asarray(tree.decision_path(tx).sum(axis=0)).ravel()
        features=tree.tree_.feature
        ok=features>=0
        use+=np.bincount(features[ok],weights=freq[ok],minlength=len(use))
    out['mean_path_splits_per_tree']=dict(sorted(zip(m[0].get_feature_names_out(),use/(keep.sum()*96)),key=lambda p:-p[1])[:10])
    save('path_audit.json',out)
    print(out)
