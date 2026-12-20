"""Deterministic SOC presentation of actual, validated investigation evidence.

No inference or tool calls. The original report module is retained verbatim.
"""
import json, math, hashlib, re
from pathlib import Path
from round_c.core import validate, relation, GUIDE, DIGEST
from round_c.report import escape, compile_pdf

LABEL={'benign':'Benign','bruteforce':'Brute force','ddos':'DDoS','dos':'DoS','probe':'Probe / scanning','web':'Web attack','insufficient':'Unresolved',None:'Unresolved'}
FEATURES={
'src_port':('Source port','port','Identifies the source transport endpoint; does not identify an attacker.'),
'dst_port':('Destination port','port','Identifies the destination transport endpoint; does not prove which service or activity occurred.'),
'duration':('Flow duration','s','Measures connection lifetime, not attack frequency.'),
'src_bytes':('Source bytes','B','Source-side payload volume; does not reveal payload content.'),
'dst_bytes':('Destination bytes','B','Destination-side payload volume; does not establish service availability.'),
'missed_bytes':('Missed bytes','B','Capture gaps may limit what can be observed.'),
'src_pkts':('Source packets','packets','Source-side packet count in this flow, not a cross-flow rate.'),
'dst_pkts':('Destination packets','packets','Destination-side packet count in this flow, not service-wide activity.'),
'src_ip_bytes':('Source IP bytes','B','Source-side IP traffic volume, including protocol overhead.'),
'dst_ip_bytes':('Destination IP bytes','B','Destination-side IP traffic volume, including protocol overhead.'),
'ip_proto':('IP protocol number','code','Identifies the IP protocol field, not attack intent.'),
'http_trans_depth':('HTTP transaction depth','count','HTTP transaction field; does not reveal request contents.'),
'files_total_bytes':('File total bytes','B','Recorded file size; does not establish file content or maliciousness.'),
'is_GET_mthd':('GET method flag','flag','Recorded GET indicator; does not establish an exploit.'),
'http_status_error':('HTTP error flag','flag','Recorded HTTP error indicator; does not identify an exploit.'),
'is_file_transfered':('File transfer flag','flag','Recorded transfer indicator; does not establish file content or intent.'),
'proto':('Transport protocol','category','Transport category, not application behavior or intent.'),
'service':('Service','category','Recorded service category; missing or unknown service limits interpretation.'),
'conn_state':('Connection state','category','Transport-state category; cannot establish login or application outcomes.')}
PRE=r"""\documentclass[10pt,letterpaper]{article}
\usepackage[letterpaper,top=.76in,bottom=.72in,left=.68in,right=.68in]{geometry}
\usepackage{booktabs,xcolor}
\definecolor{navy}{HTML}{19334F}
\definecolor{blue}{HTML}{315D80}
\definecolor{muted}{HTML}{526170}
\definecolor{pale}{HTML}{EDF3F7}
\definecolor{warm}{HTML}{9C5438}
\definecolor{line}{HTML}{CBD5DE}
\setlength{\parindent}{0pt}
\setlength{\parskip}{5pt}
\setlength{\tabcolsep}{4pt}
\renewcommand{\arraystretch}{1.16}
\raggedright
\sloppy
\makeatletter
\def\ps@soc{\def\@oddhead{\small\sffamily\color{navy}NETWORK SECURITY INVESTIGATION\hfill CASE REPORT}\def\@oddfoot{\small\sffamily\color{muted}LOCAL EVIDENCE-BASED ANALYSIS\hfill\thepage}\let\@evenhead\@oddhead\let\@evenfoot\@oddfoot}
\makeatother
\pagestyle{soc}
\newcommand{\sectiontitle}[1]{\par\vspace{5pt}{\sffamily\bfseries\large\color{navy}#1\par}\vspace{2pt}{\color{line}\hrule}\vspace{4pt}}
\newcommand{\subhead}[1]{\par\vspace{4pt}{\sffamily\bfseries\color{navy}#1\par}}
\newcommand{\banner}[1]{\par\noindent\colorbox{pale}{\parbox{\dimexpr\linewidth-2\fboxsep\relax}{\sffamily\color{navy}#1}}\par}
\begin{document}
"""
def e(x):return escape(str(x).replace(' | ',' / ').replace('–','-').replace('—','--').replace('…','...')).replace('/',r'/\allowbreak{}')
def n(x):
    if x is None:return 'Unavailable'
    return str(x) if not isinstance(x,float) else repr(x)
