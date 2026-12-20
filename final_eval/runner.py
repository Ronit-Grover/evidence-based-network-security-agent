"""Paired local evaluation. No evaluator-only reads. Same frozen Trial.work in both modes."""
import argparse,json,time,hashlib,subprocess,platform,threading,os
from pathlib import Path
from part2.cli import read_cases
from round_c.core import Trial,Tools,Monitor,CLASSES,MODEL,DIGEST,request,memory,pressure,save,verify_source,llm,dump
from round_c.report import render
import psutil
P=Path('final_eval')
class FullEvidenceTrial(Trial):
    def __init__(self,tools,row,out):
        super().__init__(tools,row,out,'bound',backend=self.expanded)
    def expanded(self,prompt,schema,remaining,configuration):
        # Append every already-returned, permitted observation and class-specific
        # raw-feature contribution. Keep task, options, policy, original compact
        # representation, generation controls, action schema and work unchanged.
        # Tabular arrays preserve facts without repeating field names or scope IDs.
        prefix,user=prompt.split('<|im_start|>user\n',1)
        raw,suffix=user.split('<|im_end|>',1)
        body=json.loads(raw);extra={}
        if self.obs:
            extra['observation_columns']=['feature','value','benign_reference','observation_id']
            extra['observations']=[[k,v['value'],v['reference'],v['id']] for k,v in self.obs.items()]
        if self.d:extra['detector']=self.d
        if self.sh:
            extra['SHAP_class_order']=CLASSES
            extra['SHAP_baselines']=[self.sh['baseline'][c] for c in CLASSES]
            extra['grouped_SHAP_columns']=['feature',*CLASSES]
            extra['grouped_SHAP']=[[k,*[v[c] for c in CLASSES]] for k,v in self.sh['grouped'].items()]
            extra['SHAP_reference_rule']='Use verified class and raw feature evidence IDs in trace; signed contributions in RF score units.'
        if self.knowledge:extra['retrieved_passages']=list(self.knowledge.values())
        if extra:body['full_returned_evidence']=extra
        full=prefix+'<|im_start|>user\n'+dump(body)+'<|im_end|>'+suffix
        size=len(full.encode())
        self.event('representation',mode='full',llm_call_id=self.i+'/L'+str(self.llms),actual_prompt=full,prompt_bytes=size,sha256=hashlib.sha256(full.encode()).hexdigest(),schema=schema)
        # Same 4096 context and token cap. A conservative 11k-byte bound for
        # structured ASCII flow data, plus actual API counters and guard.
        if size>11000 or self.ins+self.outs+size+150>20000:raise RuntimeError('expanded context reserve')
        result=llm(full,schema,remaining,configuration)
        return result

class ResourceMonitor:
    """Actual samples. Runner RSS is separate, not added to harness/system memory."""
    def __enter__(self):
        self.records=[];self.stop=threading.Event();self.start=time.monotonic()
        def worker():
            processes=[];process_query_available=True
            while not self.stop.is_set():
                if process_query_available and (not processes or len(self.records)%8==0):
                    processes=[]
                    try:
                        for p in psutil.process_iter(['name','cmdline']):
                            try:
                                cmd=' '.join(p.info['cmdline'] or [])
                                if p.info['name']=='ollama' and ('runner' in cmd or 'serve' in cmd):processes.append(p)
                            except (psutil.NoSuchProcess,psutil.AccessDenied,PermissionError):pass
                    except (OSError,psutil.AccessDenied):
                        process_query_available=False
                rss={}
                for p in processes:
                    try:rss[str(p.pid)]=round(p.memory_info().rss/2**20,1)
                    except (psutil.NoSuchProcess,psutil.AccessDenied):pass
                self.records.append(dict(seconds=time.monotonic()-self.start,**memory(),ollama_process_rss_mib=rss if process_query_available else None))
                self.stop.wait(.25)
        self.t=threading.Thread(target=worker,daemon=True);self.t.start();return self
    def __exit__(self,*a): self.stop.set();self.t.join()

def one(tools,row,mode,out):
    tr=Trial(tools,row,out,'bound') if mode=='compact' else FullEvidenceTrial(tools,row,out)
    with ResourceMonitor() as mon:a,m=tr.run()
    save(out/'resource_samples.json',mon.records)
    save(out/'evaluation_metadata.json',dict(evidence_representation=mode,prompt_policy='frozen bound',residency=request('/api/ps')))
    render(out,a,m,False)
    print(out.name,mode,a['status'],a['suspected_class'],round(m['wall_s'],2),'s',m['input_tokens'],'in',flush=True)
    return a,m
def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=P/'runs');args=p.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=False)
    verify_source()
    rows=read_cases(P/'blind.csv');schedule=json.loads((P/'schedule.json').read_text());demo=read_cases(P/'demo.csv')[0]
    assert len(rows)==len(schedule)==60
    assert all(row['case_id']==s['case_id'] for row,s in zip(rows,schedule))
    startup=time.monotonic();initial=memory();initial_pressure=pressure()
    with ResourceMonitor() as mon:
        tools=Tools();loaded=time.monotonic()
        warm=request('/api/generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':'15m','options':{'num_ctx':4096}})
        ps=request('/api/ps')
    assert any(x['digest']==DIGEST and x['context_length']==4096 for x in ps['models'])
    save(out/'startup.json',dict(initial=initial,pressure_initial=initial_pressure,tools_init_s=loaded-startup,warmup_s=time.monotonic()-loaded,model=MODEL,residency=ps,warm_response=warm,memory_after=memory(),pressure_after=pressure(),hardware=platform.platform(),samples=mon.records))
    try:
        for mode in ('compact','full'):
            a,m=one(tools,demo,mode,out/'warmup'/mode)
            print('WARMUP',mode,a['status'],flush=True)
        # A feasibility guard only on the excluded warm-up: if an expanded
        # representation exceeds the window, stop before any final case.
        prompts=[json.loads(l) for l in (out/'warmup/full/trace.jsonl').read_text().splitlines()]
        for e in prompts:
            if e['kind']=='llm' and e.get('result',{}).get('prompt_eval_count',0)>3946:raise RuntimeError('warmup full context too long')
        if any(e['kind']=='llm' and e.get('error') and 'context reserve' in e['error'] for e in prompts):raise RuntimeError('warmup full context guard')
        save(out/'warmup_complete.json',dict(status='complete',time=time.time()))
        for row,s in zip(rows,schedule):
            modes=[s['first'],'full' if s['first']=='compact' else 'compact']
            for mode in modes:one(tools,row,mode,out/mode/f"case-{s['index']:03d}")
        save(out/'complete.json',dict(cases=60,investigations=120,elapsed_s=time.monotonic()-startup))
    finally:
        save(out/'shutdown.json',dict(wall_s=time.monotonic()-startup,pressure=pressure(),memory=memory(),residency=request('/api/ps')))
        request('/api/generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':0})
if __name__=='__main__':main()
