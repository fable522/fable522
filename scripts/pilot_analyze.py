"""Analyse the real-model verification pilot: error rates by item kind and cross-model error dependence."""
import glob
import itertools
import json
import os

import sys

import numpy as np

D = sys.argv[1] if len(sys.argv) > 1 else "results/pilot"

items = {it["id"]: it for it in json.load(open(f"{D}/items.json"))}
V = {}
for p in sorted(glob.glob(f"{D}/verdicts_*.json")):
    m = os.path.basename(p)[9:-5]
    try:
        d = json.load(open(p))
    except Exception as e:
        print("unreadable", p, e)
        continue
    V[m] = {q: str(d.get(q, "")).upper().strip() for q in items}
    V[m]["_tools"] = d.get("tools_used_beyond_read_write")
models = sorted(V)
kinds = ["correct", "prem_true", "flaw", "prem_false"]
out = dict(n_items=len(items), models=models, per_model={}, pairs={}, majority={})
print(f"{len(items)} items; models: {models}")
print("model".ljust(22) + "  acc  " + "  ".join(f"P(acc|{k})" for k in kinds) + "  missing tools")
A = {}
for m in models:
    acc = np.array([1 if V[m][q] == "ACCEPT" else 0 for q in items])
    A[m] = acc
    ok = np.mean([(V[m][q] == items[q]["truth"]) for q in items])
    pk = {k: float(np.mean([acc[i] for i, q in enumerate(items) if items[q]["kind"] == k])) for k in kinds}
    miss = sum(1 for q in items if V[m][q] not in ("ACCEPT", "REJECT"))
    out["per_model"][m] = dict(accuracy=float(ok), p_accept=pk, missing=miss, tools=V[m]["_tools"])
    print(m.ljust(22) + f" {ok:.3f}  " + "  ".join(f"{pk[k]:12.3f}" for k in kinds) + f"  {miss}  {V[m]['_tools']}")
inv = np.array([items[q]["truth"] == "REJECT" for q in items])
print("\nPairwise on INVALID items (truth REJECT): P(both accept) vs independence P(a)P(b); phi of accept indicators")
for a, b in itertools.combinations(models, 2):
    xa, xb = A[a][inv], A[b][inv]
    both = float(np.mean(xa * xb))
    ind = float(xa.mean() * xb.mean())
    sa, sb = xa.std(), xb.std()
    phi = float(((xa * xb).mean() - xa.mean() * xb.mean()) / (sa * sb)) if sa > 0 and sb > 0 else float("nan")
    out["pairs"][f"{a}|{b}"] = dict(both=both, indep=ind, phi=phi)
    print(f"  {a:20s} {b:20s} both {both:.3f}  indep {ind:.3f}  phi {phi:+.2f}")
X = np.stack([A[m] for m in models])
k = len(models)
for thr in range(1, k + 1):
    fa = float(np.mean((X[:, inv].sum(axis=0) >= thr)))
    fr = float(np.mean((X[:, ~inv].sum(axis=0) < thr)))
    p_ind = []
    # independence prediction for P(>= thr of k accept | invalid) with each model's own invalid-accept rate
    rates = [A[m][inv].mean() for m in models]
    probs = np.zeros(k + 1)
    probs[0] = 1.0
    for r in rates:
        probs[1:] = probs[1:] * (1 - r) + probs[:-1] * r
        probs[0] *= (1 - r)
    pind = float(probs[thr:].sum())
    out["majority"][thr] = dict(false_accept=fa, false_reject=fr, indep_pred_false_accept=pind)
    print(f"accept if >= {thr}/{k} accept: false-accept {fa:.3f} (independence predicts {pind:.4f}), false-reject {fr:.3f}")
by_kind_all = {kd: float(np.mean([X[:, i].all() for i, q in enumerate(items) if items[q]["kind"] == kd])) for kd in kinds}
out["all_accept_by_kind"] = by_kind_all
print("P(all models accept) by kind:", by_kind_all)
json.dump(out, open(f"{D}/analysis.json", "w"), indent=1)
