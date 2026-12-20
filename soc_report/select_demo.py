"""Seeded blind validation draw, excluding previous agent cohorts and raw vectors."""
import csv, random, json, hashlib, argparse
from pathlib import Path
P=Path('soc_report')
parser=argparse.ArgumentParser();parser.add_argument('--second',action='store_true');args=parser.parse_args()
name='cli_check' if args.second else 'demo';seed=2026121909 if args.second else 2026121908
sources=['phase_a/results/validation_probe_blind.csv','part2/results/fresh_validation_blind.csv','round_c/blind.csv','round_c/development.csv','round_c/demo.csv','final_eval/blind.csv','final_eval/demo.csv','efficiency_corrective/blind.csv','artifacts/fixed_cases/blind_cases.csv']
if args.second:sources.append('soc_report/demo_blind.csv')
src=Path('part1_final/release/agent_inputs/validation_flows.csv')
with src.open() as f: fields=next(csv.reader(f))
def vector(row):return tuple(row.get(k,'') for k in fields if k!='case_id')
used=set(); vectors=set()
for p in sources:
    with open(p) as f:
        for r in csv.DictReader(f):
            used.add(r['case_id']);vectors.add(vector(r))
rng=random.Random(seed); n=0; chosen=None
with src.open() as f:
    for r in csv.DictReader(f):
        if r['case_id'] in used or vector(r) in vectors:continue
        n+=1
        if rng.randrange(n)==0:chosen=r
with (P/(name+'_blind.csv')).open('x') as f:
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerow(chosen)
(P/(name+'_selection.json')).write_text(json.dumps(dict(seed=seed,eligible=n,excluded_sources=sources,case_id=chosen['case_id'],blind_sha256=hashlib.sha256((P/(name+'_blind.csv')).read_bytes()).hexdigest(),note='Blinded validation draw; no evaluator labels or model scores used. Presentation demonstration only.'),indent=2))
print(chosen['case_id'])
