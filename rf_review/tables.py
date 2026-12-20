"""Build the LaTeX tables from the recorded confusion matrices and measurements."""
from .models import *
def make():
    df=pd.read_csv(OUT/'comparison.csv')
    out=[]
    def write(file):
        (ROOT/file).write_text('\n'.join(out)+'\n')
        out.clear()
    def line(items):out.append(' & '.join(items)+r' \\')
    def header(labels):
        out.append(r'\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l'+'r'*(len(labels)-1)+r'@{}}\toprule')
        line(labels)
        out.append(r'\midrule')
    def end():out.append(r'\bottomrule\end{tabular*}\par')
    def vals(q):
        return [f'{100*q.accuracy:.2f}',f'{q.macro_f1:.4f}',f'{q.benign_f1:.4f}',f'{q.bruteforce_f1:.4f}',f'{100*q.benign_fpr:.2f}']
    def names(n):return n.replace('_',r'\_')
    head=['RF','Acc. \\%','Macro F1','Benign F1','BF F1','FPR \\%']
    header(head)
    for k in ['original','current','locked']:
        for part in ['validation','test']:
            q=df[(df.model==k)&(df.partition==part)].iloc[0]
            line([k.title()+' / '+part]+vals(q))
        if k!='locked':out.append(r'\addlinespace')
    end();write('main.tex')
    header(head+['Fit s','Val. s','MiB'])
    for q in df[(df.study=='review')&(df.partition=='validation')&(df.model!='locked')].itertuples():
        line([names(q.model)]+vals(q)+[f'{q.fit_s:.2f}',f'{q.inference_s:.3f}',f'{q.worker_peak_mib:.0f}'])
    end();write('experiments.tex')
    header(['Benign / BF']+head[1:]+['Half A','Half B'])
    for q,r in zip(df[df.study=='decision'].itertuples(),read('decisions.json')):
        line([' / '.join(map(str,r['scale']))]+vals(q)+[f"{a['macro_f1']:.4f}" for a in r['halves']])
    end();write('thresholds.tex')
    header(head)
    for q in df[(df.study.isin(['early','prior']))&(df.partition=='validation')].itertuples():
        line([names(q.model)]+vals(q))
    end();write('earlier.tex')
    for key,q in [('Validation',read('lock.json')['validation']),('Test',read('test.json'))]:
        header(['Class','Precision','Recall','F1','Support'])
        for c,m in q['per_class'].items():
            line([c]+[f'{m[k]:.4f}' for k in ['precision','recall','f1']]+[f"{m['support']:,}"])
        line(['Macro']+[f'{q[k]:.4f}' for k in ['macro_precision','macro_recall','macro_f1']]+[f"{sum(sum(row) for row in q['confusion_matrix']):,}"])
        end()
        out.append(r'\vspace{5pt}')
        header(['True / Predicted','Benign','BF','DDoS','DoS','Probe','Web'])
        for i,c in enumerate(CLASSES):
            line([c]+[r'\textbf{'+f'{n:,}'+'}' if i==j else f'{n:,}' for j,n in enumerate(q['confusion_matrix'][i])])
        end()
        write(key+'.tex')
if __name__=='__main__':make()
