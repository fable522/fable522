import sys
sys.path.insert(0, '.')
from qmp.bench.runner import run_one
fam, name, i = sys.argv[1], sys.argv[2], int(sys.argv[3])
r = run_one(name, None, fam, 'smoke', i, trace=True)
keys = ['score','value','n_valid_claims','n_invalid','spent','ctrl_spent','work','probe','verify','timeout','rejected','decisions','end_t','end_reason','jack_capt','jack_avail']
print({k: (round(r[k],2) if isinstance(r[k], float) else r[k]) for k in keys})
from collections import Counter
c = Counter(a[0] for o, acts in r['trace'] for a in acts)
print(c)
rej = Counter(e[2] for o, acts in r['trace'] for e in o['events'] if e[0]=='rejected')
print('rejections', rej)
