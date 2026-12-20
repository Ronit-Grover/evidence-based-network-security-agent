import csv
from pathlib import Path
used=set()
for p in ['phase_a/results/validation_probe_blind.csv','part2/results/fresh_validation_blind.csv','round_c/blind.csv']:
    with open(p) as f:used.update(r['case_id'] for r in csv.DictReader(f))
with open('part1_final/release/agent_inputs/validation_flows.csv') as f:
    stream=csv.reader(f);header=next(stream);row=next(x for x in stream if x[0] not in used)
with open('round_c/demo.csv','x') as f:csv.writer(f).writerows([header,row])
print(row[0])
