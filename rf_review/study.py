"""Freeze the design before fitting. No test evaluation in this file."""
from .models import *
import subprocess
def config(**kw):
    return dict(dict(sampling='same',bf=1.,depth=30,leaf=2,split=2,features=.5,trees=96,seed=73,group_weight=False,shape=False,file=None),**kw)
models=dict(original=config(file=str(OLD/'model.joblib'),depth=18,leaf=4,features='sqrt',sampling='original25'),
            current=config(file=str(BEST/'selected_model.joblib')),
            fine=config(leaf=1),smooth=config(split=12),weight=config(bf=1.45),
            diverse=config(sampling='diverse'),groups=config(group_weight=True),
            shape=config(shape=True),shape_light=config(shape=True,features=.25),
            shape_fine=config(shape=True,leaf=1))
def run(name):
    subprocess.run([sys.executable,'-B','-m','rf_review.models',name],check=True)
if __name__=='__main__':
    if (OUT/'lock.json').exists(): raise RuntimeError('Use a fresh results directory for a rerun')
    save('protocol.json',dict(models=models,selection='Use raw scores first. Require validation accuracy >= current, benign and BF F1 >= current - .005, other F1 >= current - .01. Max macro F1 then BF F1 then accuracy. Confirm top new raw candidate vs current with second seed 137. Retain only with positive mean macro gain and nonnegative mean accuracy gain. Check one simple score adjustment on chosen RF only, using grouped two-way validation cross-check. Require same floors, macro gain >= .001 pooled and positive on both halves at that fixed multiplier. Never use test to select.',
        adjustments=[[1,.8],[1,1.2],[1.1,1],[1.1,1.2],[.9,1]],group_seed=661,control='current',
        note='Original and current use saved artifacts. Exact classifier settings in each result. No calibration. Scores are not probabilities of a real incident.'))
    for name in models: run(name)
