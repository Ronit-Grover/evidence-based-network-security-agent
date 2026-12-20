"""Post-completion runtime sensitivity analysis; no architecture selection."""
from pathlib import Path
import json,statistics as st
P=Path('final_eval');d=json.loads((P/'offline/metrics.json').read_text())
a=d['rows']['compact'];b=d['rows']['full']
segments={}
for label,subset in [('original_matched',range(0,51)),('boundary_pair',range(51,52)),('resumed_matched',range(52,60))]:
    x=[a[i] for i in subset];y=[b[i] for i in subset]
    segments[label]={'n':len(x),'compact_median_s':st.median(r['wall_s'] for r in x),'full_median_s':st.median(r['wall_s'] for r in y),'median_paired_full_minus_compact_s':st.median(v['wall_s']-u['wall_s'] for u,v in zip(x,y)),'compact_input_tokens':sum(r['input_tokens'] for r in x),'full_input_tokens':sum(r['input_tokens'] for r in y),'compact_faster':sum(u['wall_s']<v['wall_s'] for u,v in zip(x,y))}
    print(label,segments[label])
with (P/'offline/segment_analysis.json').open('x') as f:json.dump(segments,f,indent=2)
