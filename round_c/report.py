import os,shutil,subprocess,json
from pathlib import Path
PREFACE=r"""\documentclass[10pt,letterpaper]{article}
\usepackage[margin=.78in]{geometry}
\usepackage{booktabs,xcolor}
\definecolor{ink}{HTML}{1B364E}
\definecolor{teal}{HTML}{006C65}
\setlength{\parindent}{0pt}
\setlength{\parskip}{4pt}
\raggedright
\newcommand{\heading}[1]{\par\vspace{3pt}{\sffamily\bfseries\large\color{teal}#1\par}\nopagebreak}
\newcommand{\titleline}[1]{{\sffamily\bfseries\LARGE\color{ink}#1\par}\vspace{2pt}{\color{teal}\hrule}\vspace{5pt}}
\begin{document}
"""
def escape(s):
    return ''.join({'\\':r'\textbackslash{}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}.get(c,'\\'+c if c in '#$%&_{}' else c) for c in s)
def compile_pdf(path):
    env=dict(os.environ)
    if Path('/tmp/ronit_rf_tex_cache').exists():env.setdefault('TECTONIC_CACHE_DIR','/tmp/ronit_rf_tex_cache')
    exe=shutil.which('tectonic') or str(Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/tectonic')
    try:
        p=subprocess.run([exe,'--only-cached','--outdir',str(path.parent),str(path)],capture_output=True,text=True,env=env,timeout=45)
        result={'success':p.returncode==0 and path.with_suffix('.pdf').exists(),'log':p.stdout+p.stderr}
    except Exception as e:result={'success':False,'error':str(e)}
    (path.parent/'pdf_status.json').write_text(json.dumps(result,indent=2))
def render(out,a,m,pdf):
    v=a['validation'];lines=['# Network flow investigation',f"Case {a['case_id']} | Run {a['investigation_id']}",f"Decision {a['decision']} | Family {a['suspected_class'] or 'unresolved'} | Severity {a.get('severity','unrated')}"]
    if a['status']=='accepted':
        d=a['detector'];refs=a['evidence']
        lines+=[a['incident_certainty'],f"Detector [{d['id']}] {d['model_id']}. Uncalibrated class scores follow.",', '.join(f'{c} {s:.5f}' for c,s in d['scores'].items())+'.']
        for j,c in enumerate(a['cards']):
            label=c['target'];item=refs[c['knowledge_id']]
            title='Leading evidence' if j==0 else 'Competing hypothesis'
            if a['suspected_class']=='insufficient':title='Unresolved hypothesis'
            lines+=['## '+title+' | '+label,f"RF score {c['score']:.6f} from baseline {c['base']:.6f}. Selected signed TreeSHAP contributions in score units follow. Positive values support this class and negative values oppose it."]
            for x in c['links']:
                lines.append(f"{x['feature']} = {x['observed']}, {x['comparison']}. Contribution {x['delta']:+.6f} [{x['observation_id']}, {x['attribution_id']}].")
            lines+=[f"Context [{item['id']}] {item['passage_id']} | {item['title']}. {item['text']}",item['url']]
        from .core import GUIDE
        lines+=['## Interpretation and response']
        if a['suspected_class']=='insufficient':lines+=['The agent could not resolve the competing hypotheses. No family is assigned.']
        else:
            c=a['cards'][0];x=c['links'][0]
            model_word='increases' if x['delta']>0 else 'decreases' if x['delta']<0 else 'does not change'
            lines+=[f"The agent selected {c['target']}. The observed {x['feature']} value of {x['observed']} {model_word} that RF score relative to its baseline ({x['delta']:+.6f}). The attribution is model behavior, not independent confirmation."]
            if a.get('override'):lines+=[f"The agent preferred the alternative after reviewing {a['override_feature']}. Treat this departure from the RF as a hypothesis requiring human review."]
            else:lines+=[f"The selected family has the largest RF score. The margin over {d['runner_up']} is {d['margin']:.6f}."]
        lines+=[a['limitation'],a['alternative'],a['recommendation']]
        if a['suspected_class']=='insufficient':lines+=['The first card is the detector hypothesis only.']
        if a['uncertainty_flags']:lines+=['Review flags include '+', '.join(a['uncertainty_flags'])+'.']
    else:lines+=[a['limitation'],a['recommendation']]
    lines+=['## Trace validation',f"All four tools completed {v['all_tools']}. Resolved {v['resolved']}/{v['references']} references. Aligned {v['aligned']}/{v['pairs']} observation links. See trace.jsonl.",f"Investigation {m['wall_s']:.2f} s, {m['input_tokens']} input and {m['output_tokens']} output tokens, peak sampled harness RSS {m['peak_harness_rss_mib']:.1f} MiB."]
    (out/'incident_report.md').write_text('\n\n'.join(lines)+'\n')
    if pdf:
        tex=PREFACE
        for s in lines:
            if s.startswith('# '):tex+=r'\titleline{'+escape(s[2:])+'}\n'
            elif s.startswith('## '):tex+=r'\heading{'+escape(s[3:])+'}\n'
            else:tex+=escape(s).replace('/',r'/\allowbreak{}')+r'\par'+'\n'
        path=out/'incident_report.tex';path.write_text(tex+r'\end{document}'+'\n');compile_pdf(path)
