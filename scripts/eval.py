"""Pre-registered evaluation (protocol D05). Usage: eval.py FAMILIES N [isolate=1]
Writes results/eval/<fam>.jsonl (one line per run) and results/eval/ub_<fam>.json."""
import json
import os
import sys
import time

sys.path.insert(0, ".")
from qmp.bench.bounds import upper_bound
from qmp.bench.families import FAMILIES
from qmp.bench.rng import world_key
from qmp.bench.runner import REGISTRY, run_many

CHUNK = 50


def load_family(name):
    if name in FAMILIES:
        return FAMILIES[name], "eval", b""
    spec = json.load(open(f"results/sealed/{name}.json"))
    secret = open("results/sealed/secret.bin", "rb").read()
    return spec, "sealed", secret


def main():
    fams = sys.argv[1].split(",")
    n = int(sys.argv[2])
    isolate = (sys.argv[3] != "0") if len(sys.argv) > 3 else True
    ctrl = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] != "-" else None
    only = sys.argv[5].split(",") if len(sys.argv) > 5 else None
    tuned = json.load(open("results/tuning/tuned.json"))["tuned"]
    names = only or [k for k in REGISTRY if not k.startswith("REF")]
    os.makedirs("results/eval", exist_ok=True)
    tag = "" if ctrl is None else f"_{ctrl}"
    for fname in fams:
        fam, stream, secret = load_family(fname)
        t0 = time.time()
        ubp = f"results/eval/ub_{fname}.json"
        if not os.path.exists(ubp):
            ubs = [upper_bound(fam, world_key(fam["name"], stream, i, secret)) for i in range(n)]
            json.dump(ubs, open(ubp, "w"))
        jobs = [(nm, tuned.get(nm, {}), fam, stream, list(range(s, min(n, s + CHUNK))), secret, isolate, ctrl)
                for nm in names for s in range(0, n, CHUNK)]
        res = run_many(jobs, procs=2)
        with open(f"results/eval/{fname}{tag}.jsonl", "w") as fh:
            for r in sorted(res, key=lambda r: (r["policy"], r["index"])):
                fh.write(json.dumps(r) + "\n")
        print(f"{fname}: {len(res)} runs in {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
