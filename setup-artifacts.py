"""Install only trusted frozen release artifacts from an authorized local bundle."""
from pathlib import Path
import hashlib,shutil,argparse,json
P=Path(__file__).resolve().parent
a=argparse.ArgumentParser();a.add_argument('release',type=Path,help='directory containing agent_inputs/ and evaluator_only/');args=a.parse_args()
src=args.release/'agent_inputs'; dst=P/'part1_final/release/agent_inputs'
expected='c3fa1568615e8f2616c200a601eb0bf04e7ba0296f810a6dfaf4eb38705add9a'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert digest(src/'detector.joblib')==expected,'wrong detector; do not load untrusted joblib'
for name in ('detector_contract.json','benign_reference.json'):
    assert digest(src/name)==digest(dst/name),f'wrong {name}'
for name in ('detector.joblib','validation_flows.csv','test_flows.csv'):
    f=src/name
    if not f.exists():continue
    t=dst/name
    if t.exists():
        assert digest(f)==digest(t),f'refusing overwrite {t}'
    else:shutil.copyfile(f,t)
    assert digest(f)==digest(t)
print('Frozen model verified and installed. Evaluator-only data are deliberately not copied by this command.')
