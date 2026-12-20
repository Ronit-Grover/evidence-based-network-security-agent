"""Rendering regression on archived outcomes; no new inference, scoring or tuning."""
import json, shutil, hashlib, re
from pathlib import Path
from .renderer import render, exact, exact_signed, signed, headline, observed, reftext, e, fmeta
P=Path('soc_report'); dest=P/'verification';dest.mkdir(exist_ok=True)
def load(p):return json.loads(p.read_text())
def audit(out):
    a=load(out/'assessment.json'); idx=load(out/'report_evidence_index.json'); trace=[json.loads(l) for l in (out/'trace.jsonl').read_text().splitlines()]
    expected={i:r for t in trace if t['kind']=='tool' and t['status']=='ok' for i,r in t['records'].items()}
    assert idx['records']==expected and idx['trace_sha256']==hashlib.sha256((out/'trace.jsonl').read_bytes()).hexdigest()
    tex=(out/'incident_report.tex').read_text()
    if a.get('detector'):
        for k,s in a['detector']['scores'].items():
            assert e(exact(s)) in tex and e(headline(s)) in tex and f'{s*3.4:.6f}in' in tex
    for card in a.get('cards',[]):
        for x in card['links']:
            assert x['delta']==expected[x['attribution_id']]['delta']
            assert x['observed']==expected[x['observation_id']]['value']
            assert e(signed(x['delta'])) in tex
        assert e(expected[card['knowledge_id']]['url']) in tex
    primary=(a.get('cards') or [{}])[0].get('target') or (a.get('detector') or {}).get('prediction')
    for f,o in idx['observations'].items():
        row=next(line for line in tex.splitlines() if e(f+' ['+fmeta(f)[1]+']') in line)
        assert e(observed(f,o['value'])) in row and e(reftext(o['reference'])) in row
        r=next((r for r in expected.values() if r.get('target')==primary and r.get('feature')==f and 'delta' in r),None)
        if r:assert e(exact_signed(r['delta'])) in row
    assert load(out/'pdf_status.json')['success']
    assert 'Overfull' not in load(out/'pdf_status.json')['log']
    return dict(status=a['status'],family=a['suspected_class'],source_records=len(expected),validated_references=a['validation']['resolved'],pdf_bytes=(out/'incident_report.pdf').stat().st_size)
def main():
    samples={}; roots=[Path('final_eval/runs/compact'),Path('final_eval/runs/full'),Path('final_eval/omission_run')]
    for root in roots:
        for p in sorted(root.glob('case-*/assessment.json')):
            a=load(p);k=a['suspected_class'] if a['status']=='accepted' else 'incomplete'
            if k not in samples:samples[k]=p.parent
    result={}
    for k,source in samples.items():
        out=dest/k;out.mkdir(exist_ok=True)
        for name in ('assessment.json','metrics.json','trace.jsonl'):shutil.copyfile(source/name,out/name)
        render(out,load(out/'assessment.json'),load(out/'metrics.json'),True)
        result[k]={'archive':str(source),**audit(out)}
    result['new_demo']=audit(P/'demo_run/case-001')
    (P/'verification_results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
