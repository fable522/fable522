import json, sys
sys.path.insert(0, '.')
from qmp.bench.bounds import upper_bound
from qmp.bench.families import FAMILIES
from qmp.bench.rng import world_key
mx = 0
for f in ['F01', 'F03', 'F04', 'F05', 'F06']:
    saved = json.load(open(f'results/eval/ub_{f}.json'))
    for i in range(0, 300, 37):
        u = upper_bound(FAMILIES[f], world_key(f, 'eval', i))['ub']
        mx = max(mx, abs(u - saved[i]['ub']))
print('max |UB_new - UB_saved| over sampled eval worlds:', mx)
