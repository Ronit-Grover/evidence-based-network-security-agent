"""Excluded warmup prompt only; direct Ollama server-log verification."""
import json,time,sys,re
from pathlib import Path
from final_eval.runner import ResourceMonitor
from round_c.core import MODEL,DIGEST,request,save,memory,pressure
P=Path('efficiency_corrective');LOG=Path.home()/'.ollama/logs/server.log'
BASE={'num_predict':150,'temperature':0,'top_k':20,'top_p':.8,'repeat_penalty':1,'seed':73,'stop':['<|im_end|>','<|im_start|>']}
def cursor():
    st=LOG.stat();return st.st_ino,st.st_size
def since(cur):
    inode,start=cur
    with LOG.open('rb') as f:
        assert LOG.stat().st_ino==inode and LOG.stat().st_size>=start,'Ollama log rotated'
        f.seek(start);lines=f.read().decode(errors='replace').splitlines()
    return [l for l in lines if 'truncating input prompt' in l or 'new prompt, n_ctx_slot' in l or 'llama_context: n_ctx ' in l or 'llama_context: n_ctx_seq ' in l or 'initializing, n_slots' in l or 'context shift' in l or 'truncated =' in l or 'OOM' in l or 'out of memory' in l.lower()]
def generate(prompt,schema,ctx,timeout=100):
    body={'model':MODEL,'prompt':prompt,'raw':True,'format':schema,'stream':False,'keep_alive':'15m','options':{**BASE,'num_ctx':ctx}}
    return request('/api/generate',body,timeout=timeout)
def main():
    ctx=int(sys.argv[1]);out=P/f'probe-{ctx}.json';assert not out.exists()
    es=[json.loads(l) for l in Path('final_eval/runs/warmup/full/trace.jsonl').read_text().splitlines()]
    full=max((e for e in es if e['kind']=='representation'),key=lambda e:e['prompt_bytes'])
    print('Probing context',ctx,'on excluded warmup full prompt',full['prompt_bytes'],'bytes',flush=True)
    pre=memory();pre_pressure=pressure();start=cursor();t=time.monotonic();res=None;err=None
    try:
        with ResourceMonitor() as mon:
            res=generate(full['actual_prompt'],full['schema'],ctx,timeout=150)
            ps=request('/api/ps')
        assert any(x['digest']==DIGEST and x['context_length']==ctx for x in ps['models'])
    except Exception as e:err=repr(e);ps=request('/api/ps')
    logs=since(start);trunc=[x for x in logs if 'truncating input prompt' in x]
    d=dict(ctx=ctx,pre=pre,pre_pressure=pre_pressure,after=memory(),after_pressure=pressure(),residency=ps,prompt_bytes=full['prompt_bytes'],response=res,error=err,wall_s=time.monotonic()-t,logs=logs,truncation=trunc,samples=mon.records)
    save(out,d)
    print('ctx',ctx,'truncated',len(trunc),'response tokens',res.get('prompt_eval_count') if res else None,'available',d['after']['available_mib'],'pressure',d['after_pressure'],'error',err,flush=True)
    print('\n'.join(logs[-8:]),flush=True)
    request('/api/generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':0})
if __name__=='__main__':main()
