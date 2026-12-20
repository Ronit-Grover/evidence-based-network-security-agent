"""Export a bounded offline study with both reference forests, the locked RF and the LaTeX source."""
from pathlib import Path
import zipfile,hashlib,sys,platform,json
import sklearn,joblib,pandas,numpy,scipy
root=Path('rf_review')
out=root/'NetsLab_RF_Study.zip'
items={}
def add(p,name=None):
    items[name or str(p)]=p
for suffix in ['*.py','*.tex','*.pdf','*.sh']:
    for p in root.glob(suffix): add(p)
for p in (root/'results').glob('*'):add(p,'rf_review/recorded/'+p.name)
add(root/'rf_part1.joblib','rf_review/recorded/rf_part1.joblib')
for n in ['src/detector.py','src/__init__.py','scripts/optimize_rf.py','scripts/compare_history_rf.py','scripts/compare_rf.py','scripts/evaluate_rf_candidate.py','requirements.txt','artifacts/detector/model.joblib','artifacts/rf_optimization/selected_model.joblib','artifacts/rf_optimization/test_evaluator_only.csv']:
    add(Path(n))
for d in ['detector','rf_optimization','rf_experiments']:
    for p in (Path('artifacts')/d).glob('*.json'):add(p)
notes="""NetsLab | Part 1 RF review | 18 December 2026
Open rf_review/NetsLab_RF_Review.pdf. All figures are based on the local CSV identified by recorded/partition.json under rf_review.
The original CSV is not distributed. Use Kaggle netslabdemo/netslab-5g-oran-idd, Network_Dataset.csv, with the exact recorded SHA-256. Dataset attribution in the report. Use only trusted joblib artifacts.

The original detector is artifacts/detector/model.joblib. The incumbent is artifacts/rf_optimization/selected_model.joblib. The locked research candidate is rf_review/recorded/rf_part1.joblib. No agent is included.
To classify a blind CSV containing the 19 source features from the archive root, run
python -m rf_review.predict blind.csv predictions.csv --model rf_review/recorded/rf_part1.joblib
This wrapper applies the decision multiplier. The standalone sklearn pipeline uses raw argmax, which differs. Saved class scores are raw. Keep all evaluator-only files and labels separate from any agent.

To replay the complete new study, extract a fresh copy, create a Python 3.12 virtual environment, activate it, then run
python -m pip install -r requirements.txt
sh rf_review/replay.sh /absolute/path/to/Network_Dataset.csv
The script restores blind input rows, trains the new variants, reuses the two saved controls and compares new matrices against the archived ones. It writes to rf_review/results and rf_review/cache. The recorded folder stays separate. Timings and serialization hashes can vary. Tables can be compiled with tectonic rf_review/NetsLab_RF_Review.tex. The narrative describes the recorded run.
Study seeds, guards and multipliers are in protocol.json. The initial weighted pandas sampling attempt raised an exception before fitting. The implemented sampler uses exponential keys for sampling without replacement. No failed model score was discarded.
"""
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
    z.writestr('START_HERE.txt',notes)
    z.writestr('environment.json',json.dumps(dict(python=sys.version,machine=platform.machine(),platform=platform.platform(),packages={m.__name__:m.__version__ for m in [sklearn,joblib,numpy,pandas,scipy]}),indent=2))
    for name,p in sorted(items.items()):z.write(p,name)
    z.writestr('SHA256SUMS',''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+n+'\n' for n,p in sorted(items.items())))
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    assert hashlib.sha256(z.read('rf_review/recorded/rf_part1.joblib')).hexdigest()==json.loads(z.read('rf_review/recorded/lock.json'))['model_sha256']
    print(len(z.namelist()),out.stat().st_size)
