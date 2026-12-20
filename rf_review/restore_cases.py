"""Only for an extracted replay bundle. Recreate absent blind cases from the checked local CSV."""
from .prepare import *
if __name__=='__main__':
    d,indices,report=reconstruct(sys.argv[1])
    assert report==json.loads((ROOT/'recorded'/'partition.json').read_text())
    for name,i in zip(['validation','test'],indices[1:]):
        x=d.iloc[i][['uid']+FEATURES].copy()
        x.insert(0,'case_id',[f'{name}-{j:07d}' for j in range(len(x))])
        x.to_csv(OLD/(name+'_cases.csv'),index=False,mode='x')
