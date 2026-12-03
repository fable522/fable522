import sys
sys.path.insert(0, '.')
from collections import Counter
from qmp.bench.runner import run_one
fam, name = sys.argv[1], sys.argv[2]
for i in range(int(sys.argv[3])):
    r = run_one(name, None, fam, 'dev', i, trace=True)
    acts = [a for o, A in r['trace'] for a in A]
    print(i, round(r['score'], 2), 'spent', round(r['spent'], 2), 'end', r['end_t'], r['end_reason'],
          'models', dict(Counter(a[2] for a in acts if a[0] == 'work')), 'verif', dict(Counter(a[2] for a in acts if a[0] == 'verify')),
          'acc', sum(1 for a in acts if a[0] == 'accept'), 'rej', r['rejected'])
