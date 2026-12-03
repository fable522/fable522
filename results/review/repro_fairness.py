from collections import Counter
from json import load, loads
from pathlib import Path

from qmp.bench.baselines import VOI_MYOPIC, STRONG
from qmp.bench.env import Env
from qmp.bench.families import FAMILIES
from qmp.bench.runner import run_one
from qmp.bench.rng import world_key
from repro_bounds import family

f = family("audit-final-voi", 1, 1, 2)
e = Env(f, world_key(f["name"],"review",0), ctrl_model="free")
e.trace = []
r = e.run(VOI_MYOPIC())
print("VOI tiny", r["score"], r["verify"], e.trace[-1])

for p in ["STRONG", "FIFO"]:
    r = run_one(p, {}, "F03", "eval", 0, trace=True)
    a = [(o["t"], act) for o, acts in r["trace"] for act in acts]
    rej = [(o["t"], event) for o, _ in r["trace"] for event in o["events"] if event[0] == "rejected"]
    print("F03 index 0", p, {k:r[k] for k in ("score","work","verify","rejected","end_t","spent")},
          "verify actions", [(t,v) for t,v in a if v[0]=="verify"][:8], "rej first", rej[:3])

expected = []
for i in range(3):
    key = world_key("F01", "eval", i)
    e = Env(FAMILIES["F01"], key, run_id=f"eval:{i}")
    pub = e.init_msg()
    stream, ix = pub["run_id"].split(":")
    expected.append(world_key(pub["spec"]["name"], stream, int(ix)) == key)
print("public seed inputs match evaluator:", expected, "(no policy executed, key values not printed)")

t = load(open("results/tuning/tuned.json"))
print("tuning configured", t["n_cfg"], t["n_worlds_per_family"], "actual configurations", {p:len(s) for p,s in t["summary"].items()})
print("eval parameter mismatches", sum(loads(s)["params"] !=
        __import__('json').dumps(t["tuned"][loads(s)["policy"]], sort_keys=True)
        for f in sorted(Path("results/eval").glob("F0*.jsonl")) if len(f.read_text().splitlines()) == 5400
        for s in f.read_text().splitlines()))
data = [loads(l) for l in open("results/eval/F03.jsonl")]
print("F03 STRONG scores", Counter(r["score"] for r in data if r["policy"]=="STRONG"),
      "verifier action count histogram", Counter(r["verify"] for r in data if r["policy"]=="STRONG"))
print("F02 LIX spend check")
r = [x for x in (loads(l) for l in open("results/eval/F02.jsonl")) if x["policy"]=="LIX"]
print("aggregate share", sum(x["ctrl_spent"] for x in r) / sum(x["spent"] for x in r),
      "budget use", sum(x["spent"] for x in r) / sum(x["budget"] for x in r))
