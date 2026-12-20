"""Audit actual runtime truncation using local log metadata; does not rerun models."""
import datetime as dt,json,re,statistics as st
from pathlib import Path
P=Path('final_eval');log=Path.home()/'.ollama/logs/server.log'
pat=re.compile(r'^time=(\S+) .*msg="truncating input prompt" limit=(\d+) prompt=(\d+) keep=(\d+) new=(\d+)')
warn=[]
for line in log.open(errors='replace'):
    match=pat.match(line)
    if match:
        when=dt.datetime.fromisoformat(match[1])
        if when.date()==dt.date(2026,12,19) and 14<=when.hour<=15:
            warn.append(dict(time=when.isoformat(),limit=int(match[2]),original_tokens=int(match[3]),kept_prefix=int(match[4]),new_tokens=int(match[5])))
matched=[]
for mode in ('compact','full'):
    for path in sorted((P/'runs'/mode).glob('case-*/trace.jsonl')):
        for e in map(json.loads,path.read_text().splitlines()):
            if e['kind']!='llm':continue
            end=dt.datetime.fromisoformat(e['timestamp'])
            begin=end-dt.timedelta(seconds=e['latency_s']+0.5)
            candidates=[w for w in warn if begin<=dt.datetime.fromisoformat(w['time'])<=end]
            if candidates:
                # One call at a time across the entire experiment; match time envelope and eval count.
                for w in candidates:matched.append(dict(mode=mode,case=path.parent.name,call_id=e['call_id'],prompt_eval_count=e['result']['prompt_eval_count'],**w))
summary={}
for mode in ['compact','full']:
    x=[m for m in matched if m['mode']==mode]
    summary[mode]={'matched_warning_count':len(x),'affected_cases':len(set(m['case'] for m in x)),'original_prompt_tokens_min':min((m['original_tokens'] for m in x),default=None),'original_prompt_tokens_max':max((m['original_tokens'] for m in x),default=None),'runtime_limits':sorted(set(m['limit'] for m in x)),'tokens_removed_total':sum(m['original_tokens']-m['new_tokens'] for m in x)}
out=dict(summary=summary,matched_warnings=matched,note='Runtime warnings matched to call time envelopes. Only evaluation-related metadata retained, no unrelated logs. Reported input tokens count the evaluated prompt after truncation, not the intended full prompt. Full comparator did not receive all intended evidence; therefore quality comparison is confounded by truncation. No remediation after final evaluation.')
with (P/'offline/context_audit.json').open('x') as f:json.dump(out,f,indent=2)
print(json.dumps(summary,indent=2))
