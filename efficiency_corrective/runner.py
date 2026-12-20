"""Re-use immutable Bound and full wrapper; only num_ctx changes, plus observation logging."""
import argparse,datetime as dt,fcntl,hashlib,json,os,re,time,platform
from pathlib import Path
from part2.cli import read_cases
from round_c.core import Trial,Tools,MODEL,DIGEST,request,memory,pressure,save,verify_source,validate
from round_c.report import render
import final_eval.runner as original
from final_eval.runner import ResourceMonitor,FullEvidenceTrial
from efficiency_corrective.feasibility import BASE,cursor,since,generate
P=Path('efficiency_corrective'); R=P/'runs';CTX=8192
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
def write_line(path,x):
    with path.open('a') as f:
        f.write(json.dumps(x,separators=(',',':'))+'\n');f.flush();os.fsync(f.fileno())
class AuditedBackend:
    def __init__(self,out):self.out=out;self.failure=False;self.calls=0
    def __call__(self,prompt,schema,remaining,configuration):
        if self.failure:raise RuntimeError('context audit halted this investigation')
        self.calls+=1;start=cursor();t=time.monotonic();result=None;error=None
        try:result=generate(prompt,schema,CTX,timeout=min(100,max(1,remaining)))
        except Exception as exc:error=repr(exc)
        logs=since(start)
        prompts=[tuple(map(int,m.groups())) for l in logs if (m:=re.search(r'n_ctx_slot = (\d+).*task.n_tokens = (\d+)',l))]
        # Actual runner token count includes the full prompt, and reserves max 150 output tokens.
        flags=[l for l in logs if 'truncating input prompt' in l or 'context shift' in l or re.search(r'truncated = [1-9]\d*',l) or 'out of memory' in l.lower() or 'OOM' in l]
        context_ok=not flags and len(prompts)==1 and prompts[0][0]==CTX and prompts[0][1]+BASE['num_predict']<=CTX
        if result is not None and prompts:
            # Runtime and API may differ by a few special tokens; a large gap is not acceptable.
            context_ok=context_ok and abs(prompts[0][1]-result.get('prompt_eval_count',-100))<=8
        audit=dict(call=self.calls,at=dt.datetime.now(dt.timezone.utc).isoformat(),prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),prompt_bytes=len(prompt.encode()),schema=schema,schema_bytes=len(json.dumps(schema).encode()),runtime_prompt_tokens=prompts[0][1] if len(prompts)==1 else None,slot_context=prompts[0][0] if len(prompts)==1 else None,headroom=CTX-prompts[0][1] if len(prompts)==1 else None,api_prompt_tokens=result.get('prompt_eval_count') if result else None,cached_tokens=result.get('prompt_eval_cached_count') if result else None,output_tokens=result.get('eval_count') if result else None,context_ok=context_ok,logs=logs,error=error,wall_s=time.monotonic()-t)
        write_line(self.out/'context_calls.jsonl',audit)
        if not context_ok:self.failure=True;raise RuntimeError('actual context verification failed')
        if error:raise RuntimeError(error[:120])
        return result
FILES=['trace.jsonl','assessment.json','metrics.json','context_calls.jsonl','resource_samples.json','evaluation_metadata.json','incident_report.md']
def validate_case(path,row,mode):
    marker=read(path/'done.json')
    assert set(marker['files'])==set(FILES)
    assert all(sha(path/f)==h for f,h in marker['files'].items())
    a=read(path/'assessment.json');m=read(path/'metrics.json');meta=read(path/'evaluation_metadata.json')
    e=list(map(json.loads,(path/'trace.jsonl').read_text().splitlines()))
    logs=list(map(json.loads,(path/'context_calls.jsonl').read_text().splitlines()))
    assert a['case_id']==row['case_id']==marker['case_id'] and marker['mode']==mode
    assert a['validation']==validate(e,a)==e[-1]['validation']
    assert e[0]['kind']=='start' and e[-1]['kind']=='finish'
    assert m['llm_calls']==sum(x['kind']=='llm' for x in e)
    assert meta['context']==CTX and any(x['digest']==DIGEST and x['context_length']==CTX for x in meta['residency']['models'])
    assert len(logs)>0 and all(x['context_ok'] for x in logs)==marker['all_context_ok']
    return marker
