"""Package evaluation artifacts, with frozen source snapshots and prior hashes."""
import hashlib,json,zipfile
from pathlib import Path
P=Path('final_eval')
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
files=[]
for p in P.rglob('*'):
    if p.is_file() and not set(p.relative_to(P).parts)&{'cache','preview','__pycache__'} and p.suffix not in {'.zip','.aux','.log.gz'} and p.name!='evaluation_manifest.json':files.append(p)
for p in ['round_c/core.py','round_c/cli.py','round_c/report.py','round_c/score.py','round_c/trace_audit.py','round_c/freeze.sha256','round_c/protocol.md','round_c/__init__.py','part2/agent.py','part2/cli.py','part2/__init__.py','part2/knowledge/passages.json','part1_final/release/agent_inputs/detector_contract.json','part1_final/release/agent_inputs/benign_reference.json','Modelfile.local']:
    files.append(Path(p))
files=sorted(set(files))
manifest=P/'evaluation_manifest.json'
manifest.write_text(json.dumps({str(p):sha(p) for p in files},indent=2))
name=P/'NetsLab_Final_Evaluation_Study.zip'
with zipfile.ZipFile(name,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in files+[manifest]:z.write(p,str(p))
with zipfile.ZipFile(name) as z:assert z.testzip() is None
print('Packaged',len(files)+1,'files;',name.stat().st_size,'bytes')