def dec(x):return 'Unavailable' if x is None else format(x,'.8g')
def signed(x):return 'Unavailable' if x is None else format(x,'+.7g')
def label(c):return LABEL.get(c,str(c).replace('_',' '))
def expanded(c):
    return {'ddos':'Distributed denial of service (DDoS)','dos':'Denial of service (DoS)'}.get(c,label(c))
def headline(x):return 'Unavailable' if x is None else (format(x,'.3f') if x==0 or abs(x)>=.001 else format(x,'.2g'))
def exact(x):
    if x is None:return 'Unavailable'
    if isinstance(x,float) and x.is_integer():return str(int(x))
    return n(x)
def exact_signed(x):return ('+' if x>=0 else '')+exact(x) if x is not None else 'Unavailable'
def observed(f,x):
    if f=='ip_proto':
        return {'1':'1 (ICMP)','6':'6 (TCP)','17':'17 (UDP)','58':'58 (ICMPv6)'}.get(exact(x),exact(x)+' (code)')
    if f=='proto':return str(x).upper()
    if f=='service' and x=='-':return '- (unrecorded)'
    return exact(x)
def protocol(x):
    return {'tcp':'Transmission Control Protocol (TCP)','udp':'User Datagram Protocol (UDP)','icmp':'Internet Control Message Protocol (ICMP)'}.get(str(x).lower(),str(x))
def compare_text(f,x):
    if f=='ip_proto':return 'Protocol identifier; no ordinal comparison'
    return x.split(' (benign')[0]
def executive_comparison(f,x):
    if f=='ip_proto':return 'protocol identifier, not an ordered measurement'
    return (compare_text(f,x).replace('within p05 to p95','within the central benign training range')
            .replace('above p95','above the benign training range')
            .replace('below p05','below the benign training range')
            .replace('matches benign mode','matches the most common benign category')
            .replace('differs from benign mode','differs from the most common benign category'))
def executive_value(f,x):
    if fmeta(f)[1]=='B':return exact(x)+' bytes'
    if fmeta(f)[1]=='s':return exact(x)+' seconds'
    if f=='http_status_error' and x in (0,1):return exact(x)+(' (error recorded)' if x else ' (no error flag)')
    return observed(f,x)
def memory_pressure(value):
    match=re.search(r'has (\d+) \(.*?with a page size of (\d+)\)',value)
    free=re.search(r'System-wide memory free percentage: (\d+)%',value)
    if match and free:return f'System memory: {int(match[1])/2**30:.2f} GiB; page size: {int(match[2])/1024:g} KiB; system-reported free percentage: {free[1]}%.'
    return 'System memory pressure after investigation: '+value.replace('\n','; ')

def short(i):return i.split('/',1)[-1]
def fmeta(f):return FEATURES.get(f,(f,'not specified','Recorded feature; interpret with other telemetry.'))
def reftext(r):
    if 'mode' in r:return 'Mode '+n(r['mode'])
    if 'p95' in r:return ' / '.join(exact(r[k]) for k in ('p05','median','p95'))
    return 'Unavailable'
def rel(o):
    if o['feature']=='ip_proto':return 'Code only'
    v=relation(o)
    return v.split(' (benign')[0].replace(' benign mode '+str(o['reference'].get('mode')), ' mode')
def direction(x):return 'raises' if x>0 else 'lowers' if x<0 else 'does not change'
def lines_table(rows, widths):
    return '\\begin{tabular}{@{}'+''.join('p{'+str(x)+'in}' for x in widths)+'@{}}\n\\toprule\n' + '\\\\\n\\midrule\n'.join([]) + (' & '.join(rows[0])+r'\\'+'\n\\midrule\n') + ''.join(' & '.join(r)+r'\\'+'\n' for r in rows[1:])+'\\bottomrule\n\\end{tabular}\\par\n'
