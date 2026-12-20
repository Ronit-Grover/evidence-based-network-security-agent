"""Read-only final integrity, labels not used for runtime validation."""
import hashlib,json
from pathlib import Path
from efficiency_corrective.runner import P,R,validate_case,read_cases,sha
from final_eval.runner import DIGEST
from round_c.core import verify_source
checks={}
for p in ['part1_final/preserved_before.json','phase_a/artifact_manifest.json','part2/artifact_manifest.json','round_c/manifest.json','final_eval/evaluation_manifest.json']:
    m=json.loads(Path(p).read_text());bad=[k for k,v in m.items() if not Path(k).is_file() or sha(Path(k))!=v]
    checks[p]={'entries':len(m),'mismatch':bad}
    assert not bad,(p,bad)
verify_source()
rows=read_cases(P/'blind.csv');schedule=json.loads((P/'schedule.json').read_text())
contexts=0;details=[]
for row,s in zip(rows,schedule):
    for mode in ['compact','full']:
        path=R/mode/f"case-{s['index']:03d}"
        marker=validate_case(path,row,mode)
        events=list(map(json.loads,(path/'trace.jsonl').read_text().splitlines()));calls=[e for e in events if e['kind']=='llm'];rep={e['llm_call_id']:e for e in events if e['kind']=='representation'};ctx=list(map(json.loads,(path/'context_calls.jsonl').read_text().splitlines()))
        assert len(ctx)==len(calls)
        for e,g in zip(calls,ctx):
            prompt=rep[e['call_id']]['actual_prompt'] if mode=='full' else e['prompt']
            assert hashlib.sha256(prompt.encode()).hexdigest()==g['prompt_sha256']
            assert g['schema']==e['schema']
            assert g['api_prompt_tokens']==e['result']['prompt_eval_count'] and g['output_tokens']==e['result']['eval_count']
            assert g['context_ok'] and g['slot_context']==8192 and g['headroom']>=150 and not any('truncating input prompt' in l for l in g['logs'])
            contexts+=1
        details.append(dict(index=s['index'],mode=mode,marker_sha=sha(path/'done.json'),context_calls=len(ctx)))
assert len(details)==48
out=dict(previous_artifacts=checks,contexts_verified=contexts,investigations_verified=len(details),details=details)
(P/'integrity.json').write_text(json.dumps(out,indent=2))
print('Verified prior manifests',sum(v['entries'] for v in checks.values()),'entries; 48 completed investigations;',contexts,'prompt hashes, schema, actual context and API responses')
