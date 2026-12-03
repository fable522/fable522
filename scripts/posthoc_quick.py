import sys, json
sys.path.insert(0, '.')
import numpy as np
from qmp.bench.runner import run_many
fam = json.load(open(sys.argv[1])) if sys.argv[1].endswith('.json') else sys.argv[1]
n = int(sys.argv[2]); stream = sys.argv[3]
names = sys.argv[4].split(',')
res = run_many([(nm, json.load(open('results/tuning/tuned.json'))['tuned'].get(nm, json.load(open('results/tuning/tuned.json'))['tuned']['LIX']), fam, stream, list(range(n)), b'', False, None) for nm in names], procs=2)
for nm in names:
    rs = [r for r in res if r['policy'] == nm]
    sc = np.array([r['score'] for r in rs])
    print(f"{nm:12s} mean {sc.mean():8.2f} ± {sc.std()/np.sqrt(n):5.2f}  invalid {np.mean([r['n_invalid'] for r in rs]):5.2f}  verify {np.mean([r['verify'] for r in rs]):5.1f}")
