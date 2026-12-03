"""Development comparison on DEV seeds (stream 'dev'): never the tuning or evaluation streams."""
import sys, time, json
sys.path.insert(0, '.')
import numpy as np
from qmp.bench.runner import run_many, REGISTRY
from qmp.bench.bounds import upper_bound
from qmp.bench.families import FAMILIES
from qmp.bench.rng import world_key
fams = sys.argv[1].split(',')
n = int(sys.argv[2])
names = sys.argv[3].split(',') if len(sys.argv) > 3 else [k for k in REGISTRY if not k.startswith('REF')]
for fam in fams:
    t0 = time.time()
    ub = np.array([upper_bound(FAMILIES[fam], world_key(fam, 'dev', i))['ub'] for i in range(n)])
    jobs = [(nm, None, fam, 'dev', list(range(n)), b'', False, None) for nm in names]
    res = run_many(jobs, procs=2)
    print(f"{fam}: UB mean {ub.mean():.2f}  [{time.time()-t0:.0f}s]")
    rows = []
    for nm in names:
        rs = sorted([r for r in res if r['policy'] == nm], key=lambda r: r['index'])
        sc = np.array([r['score'] for r in rs])
        rows.append((sc.mean() / ub.mean(), nm, sc.mean(), np.mean([r['n_invalid'] for r in rs]), np.mean([r['cpu'] for r in rs]),
                     np.mean([r['jack_capt'] for r in rs]), np.mean([r['jack_avail'] > 0 for r in rs]), sc.std() / np.sqrt(n)))
    for ratio, nm, m, inv, cpu, jc, ja, se in sorted(rows, reverse=True):
        print(f"   {nm:14s} ratio {ratio:6.3f}  score {m:7.2f} ±{se:5.2f}  invalid {inv:4.2f}  jack {jc:4.2f}/{ja:4.2f}  cpu {cpu:5.2f}s")
