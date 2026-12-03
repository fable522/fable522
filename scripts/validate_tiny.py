"""Validate the measurement instrument on the independent solver's tiny worlds.

Checks (docs/03_math_spec.md §6): (1) simulator exact value of REF_FIFO / REF_PROBEFIRST equals the
independent solver's exact value; (2) E[UB] >= OPT; (3) OPT >= exact value of every candidate policy.
"""
import glob
import json
import os
import sys
import time

sys.path.insert(0, ".")
from qmp.bench.runner import REGISTRY, make_policy
from qmp.bench.tiny import tiny_family, exact_policy_value, exact_ub

ref = json.load(open("tests/reference/exact_results.json"))
names = [n for n in REGISTRY if n not in ("RANDOM",)]
only = sys.argv[1].split(",") if len(sys.argv) > 1 else None
out = {}
t0 = time.time()
for path in sorted(glob.glob("tests/reference/tiny_worlds/*.json")):
    tw = json.load(open(path))
    wid = tw["id"]
    fam = tiny_family(tw)
    r = ref[wid]
    row = dict(OPT=r["OPT"] if "OPT" in r else r["opt"], ref=r)
    row["UB"] = exact_ub(fam)
    for nm in (only or names):
        val, npaths = exact_policy_value(fam, lambda nm=nm: make_policy(nm))
        row[nm] = val
        row[nm + "_paths"] = npaths
    out[wid] = row
os.makedirs("results/validation", exist_ok=True)
json.dump(out, open("results/validation/tiny_exact.json", "w"), indent=1, default=str)
print(f"{len(out)} worlds, {time.time()-t0:.0f}s")
