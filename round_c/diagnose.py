"""Read prior validation traces only. No live model or label access."""
import json,hashlib
from pathlib import Path
from collections import Counter
P=Path('round_c/offline'); old=Path('part2/results/fresh_validation_run')
phase=Path('phase_a/results')
def jl(p):return list(map(json.loads,p.read_text().splitlines()))
def read(p):return json.loads(p.read_text())
def main():
    result={}
    for p in (list(phase.glob('ollama_*_reasoning.jsonl'))+list(phase.glob('*typed*.jsonl'))):
        rows=jl(p);flags=Counter();examples=[]
        for r in rows:
            s=r.get('assessment',{});flags['contract_pass']+=int(s.get('contract_valid',False))
            for k,v in s.get('checks',{}).items():
                if not v:flags[k+'_failed']+=1
            if r.get('case_id','').endswith(('df91f2','6c933d','0ef21a')):examples.append({'case':r['case_id'],'parsed':s.get('parsed')})
        result[p.name]={'n':len(rows),'checks':dict(flags),'selected_examples':examples}
    traces=[]
    for p in sorted(old.glob('case-*/trace.jsonl')):
        events=jl(p);a=read(p.parent/'assessment.json')
        failures=[e for e in events if e['kind']=='rejection'];calls=[e for e in events if e['kind']=='llm']
        target=a['detector']['prediction'];values=list(a['evidence'].values())
        traces.append(dict(case=p.parent.name,rf=target,margin=a['detector']['margin'],score=a['detector']['scores'],chosen_fields=[v['feature'] for v in values if 'feature' in v],
                     tools=[e['action'] for e in events if e['kind']=='tool'],failed_attempts=len(failures),unique_failed_outputs=len(set(json.dumps(e['action'],sort_keys=True) for e in failures)),last_four_prompts=len(set(e['prompt'] for e in calls[-4:])),last_four_schemas=len(set(json.dumps(e['schema']) for e in calls[-4:])),last_attempt=calls[-1]['response']))
    result['prior_B']=traces
    (P/'prior_audit.json').write_text(json.dumps(result,indent=2))
    print([(k,r['checks']) for k,r in result.items() if isinstance(r,dict)])
    print([(r['case'],r['last_four_prompts'],r['last_four_schemas']) for r in traces if r['failed_attempts']])
if __name__=='__main__':main()
