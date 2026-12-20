import json
from pathlib import Path
p=Path(__file__).resolve().parent
m=json.loads((p/'release/evidence/metrics.json').read_text())
labels=m['test']['confusion_labels']
nice=['Benign','Brute force','DDoS','DoS','Probe','Web']
def row(items): return ' & '.join(map(str,items)) + r' \\'+'\n'
def table_header(cols,head):return '\\begin{tabular}{'+cols+'}\n\\toprule\n'+row(head)+'\\midrule\n'
def conclude():return '\\bottomrule\n\\end{tabular}\n'
for key in ('validation','test'):
    o=m[key]
    s=table_header('lrrrr',['Class','Precision','Recall','F1','Support'])
    for label,n in zip(labels,nice):
        d=o['per_class'][label]
        s+=row([n]+[f"{d[k]:.4f}" for k in ('precision','recall','f1-score')]+[f"{int(d['support']):,}"])
    s+=row(['Macro avg.']+[f"{o[k]:.4f}" for k in ('macro_precision','macro_recall','macro_f1')]+[f"{o['rows']:,}"])+conclude()
    (p/f'{key}_class.tex').write_text(s)
    s=table_header('lrrrrrr',['Actual / Pred.','Benign','Brute','DDoS','DoS','Probe','Web'])
    for n,v in zip(nice,o['confusion_matrix']):s+=row([n]+[f"{x:,}" for x in v])
    (p/f'{key}_matrix.tex').write_text(s+conclude())
