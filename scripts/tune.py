"""Equal-budget tuning on the `tune` stream (protocol D05 §2). Writes results/tuning/tuned.json."""
import itertools
import json
import os
import random
import sys
import time

sys.path.insert(0, ".")
import numpy as np
from qmp.bench.bounds import upper_bound
from qmp.bench.families import FAMILIES, PUBLIC_FAMILIES
from qmp.bench.rng import world_key
from qmp.bench.runner import REGISTRY, run_many

N_CFG, N_W = 12, 4
ABLATIONS = {"LIX_NOPROBE", "LIX_FIXVER", "LIX_NOPRICE", "LIX_NOCOMMIT"}


def configs(cls):
    if not cls.space:
        return [{}]
    keys = sorted(cls.space)
    allc = [dict(zip(keys, v)) for v in itertools.product(*[cls.space[k] for k in keys])]
    allc = [c for c in allc if any(cls.defaults.get(k) != v for k, v in c.items())]
    random.Random(20261203).shuffle(allc)
    return [{}] + allc[:N_CFG - 1]


def main():
    names = [n for n in REGISTRY if not n.startswith("REF") and n not in ABLATIONS]
    os.makedirs("results/tuning", exist_ok=True)
    ub = {f: float(np.mean([upper_bound(FAMILIES[f], world_key(f, "tune", i))["ub"] for i in range(N_W)]))
          for f in PUBLIC_FAMILIES}
    t0 = time.time()
    jobs = []
    for nm in names:
        for c in configs(REGISTRY[nm]):
            for f in PUBLIC_FAMILIES:
                jobs.append((nm, c, f, "tune", list(range(N_W)), b"", False, None))
    res = run_many(jobs, procs=2)
    table = {}
    for r in res:
        table.setdefault((r["policy"], r["params"]), {}).setdefault(r["family"], []).append(r["score"])
    tuned, summary = {}, {}
    for nm in names:
        rows = []
        for (p, cfg), byf in table.items():
            if p != nm:
                continue
            crs = [np.mean(byf[f]) / ub[f] for f in PUBLIC_FAMILIES]
            rows.append((float(np.mean(crs)), cfg))
        rows.sort(reverse=True)
        tuned[nm] = json.loads(rows[0][1])
        summary[nm] = [(round(a, 4), c) for a, c in rows]
    for ab in ABLATIONS:
        tuned[ab] = tuned["LIX"]
    json.dump(dict(tuned=tuned, summary=summary, n_cfg=N_CFG, n_worlds_per_family=N_W, ub_tune=ub,
                   seconds=time.time() - t0), open("results/tuning/tuned.json", "w"), indent=1)
    print(json.dumps(tuned, indent=0))
    print(f"{len(res)} runs, {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
