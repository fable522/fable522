import json, sys
d = json.load(open('results/validation/tiny_exact.json'))
pols = [k for k in next(iter(d.values())) if k not in ('OPT','ref','UB') and not k.endswith('_paths')]
mx = {p: 0.0 for p in ('REF_FIFO','REF_PROBEFIRST') if p in pols}
viol = []
for w, r in d.items():
    for p in mx:
        mx[p] = max(mx[p], abs(r[p] - r['ref'][p]))
    if r['UB'] < r['OPT'] - 1e-9: viol.append((w, 'UB<OPT', r['UB'], r['OPT']))
    for p in pols:
        if r[p] > r['OPT'] + 1e-9: viol.append((w, p + '>OPT', r[p], r['OPT']))
print('max |sim - independent solver|:', mx)
print('violations:', viol[:10], len(viol))
import statistics as st
print('mean OPT', st.mean(r['OPT'] for r in d.values()), 'mean UB', st.mean(r['UB'] for r in d.values()),
      'UB/OPT (ratio of means)', sum(r['UB'] for r in d.values())/sum(r['OPT'] for r in d.values()))
for p in pols:
    print(f"{p:14s} mean {st.mean(r[p] for r in d.values()):.4f}  frac of OPT {sum(r[p] for r in d.values())/sum(r['OPT'] for r in d.values()):.3f}")
