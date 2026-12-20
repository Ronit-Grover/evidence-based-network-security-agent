"""Pack scripts and evidence. Exclude all secrets, the holdout, caches and runtime binaries."""
from pathlib import Path
import zipfile,json,hashlib
R=Path('round_c')
files=[]
for p in R.rglob('*'):
    if p.is_file() and not set(p.parts)&{'cache','__pycache__','preview'} and p.suffix not in ('.zip','.png','.pyc') and p.name!='manifest.json':files.append(p)
files+=list(map(Path,('Modelfile.local','part2/__init__.py','part2/agent.py','part2/cli.py','part2/knowledge/passages.json','phase_a/config/shap_environment.txt','phase_a/config/base_environment.txt','part1_final/release/agent_inputs/benign_reference.json','part1_final/release/agent_inputs/detector_contract.json')))
manifest={}
for p in files:
    raw=p.read_bytes()
    assert (b'nva'+b'pi-') not in raw and '.env'!=p.name and 'test_flows' not in p.name and 'test_predictions' not in p.name
    manifest[str(p)]=hashlib.sha256(raw).hexdigest()
(R/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
out=R/'NetsLab_Validation_Study.zip'
with zipfile.ZipFile(out,'x',zipfile.ZIP_DEFLATED) as archive:
    for p in sorted(files+[R/'manifest.json']):archive.write(p,str(p))
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    assert all(hashlib.sha256(z.read(k)).hexdigest()==v for k,v in manifest.items())
    print('verified',len(z.namelist()),out.stat().st_size)
