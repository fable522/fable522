import sys
sys.path.insert(0, '.')
from qmp.bench.runner import run_one
from qmp.bench import lix
fam, name, i = sys.argv[1], sys.argv[2], int(sys.argv[3])
orig = lix.LIX.shadow
log = []
def shadow(self, active, qm):
    r = orig(self, active, qm)
    log.append((self.s.t, round(self.s.budget_left, 2), len(active), r))
    return r
lix.LIX.shadow = shadow
r = run_one(name, None, fam, 'dev', i, trace=True)
print({k: (round(r[k], 2) if isinstance(r[k], float) else r[k]) for k in ['score','value','n_valid_claims','n_invalid','spent','work','probe','verify','timeout','end_t','end_reason']})
for x in log[::max(1, len(log)//12)]: print('  t,budget,active,(lam,mu)=', x)
from collections import Counter
print(Counter(a[0] for o, acts in r['trace'] for a in acts))
vs = Counter((a[2]) for o, acts in r['trace'] for a in acts if a[0]=='verify'); print('verifiers used', vs)