def render(out,a,m,pdf=True):
    out=Path(out)
    events=[json.loads(s) for s in (out/'trace.jsonl').read_text().splitlines()]
    if validate(events,a)!=a['validation']:raise ValueError('Saved validation differs from actual trace')
    if not events or events[-1]['kind']!='finish' or events[-1]['status']!=a['status']:raise ValueError('Missing or inconsistent finish event')
    v=a['validation']; accepted=a['status']=='accepted' and v['valid']
    calls=[x for x in events if x['kind']=='tool']; llms=[x for x in events if x['kind']=='llm']
    byid={i:r for t in calls if t['status']=='ok' for i,r in t['records'].items()}
    obs={r['feature']:r for t in calls if t['tool']=='inspect' and t['status']=='ok' for r in t['records'].values()}
    att={(r['target'],r['feature']):(i,r) for t in calls if t['tool']=='explain' and t['status']=='ok' for i,r in t['records'].items()}
    d=a.get('detector')
    if d and byid.get(d['id'])!=d:raise ValueError('Detector record not found')
    cards=a.get('cards',[]) if accepted else []
    c=a.get('suspected_class') if accepted else None
    primary=cards[0]['target'] if cards else (d['prediction'] if d else None)
    # Additional displayed, non-selected attribution records must agree with their actual observations.
    for (target,f),(i,r) in att.items():
        if f not in obs or r['observed']!=obs[f]['value']:raise ValueError('Trace observation/attribution mismatch')
    audit={'trace_sha256':hashlib.sha256((out/'trace.jsonl').read_bytes()).hexdigest(),'assessment_validation':v,'displayed_detector':d,'observation_count':len(obs),'attribution_count':len(att),'selected_cards':cards}
    tex=[PRE]; md=['# Network security investigation',f"Case {a['case_id']} | Investigation {a['investigation_id']}"]
    def raw(s):tex.append(s+'\n')
    def p(s):raw(e(s)+r'\par');md.append(str(s))
    def h(s):raw(r'\sectiontitle{'+e(s)+'}');md.append('## '+s)
    def sub(s):raw(r'\subhead{'+e(s)+'}');md.append('### '+s)
    def banner(s):raw(r'\banner{'+e(s)+'}');md.append('**'+s+'**')
    def table(rows,widths,small=True):
        if small:raw(r'{\small')
        raw(lines_table([[e(x) for x in row] for row in rows],widths))
        if small:raw('}')
        md.extend([' | '.join(map(str,row)) for row in rows])
    def page():raw(r'\newpage')
    raw(r'{\sffamily\bfseries\Huge\color{navy} Incident investigation\par}')
    p('Single network flow  |  Local security triage')
    table([['Case ID','Investigation ID'],[a['case_id'],a['investigation_id']]],[3.3,3.3])
    status='Completed; incident unconfirmed' if accepted else 'Incomplete; no reliable assessment'
    if c=='insufficient':status='Completed; classification abstained'
    priority=a.get('severity','Unrated')
    banner(f'{expanded(c)}  |  {status}  |  {priority}')
    h('Executive assessment')
    sub('What happened')
    if accepted:
        if all(f in obs for f in ('proto','src_port','dst_port','duration','src_pkts','dst_pkts','src_bytes','dst_bytes','conn_state')):
            val=lambda f:exact(obs[f]['value'])
            p(f"One recorded {protocol(val('proto'))} flow from port {val('src_port')} to port {val('dst_port')} lasted {val('duration')} seconds. It carried {val('src_pkts')} source and {val('dst_pkts')} destination packets, with {val('src_bytes')} and {val('dst_bytes')} payload bytes, respectively. These are single-flow totals. [{short(obs['proto']['id']).split('/')[0]}]")
        if c=='insufficient':p('The investigation completed, but competing traffic hypotheses could not be resolved.')
        elif c=='benign':p('The agent provisionally classified the flow as benign-like, not as verified authorized activity.')
        else:p(f'The agent selected {expanded(c)} as the suspected traffic family.')
        sub('Why it was flagged' if c!='benign' else 'Why it was classified as benign')
        if cards:
            x=cards[0]['links'][0]; f=x['feature']
            p(f"Leading reviewed feature: {fmeta(f)[0].replace('HTTP','Hypertext Transfer Protocol (HTTP)')} = {executive_value(f,x['observed'])} ({executive_comparison(f,x['comparison'])}). It {direction(x['delta'])} the {label(primary)} model score by {headline(abs(x['delta']))} score units. {fmeta(f)[2]} [{short(x['observation_id'])}; {short(x['attribution_id'])}]")
        if a.get('override'):p('The agent provisionally departed from the detector leader after reviewing '+str(a['override_feature'])+'.')
        elif c!='insufficient':p('The agent retained the detector-leading family after reviewing alternatives.')
        sub('Why the incident remains unconfirmed')
        if cards:
            links=cards[0]['links']
            abnormal=[x for x in links if x['feature']!='ip_proto' and x['comparison'].startswith(('above','below','differs'))]
            if not abnormal:p('The selected observations do not show a reference-range departure or categorical mode difference that independently establishes suspicious behavior.')
            else:p('Reviewed reference differences: '+ '; '.join(f"{fmeta(x['feature'])[0]} {executive_comparison(x['feature'],x['comparison'])}" for x in abnormal)+'. These do not confirm an attack.')
        p(a['limitation']+' '+a['alternative'])
    else:
        p('The investigation did not produce an accepted assessment. Any detector output below is diagnostic only.')
        sub('Why it was flagged');p('No validated classification available.')
        sub('Why the incident remains unconfirmed');p(a.get('limitation','Unavailable'))
    sub('Recommended next action')
    p(a.get('recommendation','Review the trace.'))
    h('Intrusion detection')
    if d:
        p(f"Random Forest (RF) prediction: {label(d['prediction'])}. Runner-up: {label(d['runner_up'])}. Score margin: {headline(d['margin'])} ({d['margin']*100:.1f} percentage points). [{short(d['id'])}]")
        raw(r'{\small\begin{tabular}{@{}p{1.45in}p{3.55in}r@{}}\toprule Traffic family & Relative score (0--1) & Score\\\midrule')
        for k,s in sorted(d['scores'].items(),key=lambda x:-x[1]):
            if not math.isfinite(s) or not 0<=s<=1:raise ValueError('Invalid score for display')
            raw(e(label(k))+' & '+r'{\color{blue}\rule{'+f'{s*3.4:.6f}in'+r'}{8pt}} & '+e(headline(s))+r'\\')
            md.append(f'{label(k)}: {exact(s)}')
        raw(r'\bottomrule\end{tabular}}\par')
        p('Scores are rounded, uncalibrated outputs on a 0–1 scale, not attack probabilities or impact estimates. DoS = denial of service; DDoS = distributed DoS. Full precision is in the technical audit.')
    else:p('Detector output unavailable; no class score can be reported.')
    page()
    h('Traffic inspection and model explanation')
    p('TreeSHAP (SHapley Additive exPlanations) attributes the detector score to observed features; it does not prove the attack mechanism.')
    if primary and att:
        subset=[(f,i,r) for (k,f),(i,r) in att.items() if k==primary]
        base=subset[0][2]['base']; total=sum(r['delta'] for _,_,r in subset)
        final=d['scores'][primary] if d else None
        p(f'Explained class: {label(primary)}. Baseline: {dec(base)}; final RF score: {dec(final)}. Grouped attribution sum: {signed(total)}. Additivity residual: {signed(base+total-final) if final is not None else "Unavailable"}.')
        if cards: chosen=[(x['feature'],x['attribution_id'],att[(primary,x['feature'])][1]) for x in cards[0]['links']]
        else:chosen=sorted(subset,key=lambda x:-abs(x[2]['delta']))[:3]
        scale=max([abs(r['delta']) for _,_,r in chosen]+[1e-12])
        raw(r'{\small\begin{tabular}{@{}p{1.6in}p{1.3in}p{2.2in}r@{}}\toprule Feature & Observed & Opposes \quad \rule{.4pt}{8pt} \quad Supports & Signed SHAP\\\midrule')
        for f,i,r in chosen:
            x=r['delta']; w=abs(x)/scale*0.96
            bar=(r'\makebox[1in][r]{\color{warm}\rule{'+f'{w:.5f}in'+r'}{8pt}}' if x<0 else r'\makebox[1in]{}')+r'\textcolor{muted}{\rule{.4pt}{8pt}}'+(r'{\color{blue}\rule{'+f'{w:.5f}in'+r'}{8pt}}' if x>0 else '')
            raw(e(fmeta(f)[0])+' & '+e(observed(f,r['observed']))+' & '+bar+' & '+e(signed(x))+r'\\')
            md.append(f'{f}: {n(r["observed"])}; SHAP {signed(x)} [{short(i)}]')
        raw(r'\bottomrule\end{tabular}}\par')
        p('Signed contributions in score units; bars share a scale. Positive raises and negative lowers this class score. The full sum includes all grouped features, not only the chart.')
    else:p('Class-specific TreeSHAP unavailable; no attribution can be inferred.')
    sub('Observed flow register')
    p('Benign training reference: 5th percentile (p05) / median / 95th percentile (p95), or mode (most common category). Ranges are descriptive, not anomaly thresholds. Internet Protocol (IP) numbers identify protocols, not ordered quantities: 6 = TCP, 17 = UDP (User Datagram Protocol). Saved code percentiles are retained for reproducibility. HTTP = Hypertext Transfer Protocol.')
    rows=[['Feature [unit]','Observed','Benign reference','Relation','SHAP (full precision)']]
    raw_rows=[[e(x) for x in rows[0]]]
    for f,o in obs.items():
        r=att.get((primary,f)); meta=fmeta(f)
        row=[meta[0]+' / '+f+' ['+meta[1]+']',observed(f,o['value']),reftext(o['reference']),rel(o),exact_signed(r[1]['delta']) if r else 'Unavailable']
        rows.append(row)
        raw_rows.append([e(meta[0]) + r'\newline {\color{muted} '+e(f+' ['+meta[1]+']')+'}']+[e(x) for x in row[1:]])
    if obs:
        raw(r'{\footnotesize\renewcommand{\arraystretch}{1.0}')
        raw(lines_table(raw_rows,[1.5,.82,1.72,1.08,1.43]))
        raw('}')
        md.extend([' | '.join(row) for row in rows])
        p("Evidence IDs: " + ", ".join(sorted({short(o["id"]).split("/")[0] for o in obs.values()})) + " / raw feature name; " + (", ".join(sorted({short(i).split("/")[0] for i,r in att.values()})) or "unavailable") + " / class / raw feature name. SHAP refers to the explained class. Original inspected values and full IDs are retained in the trace and evidence index. Unrecognized categories retain the agent's sanitized representation.")
    else:p('No successful traffic inspection records.')
    page()
    h('Hypothesis comparison and security context')
    p('Each hypothesis shows its Random Forest score and selected supporting or opposing model contributions. Neither attribution nor a retrieved description independently proves an attack.')
    raw(r'{\small\setlength{\parskip}{3pt}')
    if not cards:p('No validated hypothesis cards were accepted. Do not assign a suspected family from partial evidence.')
    for idx,card in enumerate(cards):
        k=card['target']; title='Selected hypothesis' if idx==0 and c!='insufficient' else 'Detector hypothesis (unresolved)' if idx==0 else 'Alternative investigated'
        sub(f'{title}: {label(k)}')
        p(f"RF score {headline(card['score'])}; baseline {headline(card['base'])}. "+('Retained provisionally.' if idx==0 and c!='insufficient' else 'Not selected; cannot be ruled out.' if c!='insufficient' else 'Unresolved; no definitive family assigned.'))
        for x in card['links']:
            f=x['feature']
            p(f"{fmeta(f)[0]}: {observed(f,x['observed'])} {fmeta(f)[1]} ({compare_text(f,x['comparison'])}). SHAP {signed(x['delta'])}. {fmeta(f)[2]} [{short(x['observation_id'])}; {short(x['attribution_id'])}]")
        item=byid[card['knowledge_id']]
        p(f"Reference [{short(item['id'])}; {item['passage_id']}]: {item['title']}. {item['text']}")
        p('Limit: '+GUIDE[k][1]+' '+item['url'])
    raw('}')
    h('Final disposition and follow-up')
    p('Suspected family: '+label(c)+'. '+('Incident remains unconfirmed; '+priority+'.' if accepted else 'No accepted investigation; review failures.'))
    if accepted:
        p('Alternative explanation: '+a['alternative'])
        p('Missing information: '+a['limitation'])
        if a.get('uncertainty_flags'):p('Review flags: '+', '.join(a['uncertainty_flags'])+'.')
    p('Next step: '+a.get('recommendation','Review the trace.'))
    page()
    h('Execution and evidence traceability')
    p('The following records describe actual execution, not planned actions. A structurally valid incomplete run is not a completed assessment.')
    rows=[['Call / tool','Status','Records','Seconds']]
    rows.extend([[short(t['call_id'])+' / '+t['tool'],t['status'],str(len(t['records'])),f"{t['latency_s']:.3f}"] for t in calls])
    table(rows,[2.4,1.5,1.2,1.4])
    for t in calls:
        if t['status']!='ok':p('Tool error '+short(t['call_id'])+': '+str(t.get('error','Unavailable')))
    table([['Validation metric','Result'],['All four required tools','Yes' if v['all_tools'] else 'No'],['Evidence contract','Valid' if v['valid'] else 'Invalid'],['References resolved',f"{v['resolved']}/{v['references']}"],['Observation-to-attribution alignment',f"{v['aligned']}/{v['pairs']}"],['Correct class mapping',f"{v['targets']}/{v['pairs']}"],['Validation issues',', '.join(v['issues']) or 'None']],[3.65,2.9])
    if d:
        sub('Exact detector scores (uncalibrated)')
        table([['Traffic family','Stored score','Traffic family','Stored score']]+[[label(k),exact(d['scores'][k]),label(j),exact(d['scores'][j])] for k,j in zip(list(d['scores'])[:3],list(d['scores'])[3:])],[1.42,1.83,1.42,1.83])
    sub('Measured resources')
    def metric(k,unit='',digits=3):
        x=m.get(k)
        return ('Unavailable' if x is None else (f'{x:.{digits}f}' if isinstance(x,float) else str(x))+' '+unit).strip()
    table([['Metric','Measured result'],['Investigation wall time',metric('wall_s','s')],['Language model calls / input / output tokens',f"{m.get('llm_calls','Unavailable')} / {m.get('input_tokens','Unavailable')} / {m.get('output_tokens','Unavailable')}"],['Language model call elapsed time',f"{sum(t['latency_s'] for t in llms):.3f} s"],['Total tool execution time',metric('tool_time_s','s')],['Peak sampled Python resident memory (RSS)',metric('peak_harness_rss_mib','MiB',1)],['Minimum sampled available memory',metric('min_available_mib','MiB',1)],['Maximum sampled swap used',metric('max_swap_used_mib','MiB',1)],['Memory samples',metric('samples')]], [3.65,2.9])
    p('Time excludes report compilation and model startup. Resident set size (RSS) is Python process memory, not total Ollama allocation. Available memory is sampled; no energy measurement is inferred. MiB and GiB are binary memory units.')
    if m.get('memory_pressure_after'):p(memory_pressure(m['memory_pressure_after']))
    startup=out.parent/'startup.json'
    if startup.exists():
        st=json.loads(startup.read_text()); models=st.get('residency',{}).get('models',[])
        for q in models:
            allocation=f"{q['size']/2**30:.2f} GiB ({q['size']:,} bytes)" if isinstance(q.get('size'),(int,float)) else 'Unavailable'
            p(f"Runtime residency: {q.get('name')} | context {q.get('context_length','Unavailable')} tokens | reported allocation {allocation}.")
    sub('Reproducibility and artifact identifiers')
    p('Agent: frozen Bound Evidence; configuration '+str(a.get('configuration','Unavailable'))+'; model '+str(a.get('model',events[0].get('model','Unavailable')))+'.')
    if d:p('Detector: '+d['model_id']+' | SHA-256 '+d['sha256'][:16]+'… (full digest in JSON).')
    p('Model configured digest: '+DIGEST[:16]+'…; full identifier in frozen configuration. Evidence IDs in brackets are shortened by removing the investigation prefix '+a['investigation_id']+'/; exact IDs in report_evidence_index.json and trace.jsonl.')
    p('Companion files (same directory): assessment.json, metrics.json, trace.jsonl, report_evidence_index.json. All raw evidence, exact numerical precision and complete execution actions are preserved there.')
    raw(r'\end{document}')
    # Full evidence index is a transparent view of trace records; not a new assessment.
    index={'investigation_id':a['investigation_id'],'records':byid,'observations':obs,'original_inspection':{t['call_id']:t['details'].get('original',{}) for t in calls if t['tool']=='inspect' and t['status']=='ok'},'validation':v,'trace_sha256':audit['trace_sha256']}
    (out/'report_evidence_index.json').write_text(json.dumps(index,indent=2,ensure_ascii=False))
    (out/'report_render_audit.json').write_text(json.dumps(audit,indent=2))
    (out/'incident_report.md').write_text('\n\n'.join(md)+'\n')
    if pdf:
        path=out/'incident_report.tex';path.write_text(''.join(tex));compile_pdf(path)
        status=json.loads((out/'pdf_status.json').read_text())
        if not status['success']:raise RuntimeError('Report PDF compilation failed; see pdf_status.json')
