"""Re-compute exact tiny-world values for one policy with the CURRENT code and compare with the recorded ones.
Usage: recheck_tiny_lix.py POLICY N_WORLDS  -> results/validation/recheck_<POLICY>.json"""
import glob
import json
import sys
import time

sys.path.insert(0, ".")
from qmp.bench.runner import make_policy
from qmp.bench.tiny import tiny_family, exact_policy_value

name, n = sys.argv[1], int(sys.argv[2])
rec = json.load(open("results/validation/tiny_exact.json"))
out, t0 = {}, time.time()
for path in sorted(glob.glob("tests/reference/tiny_worlds/*.json"))[:n]:
    tw = json.load(open(path))
    val, _ = exact_policy_value(tiny_family(tw), lambda: make_policy(name))
    out[tw["id"]] = dict(new=val, recorded=rec[tw["id"]][name], opt=rec[tw["id"]]["OPT"])
    json.dump(out, open(f"results/validation/recheck_{name}.json", "w"), indent=1)
d = [abs(v["new"] - v["recorded"]) for v in out.values()]
print(name, "worlds", len(out), "max|new-recorded|", max(d), "n_changed", sum(x > 1e-9 for x in d),
      "frac_of_OPT new", sum(v["new"] for v in out.values()) / sum(v["opt"] for v in out.values()),
      "recorded", sum(v["recorded"] for v in out.values()) / sum(v["opt"] for v in out.values()),
      f"{time.time()-t0:.0f}s")
