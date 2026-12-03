import sys, json
sys.path.insert(0, '.')
import numpy as np
from qmp.bench.runner import run_many
from qmp.bench.bounds import upper_bound
from qmp.bench.families import FAMILIES
from qmp.bench.rng import world_key
fams = sys.argv[1].split(','); n = int(sys.argv[2])
variants = {'all': {}, 'nofill': {'fill': False}, 'nodefer': {'defer': False}, 'nocommit': {'commit': False},
            'old': {'fill': False, 'defer': False, 'commit': False}, 'commit_only': {'fill': False, 'defer': False}}
for f in fams:
    ub = np.mean([upper_bound(FAMILIES[f], world_key(f, 'dev', i))['ub'] for i in range(n)])
    jobs = [('LIX', v, f, 'dev', list(range(n)), b'', False, None) for v in variants.values()]
    res = run_many(jobs, procs=2)
    line = f"{f}:"
    for k, v in variants.items():
        pk = json.dumps(v, sort_keys=True)
        sc = [r['score'] for r in res if r['params'] == pk]
        line += f"  {k} {np.mean(sc)/ub:.3f}"
    print(line, flush=True)
