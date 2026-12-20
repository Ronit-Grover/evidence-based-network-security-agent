from pathlib import Path
import json,hashlib,zipfile
P=Path('efficiency_corrective');files=[]
for p in P.rglob('*'):
    if p.is_file() and not set(p.relative_to(P).parts)&{'cache','preview','__pycache__'} and p.suffix not in {'.zip','.aux'} and p.name not in {'manifest.json','run.lock'}:files.append(p)
for p in ['round_c/core.py','round_c/cli.py','round_c/report.py','round_c/score.py','round_c/freeze.sha256','round_c/protocol.md','round_c/__init__.py','part2/agent.py','part2/cli.py','part2/__init__.py','part2/knowledge/passages.json','part1_final/release/agent_inputs/detector_contract.json','part1_final/release/agent_inputs/benign_reference.json','Modelfile.local','final_eval/runner.py','final_eval/demo.csv','final_eval/runs/warmup/full/trace.jsonl','final_eval/offline/selection.json','final_eval/blind.csv','final_eval/evaluation_manifest.json','final_eval/offline/context_audit.json','final_eval/offline/metrics.json']:
    files.append(Path(p))
files=sorted(set(files));manifest=P/'manifest.json'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
manifest.write_text(json.dumps({str(p):sha(p) for p in files},indent=2))
out=P/'NetsLab_Corrective_Efficiency_Study.zip'
with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in files+[manifest]:z.write(p,str(p))
with zipfile.ZipFile(out) as z:assert z.testzip() is None
print(len(files)+1,'files;',out.stat().st_size,'bytes')
