import sys, time
sys.path.insert(0, '.')
from qmp.bench.runner import run_one, REGISTRY
from qmp.bench.bounds import upper_bound
from qmp.bench.families import FAMILIES
from qmp.bench.rng import world_key
fams = sys.argv[1].split(',') if len(sys.argv) > 1 else ['F01']
n = int(sys.argv[2]) if len(sys.argv) > 2 else 2
names = [k for k in REGISTRY if not k.startswith('REF')]
for fam in fams:
    t0 = time.time()
    ubs = [upper_bound(FAMILIES[fam], world_key(fam, 'smoke', i))['ub'] for i in range(n)]
    print(f"{fam} UB mean {sum(ubs)/n:.2f} ({time.time()-t0:.2f}s)")
    for name in names:
        t0 = time.time(); sc = []; cpu = 0; dec = 0
        for i in range(n):
            r = run_one(name, None, fam, 'smoke', i)
            sc.append(r['score']); cpu += r['cpu']; dec += r['decisions']
        print(f"  {name:14s} score {sum(sc)/n:7.2f}  ratio {sum(sc)/sum(ubs):.3f}  cpu/run {cpu/n:.2f}s  dec/run {dec/n:.0f}")
