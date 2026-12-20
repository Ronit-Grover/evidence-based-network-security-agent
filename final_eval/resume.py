"""Resume original frozen cohort only. Do not read evaluator key or modify prior outputs."""
import argparse,hashlib,json,time,datetime,os
from pathlib import Path
from round_c.core import MODEL,DIGEST,Tools,request,memory,pressure,verify_source,save,validate
from part2.cli import read_cases
from final_eval.runner import one,ResourceMonitor
P=Path('final_eval');R=P/'runs';S=P/'resume_01'
def read(p):return json.loads(p.read_text())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def inspect_saved(rows,schedule):
    completed=[];partial=[];pending=[];hashes={}
    expected=[]
    for s,r in zip(schedule,rows):
        assert s['case_id']==r['case_id']
        for mode in (s['first'],'full' if s['first']=='compact' else 'compact'):
            path=R/mode/f"case-{s['index']:03d}"
            entry={'index':s['index'],'mode':mode,'case_id':s['case_id'],'path':str(path)}
            expected.append(entry)
            if not path.exists():pending.append(entry);continue
            files=['trace.jsonl','assessment.json','metrics.json','resource_samples.json','evaluation_metadata.json','incident_report.md']
            if not all((path/f).is_file() for f in files):
                partial.append(entry);continue
            a=read(path/'assessment.json');m=read(path/'metrics.json');e=[json.loads(l) for l in (path/'trace.jsonl').read_text().splitlines()]
            meta=read(path/'evaluation_metadata.json')
            assert a['case_id']==entry['case_id'] and a['configuration']=='bound'
            assert e[0]['kind']=='start' and e[0]['case_id']==entry['case_id'] and e[-1]['kind']=='finish'
            assert all(x['investigation_id']==a['investigation_id'] and x['seq']==i for i,x in enumerate(e,1))
            assert a['validation']==validate(e,a)==e[-1]['validation']
            assert m['llm_calls']==sum(x['kind']=='llm' for x in e) and m['tool_calls']==sum(x['kind']=='tool' for x in e)
            assert m['input_tokens']==sum(x.get('result',{}).get('prompt_eval_count',0) for x in e if x['kind']=='llm')
            assert m['output_tokens']==sum(x.get('result',{}).get('eval_count',0) for x in e if x['kind']=='llm')
            assert meta['evidence_representation']==mode
            assert any(x['digest']==DIGEST and x['context_length']==4096 for x in meta['residency']['models'])
            if mode=='full':
                ev=[x for x in e if x['kind']=='representation']
                assert len(ev)==m['llm_calls']
                assert all(hashlib.sha256(x['actual_prompt'].encode()).hexdigest()==x['sha256'] for x in ev)
            assert len(read(path/'resource_samples.json'))>0
            for f in files:hashes[str(path/f)]=sha(path/f)
            completed.append({**entry,'status':a['status'],'validation':a['validation']['valid']})
    assert len(completed)+len(partial)+len(pending)==120
    # Completed cases must form an exact prefix in the locked execution schedule.
    assert [(x['index'],x['mode']) for x in completed]==[(x['index'],x['mode']) for x in expected[:len(completed)]]
    return dict(completed=completed,partial=partial,pending=pending,completed_hashes=hashes)
def main():
    p=argparse.ArgumentParser();p.add_argument('--check-only',action='store_true');a=p.parse_args()
    verify_source()
    locked=read(P/'integrity_before.json')
    for f in ['final_eval/blind.csv','final_eval/schedule.json','final_eval/protocol.md','final_eval/runner.py','round_c/core.py','round_c/cli.py','round_c/report.py','part2/agent.py']:
        assert sha(Path(f))==locked[f],f
    rows=read_cases(P/'blind.csv');sched=read(P/'schedule.json')
    state=inspect_saved(rows,sched)
    print('Validated',len(state['completed']),'complete;',len(state['partial']),'partial;',len(state['pending']),'pending',flush=True)
    if a.check_only:
        print('partial',state['partial']);print('pending order',[(x['index'],x['mode']) for x in state['pending']]);return
    S.mkdir(exist_ok=False);save(S/'resume_inventory.json',state)
    # Archive the incomplete directory rather than delete it. Only unfinished
    # investigations will be started anew, in original paired order.
    for entry in state['partial']:
        path=Path(entry['path']);dest=S/'interrupted'/entry['mode']/path.name
        dest.parent.mkdir(parents=True,exist_ok=True);path.rename(dest)
    start=time.monotonic();initial=memory();initial_pressure=pressure()
    with ResourceMonitor() as mon:
        tools=Tools();loaded=time.monotonic()
        warm=request('/api/generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':'15m','options':{'num_ctx':4096}})
        ps=request('/api/ps')
    assert any(x['digest']==DIGEST and x['context_length']==4096 for x in ps['models'])
    save(S/'startup.json',dict(initial=initial,pressure_initial=initial_pressure,tools_init_s=loaded-start,warmup_s=time.monotonic()-loaded,model=MODEL,residency=ps,warm_response=warm,memory_after=memory(),pressure_after=pressure(),samples=mon.records))
    try:
        # Re-establish excluded warmup after restarting Python, not a final case.
        demo=read_cases(P/'demo.csv')[0]
        for mode in ('compact','full'):one(tools,demo,mode,S/'warmup'/mode)
        for entry in state['partial']+state['pending']:
            one(tools,rows[entry['index']-1],entry['mode'],Path(entry['path']))
        result=inspect_saved(rows,sched);assert len(result['completed'])==120
        assert all(sha(Path(p))==h for p,h in state['completed_hashes'].items())
        save(S/'verified_after.json',dict(count=len(result['completed']),prior_hashes_unchanged=len(state['completed_hashes']),resumed=len(state['partial'])+len(state['pending']),segment_elapsed_s=time.monotonic()-start))
        save(R/'complete.json',dict(cases=60,investigations=120,resumed=True,interruption_checkpoint=str(S/'resume_inventory.json'),resume_segment_elapsed_s=time.monotonic()-start,original_completed=len(state['completed'])))
    finally:
        save(S/'shutdown.json',dict(wall_s=time.monotonic()-start,memory=memory(),pressure=pressure(),residency=request('/api/ps')))
        request('/api/generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':0})
if __name__=='__main__':main()
