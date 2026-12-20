"""Read-only integrity check of saved prior artifacts and new frozen inputs."""
import hashlib,json
from pathlib import Path
P=Path('final_eval')
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
report={}
for m in ['part1_final/preserved_before.json','phase_a/artifact_manifest.json','part2/artifact_manifest.json','round_c/manifest.json']:
    mf=Path(m);data=json.loads(mf.read_text())
    if isinstance(data,dict) and all(isinstance(v,str) and len(v)==64 for v in data.values()):
        errors=[];checked=0
        for path,digest in data.items():
            p=Path(path)
            if not p.is_file():errors.append({'path':path,'status':'missing'});continue
            if sha(p)!=digest:errors.append({'path':path,'status':'changed'})
            checked+=1
        report[m]={'entries':len(data),'checked':checked,'errors':errors}
    else:report[m]={'format':'unrecognized','keys':list(data)[:10]}
for p in ['part1_final/release/agent_inputs/detector.joblib','part1_final/release/agent_inputs/detector_contract.json','part1_final/release/agent_inputs/benign_reference.json','part2/knowledge/passages.json','round_c/core.py','round_c/cli.py','round_c/report.py','part2/agent.py','final_eval/blind.csv','final_eval/schedule.json','final_eval/protocol.md','final_eval/runner.py','final_eval/score.py']:
    report[p]=sha(Path(p))
print(json.dumps(report,indent=2))
