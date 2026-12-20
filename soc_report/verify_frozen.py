"""Read-only integrity checks; no existing artifact is modified."""
import hashlib,json
from pathlib import Path
files=['part1_final/preserved_before.json','phase_a/artifact_manifest.json','part2/artifact_manifest.json','round_c/manifest.json','final_eval/evaluation_manifest.json','efficiency_corrective/manifest.json']
seen={};result={}
def sha(p):
    if p not in seen:
        if not Path(p).is_file():seen[p]=None
        else:
            with open(p,'rb') as f:seen[p]=hashlib.file_digest(f,'sha256').hexdigest()
    return seen[p]
for f in files:
    entries=json.loads(Path(f).read_text());bad=[k for k,v in entries.items() if sha(k)!=v]
    result[f]={'entries':len(entries),'mismatches':bad}
for f in ['part1_final/release/agent_inputs/detector.joblib','part2/knowledge/passages.json','round_c/core.py','round_c/cli.py','round_c/report.py']:result[f]=sha(f)
Path('soc_report/integrity.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
