"""Run from the repository root. Only blind inputs and the loopback Ollama endpoint."""
import os,time,argparse,json,subprocess,re,shutil
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR',str(Path('round_c/cache/mpl').absolute()))
from part2.cli import read_cases
from .core import Trial,Tools,Monitor,MODEL,DIGEST,request,memory,pressure,save,verify_source
from .report import render
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['investigate','batch'])
    parser.add_argument('--cases',type=Path,required=True)
    parser.add_argument('--case-id')
    parser.add_argument('--configuration',choices=['bound','contrast'],default='bound')
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--pdf',action='store_true')
    parser.add_argument('--keep-model',action='store_true')
    parser.add_argument('--diagnostic-no-retrieval',action='store_true')
    a=parser.parse_args()
    if a.mode=='investigate' and not a.case_id:parser.error('provide --case-id')
    rows=read_cases(a.cases,a.case_id)
    if any(not re.fullmatch(r'flow-[a-f0-9]{24}',str(r['case_id'])) for r in rows):raise ValueError('Expected opaque flow identifiers')
    a.output.mkdir(parents=True,exist_ok=False)
    verify_source()
    init=memory();before=pressure();t=time.monotonic()
    with Monitor() as m:
        tools=Tools();loaded=time.monotonic()
        warm=request('/api/generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':'15m','options':{'num_ctx':4096}})
        ps=request('/api/ps')
    if not any(q['digest']==DIGEST and q['context_length']==4096 for q in ps['models']):raise RuntimeError('Ollama model/context mismatch')
    save(a.output/'startup.json',dict(initial=init,initial_pressure=before,tools_init_s=loaded-t,model_warmup_s=time.monotonic()-loaded,residency=ps,memory_after=memory(),pressure_after=pressure(),**m.summary()))
    try:
        for i,row in enumerate(rows,1):
            out=a.output/f'case-{i:03d}'
            trial=Trial(tools,row,out,a.configuration,fault='retrieve' if a.diagnostic_no_retrieval else None)
            ans,metrics=trial.run()
            render(out,ans,metrics,a.pdf or a.mode=='investigate')
            print(i,ans['status'],ans['validation']['valid'],round(metrics['wall_s'],2),'s',flush=True)
            if a.mode=='investigate':
                for e in trial.events:
                    if e['kind']=='tool':print(e['call_id'],e['tool'],e['arguments'],e['status'],len(e['records']),'records')
                print((out/'incident_report.md').read_text())
                if ans['status']!='accepted' or not (out/'incident_report.pdf').exists():raise RuntimeError('Review incomplete run or PDF status')
    finally:
        save(a.output/'shutdown.json',dict(wall_s=time.monotonic()-t,memory=memory(),pressure=pressure(),residency=request('/api/ps')))
        if not a.keep_model:request('/api/generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':0})
if __name__=='__main__':main()