def one(tools,row,mode,out):
    # Trial constructor owns directory creation. A fully written case gets immutable done marker.
    backend=AuditedBackend(out)
    if mode=='full':
        # Inherited expanded() is the unmodified old full representation; its global llm
        # delegates to the same audited backend used for compact. Restore after case.
        tr=FullEvidenceTrial(tools,row,out);old=original.llm;original.llm=backend
    else:tr=Trial(tools,row,out,'bound',backend=backend)
    try:
        with ResourceMonitor() as mon:a,m=tr.run()
    finally:
        if mode=='full':original.llm=old
    save(out/'resource_samples.json',mon.records)
    save(out/'evaluation_metadata.json',dict(evidence_representation=mode,context=CTX,options=BASE,residency=request('/api/ps'),pressure=pressure()))
    render(out,a,m,False)
    # If no requests completed, keep status, record empty audit as abnormal rather than discard it.
    if not (out/'context_calls.jsonl').exists():(out/'context_calls.jsonl').touch()
    logs=list(map(json.loads,(out/'context_calls.jsonl').read_text().splitlines()))
    marker=dict(case_id=row['case_id'],mode=mode,status=a['status'],all_context_ok=bool(logs) and all(x['context_ok'] for x in logs),files={f:sha(out/f) for f in FILES})
    tmp=out/'done.tmp';save(tmp,marker);tmp.rename(out/'done.json')
    print(out.name,mode,a['status'],a['suspected_class'],round(m['wall_s'],2),'s',m['input_tokens'],'in','context',marker['all_context_ok'],'max prompt',max((x['runtime_prompt_tokens'] or 0 for x in logs),default=0),flush=True)
    return marker
def check_prior():
    for entry in read(Path('final_eval/evaluation_manifest.json')).items():
        path,h=entry
        assert sha(Path(path))==h,path
def main():
    p=argparse.ArgumentParser();p.add_argument('--resume',action='store_true');p.add_argument('--preflight-only',action='store_true');args=p.parse_args()
    R.mkdir(exist_ok=True)
    with (P/'run.lock').open('a') as lk:
        fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (R/'complete.json').exists():raise RuntimeError('already completed')
        check_prior();verify_source()
        # No final case data used in preflight, then select only after preflight passed.
        if (P/'blind.csv').exists():
            rows=read_cases(P/'blind.csv');sched=read(P/'schedule.json')
            assert len(rows)==len(sched)==24 and all(r['case_id']==s['case_id'] for r,s in zip(rows,sched))
            sel=read(P/'offline/selection.json')
            assert sha(P/'blind.csv')==sel['blind_sha256'] and sha(P/'schedule.json')==sel['schedule_sha256']
        else:rows=sched=[]
        stamp=dt.datetime.now().strftime('%Y%m%d-%H%M%S')
        seg=R/'segments'/stamp;seg.mkdir(parents=True)
        if not args.resume and list(R.glob('*/case-*/done.json')):raise RuntimeError('existing results; use --resume')
        start=time.monotonic();initial=memory();initial_pressure=pressure()
        with ResourceMonitor() as mon:
            tools=Tools();loaded=time.monotonic()
            warm=request('/api/generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':'15m','options':{'num_ctx':CTX}})
            ps=request('/api/ps')
        assert any(x['digest']==DIGEST and x['context_length']==CTX for x in ps['models'])
        save(seg/'startup.json',dict(initial=initial,initial_pressure=initial_pressure,tools_init_s=loaded-start,warmup_s=time.monotonic()-loaded,residency=ps,model=MODEL,digest=DIGEST,context=CTX,options=BASE,memory_after=memory(),pressure_after=pressure(),samples=mon.records,hardware=platform.platform()))
        try:
            demo=read_cases(Path('final_eval/demo.csv'))[0]
            for mode in ('compact','full'):
                mark=one(tools,demo,mode,seg/'warmup'/mode)
                if not mark['all_context_ok'] or mark['status']!='accepted':raise RuntimeError('warmup did not pass')
            save(seg/'warmup_pass.json',dict(passed=True,time=time.time(),memory=memory(),pressure=pressure()))
            print('BOTH WARMUPS PASSED. Actual server log inspection verified context and headroom.',flush=True)
            if args.preflight_only:return
            if not rows:raise RuntimeError('selection not prepared')
            done=0;preserved={}
            for row,s in zip(rows,sched):
                for mode in (s['first'],'full' if s['first']=='compact' else 'compact'):
                    out=R/mode/f"case-{s['index']:03d}"
                    if (out/'done.json').exists():
                        if not args.resume:raise RuntimeError('unexpected completed case')
                        mark=validate_case(out,row,mode);preserved[str(out)]=sha(out/'done.json')
                    else:
                        if out.exists():
                            if not args.resume:raise RuntimeError('unexpected partial case')
                            dest=seg/'interrupted'/mode/out.name;dest.parent.mkdir(parents=True,exist_ok=True);out.rename(dest)
                        mark=one(tools,row,mode,out)
                    done+=1
                    if not mark['all_context_ok']:
                        save(seg/'halt.json',dict(reason='context verification failed',case=row['case_id'],mode=mode,completed=done))
                        raise RuntimeError('context verification failed; preserve outputs and stop')
            assert all(sha(Path(p)/'done.json')==h for p,h in preserved.items())
            assert done==48
            save(R/'complete.json',dict(cases=24,investigations=48,context=CTX,segments=len(list((R/'segments').iterdir())),resumed=args.resume,prior_completed_preserved=len(preserved),last_segment_elapsed_s=time.monotonic()-start))
        finally:
            save(seg/'shutdown.json',dict(wall_s=time.monotonic()-start,memory=memory(),pressure=pressure(),residency=request('/api/ps')))
            request('/api/generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':0})
if __name__=='__main__':main()
