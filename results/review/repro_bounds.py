from copy import deepcopy

import numpy as np

from qmp.bench.bounds import _eval, arms, upper_bound
from qmp.bench.armdp import tree_levels
from qmp.bench.env import Env
from qmp.bench.families import BASE
from qmp.bench.rng import world_key


def family(name, n, k, t, dur=1, value=1, reuse=False, theta=None, latent=None):
    f = deepcopy(BASE)
    f.update(name=name, W=1, V=1, T=t, B=20, reload=0, fault=0, psi=0,
             classes=dict(v=[value], pi=[1.0]), theta=[theta or [0.5] * k],
             models=[dict(cost=1.0, dur=dur, eps=0)],
             verifiers=[dict(f["verifiers"][0], cost=1.0, dur=1, beta=0)],
             structure=dict(D=(n,n), P=0, K=(k,k), reuse_frac=float(reuse), n_subtasks=1),
             latent=latent or {})
    return f


class Sequential:
    def init(self, msg):
        self.dirs = {d["id"]: d["K"] for d in msg["directions"]}
        self.done = dict.fromkeys(self.dirs, 0)
        self.passed = set()
        self.sent = set()

    def decide(self, obs):
        for ev in obs["events"]:
            if ev[0] == "work":
                self.done[ev[1]] = ev[2]
            if ev[0] == "verify" and ev[3]:
                self.passed.add(ev[1])
        acts = [("accept", d) for d in sorted(self.passed - self.sent)]
        self.sent.update(self.passed)
        if obs["final"]:
            return acts
        for d, n in self.done.items():
            if d in self.passed:
                continue
            return acts + ([("work", d, 0, None)] if n < self.dirs[d] else [("verify", d, 0, None)])
        return acts + [("stop",)]


for f in (
    family("audit-near-constant", 1, 2, 3, theta=[0.5, 0.500004]),
    family("audit-latent-verifier", 1, 1, 2, latent=dict(verifiers=[dict(dur=2)])),
    family("audit-documented-reuse", 3, 1, 11, dur=6, value=6, reuse=True),
):
    scores, ubs, doc = [], [], []
    for i in range(8):
        key = world_key(f["name"], "review", i)
        res = Env(f, key, "free").run(Sequential())
        scores.append(res["score"])
        ubs.append(upper_bound(f, key)["ub"])
        w, lst, th = arms(f, key)
        if "reuse" in f["name"]:
            written = [(p, k, c, [6.0] * k, rho) for p, k, c, t, rho in lst]
            doc.append(float(_eval(written, th, np.array(f["classes"]["v"]), w.lat["verifiers"],
                                   f["fault"], f["B"], f["W"] * f["T"],
                                   np.array([0.0]), np.array([1.0]))[0]))
    print(f["name"], "n", len(scores), "scores", sorted(set(scores)), "UBs", sorted(set(ubs)),
          "written RHS λ=0, μ=1", sorted(set(doc)), "reuse", res["reuse"],
          "verifies", res["verify"], "end_t", res["end_t"])

levels, lattice = tree_levels([1.0], np.array([[0.5, 0.500004]]), 0, 2)
print("near-constant lattice", lattice, "terminal weights", levels[-1][:, 0].tolist())
