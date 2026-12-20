"""Single-command local investigation or blind batch. Evaluator is a separate process."""
import argparse,json,os,time,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('OMP_NUM_THREADS','1');os.environ.setdefault('OPENBLAS_NUM_THREADS','1');os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'part2/mplcache'))
from .agent import Tools,Monitor,request,pressure,memory,investigation,save,MODEL
import pandas as pd
def render(out,a,m,pdf=False):
    lines=['# Evidence-based network investigation','Case: '+a['case_id'],'Status: '+a['status'],'Assessment: '+str(a['decision']),'Suspected class: '+str(a['suspected_class']),'','## Observed facts and model evidence']
    d=a['detector']
    if d:lines+=['RF predicted: '+d['prediction'],'Uncalibrated scores: '+', '.join(f'{k} = {v:.6f}' for k,v in d['scores'].items())]
    for i,v in a['evidence'].items():
        if 'feature' in v and 'target' not in v:
            lines += [f'{i}: observed {v["feature"]} = {v["value"]}.']
            r=v.get('benign_training_reference',{})
            if r:lines += ['Training-only benign reference: '+', '.join(f'{key}={value}' for key,value in r.items())+'. Reference is descriptive, not a security threshold.']
        elif 'target' in v:lines += [f'{i}: for {v["target"]}, {v["feature"]} contributes {v["value"]:+.6f} RF score units ({v["direction"]}); not causal.']
        elif 'passage_id' in v:lines += [f'{i}: {v["title"]} — {v["text"]}','Source: '+v['url']]
    lines+=['','## Limitations',a['limitation']]
    if a['status']=='accepted':
        label=a['suspected_class']
        next_steps={'bruteforce':'Review authentication logs and repeated attempts; verify account outcomes before escalating.','probe':'Review neighboring connections and destination diversity before concluding scanning.','dos':'Check service availability and traffic rates before concluding a flood.','ddos':'Check source diversity, service availability and traffic rates before concluding distributed attack.','web':'Review application logs and allowed payload evidence for exploit indicators.','benign':'Continue routine monitoring; escalate only if corroborating anomalies appear.','insufficient':'Collect additional corroborating flow, authentication or service telemetry before classification.'}
        lines+=['','## Suggested follow-up (not executed)',next_steps[label]]
        if d:lines += [f'Alternative RF family: {d["runner_up"]}; score margin {d["margin"]:.6f}. This margin is not calibrated incident certainty.']
    lines+=['','## Execution',f'Completed tools: {", ".join(a["completed_tools"])}',f'Local latency: {m["wall_s"]:.2f} s; tokens: {m["input_tokens"]} in / {m["output_tokens"]} out; harness peak RSS: {m["peak_harness_rss_mib"]:.1f} MiB.','Full evidence and actual calls: trace.jsonl']
    (out/'incident_report.md').write_text('\n\n'.join(lines)+'\n')
    if not pdf:return
    tr={'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}','—':'--'}
    esc=lambda s:''.join(tr.get(c,c) for c in s)
    tex=r'\documentclass[10pt,letterpaper]{article}'+ '\n'+r'\usepackage[margin=1in]{geometry}'+ '\n'+r'\setlength{\emergencystretch}{4em}'+ '\n'+r'\begin{document}'+ '\n'+r'{\sffamily\LARGE\bfseries Evidence-based network investigation\par}\medskip'+ '\n'
    for line in lines[1:]:
        if not line:continue
        if line.startswith('## '):tex+=r'{\sffamily\large\bfseries '+esc(line[3:])+r'\par}\medskip'+'\n'
        elif line.startswith('Source: '):tex+=r'\noindent Source: '+esc(line[8:])+r'\par'+'\n'
        else:tex+=r'\noindent '+esc(line)+r'\par\medskip'+'\n'
    tex+=r'\end{document}'+'\n';(out/'incident_report.tex').write_text(tex)
    tectonic=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/tectonic'
    import shutil
    cmd=shutil.which('tectonic') or (str(tectonic) if tectonic.exists() else None)
    result={'pdf_generated':False}
    if cmd:
        env=os.environ.copy()
        if Path('/tmp/ronit_rf_tex_cache').exists():env['TECTONIC_CACHE_DIR']='/tmp/ronit_rf_tex_cache'
        try:
            p=subprocess.run([cmd,'--only-cached','--outdir',str(out),str(out/'incident_report.tex')],capture_output=True,text=True,timeout=45,env=env)
            result={'pdf_generated':p.returncode==0 and (out/'incident_report.pdf').exists(),'returncode':p.returncode,'log':(p.stdout+p.stderr)[-2000:]}
        except Exception as e:result['error']=str(e)
    else:result['error']='Tectonic not installed'
    save(out/'pdf_status.json',result)
def read_cases(path,caseid=None):
    data=pd.read_csv(path); c=json.loads((ROOT/'part1_final/release/agent_inputs/detector_contract.json').read_text())
    if list(data.columns)!=c['required_columns'] or data.case_id.duplicated().any():raise ValueError('Input must match exact blind-flow schema, with unique IDs; labels forbidden')
    if caseid is not None:data=data[data.case_id==caseid]
    if not len(data):raise ValueError('No matching case')
    return data.to_dict('records')
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['investigate','batch']);p.add_argument('--cases',required=True,type=Path);p.add_argument('--case-id');p.add_argument('--output',required=True,type=Path);p.add_argument('--configuration',choices=['compact','full'],default='compact');p.add_argument('--pdf',action='store_true');p.add_argument('--keep-model',action='store_true')
    a=p.parse_args()
    if a.mode=='investigate' and not a.case_id:p.error('--case-id required for single investigation')
    rows=read_cases(a.cases,a.case_id);a.output.mkdir(parents=True,exist_ok=False)
    start=time.monotonic();initial=memory();initial_pressure=pressure()
    with Monitor() as init:
        t=time.monotonic();tools=Tools();tool_load=time.monotonic()-t
        before=memory();t=time.monotonic()
        warm=request('/api/generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':'15m','options':{'num_ctx':4096}},timeout=100)
        model_load=time.monotonic()-t
    residency=request('/api/ps')
    if memory()['available_mib']<300:print('Warning: low system memory headroom; close memory-heavy applications for future runs.',file=sys.stderr,flush=True)
    save(a.output/'startup.json',dict(initial=initial,initial_pressure=initial_pressure,tools_init_s=tool_load,before_model_load=before,model_warmup_s=model_load,memory_after=memory(),pressure_after=pressure(),residency=residency,model_response=warm,shap_version=tools.shap_version,**init.summary()))
    try:
        for i,row in enumerate(rows,1):
            # Directory path derived from sequential index, never case data.
            out=a.output/f'case-{i:03d}'
            result,metrics=investigation(tools,row,out,configuration=a.configuration)
            render(out,result,metrics,a.pdf or a.mode=='investigate')
            print(i,result['case_id'],result['status'],result['suspected_class'],'RF',result['detector']['prediction'] if result['detector'] else None,'tools',result['all_tools'],'sec',round(metrics['wall_s'],1),flush=True)
    finally:
        save(a.output/'shutdown.json',{'wall_s':time.monotonic()-start,'memory':memory(),'pressure':pressure(),'residency':request('/api/ps')})
        if not a.keep_model:request('/api/generate',{'model':MODEL,'prompt':'','stream':False,'keep_alive':0})
if __name__=='__main__':main()
