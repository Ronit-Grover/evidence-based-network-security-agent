"""Offline actual-tool and replay checks. Does not run or contact an LLM."""
from pathlib import Path
import sys,json,hashlib,tempfile,shutil
from round_c.core import verify_source,validate
from part2.agent import Tools,CLASSES
from part2.cli import read_cases
from soc_report.renderer import render
assert not any('/Documents/Codex/' in p for p in sys.path)
verify_source()
row=read_cases(Path('soc_report/cli_check_blind.csv'),'flow-94a92ba9d9abafa1f0082834')[0]
tools=Tools(); observed=tools.inspect(row); detector=tools.detect(row); expl=tools.explain(row,detector); knowledge=tools.retrieve(detector['prediction'])
assert len(observed)==19 and len(detector['scores'])==6 and len(expl['grouped'])==19 and knowledge
assert expl['max_additivity_residual']<1e-5
saved=Path('soc_report/cli_check_run/case-001')
ass=json.loads((saved/'assessment.json').read_text());metrics=json.loads((saved/'metrics.json').read_text())
assert all(abs(detector['scores'][c]-ass['detector']['scores'][c])<1e-12 for c in CLASSES)
events=[json.loads(line) for line in (saved/'trace.jsonl').read_text().splitlines()]
assert validate(events,ass)==ass['validation']
with tempfile.TemporaryDirectory(dir='.local') as t:
    out=Path(t)
    shutil.copyfile(saved/'trace.jsonl',out/'trace.jsonl')
    render(out,ass,metrics,True)
    assert (out/'incident_report.pdf').stat().st_size>1000
print('PASS: 19 observations, 6 RF scores match saved scores, class-specific TreeSHAP additivity, knowledge retrieval, frozen trace validation, offline PDF compilation.')
