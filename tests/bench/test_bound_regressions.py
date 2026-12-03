"""Regression tests for the three bound counterexamples found by the independent review (docs/11).
Each deterministic world has score S; the bound must satisfy UB >= S (up to float rounding)."""
import os
import sys
from copy import deepcopy

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from qmp.bench.bounds import upper_bound
from qmp.bench.env import Env
from qmp.bench.families import BASE
from qmp.bench.rng import world_key


def family(name, n, k, t, dur=1, value=1, reuse=False, theta=None, latent=None):
    f = deepcopy(BASE)
    f.update(name=name, W=1, V=1, T=t, B=20, reload=0, fault=0, psi=0,
             classes=dict(v=[value], pi=[1.0]), theta=[theta or [0.5] * k],
             models=[dict(name="m", cost=1.0, dur=dur, eps=0)],
             verifiers=[dict(f["verifiers"][0], cost=1.0, dur=1, beta=0)],
             structure=dict(D=(n, n), P=0, K=(k, k), reuse_frac=float(reuse), n_subtasks=1),
             latent=latent or {})
    return f


class Sequential:
    def init(self, msg):
        self.K = {d["id"]: d["K"] for d in msg["directions"]}
        self.done = dict.fromkeys(self.K, 0)
        self.passed, self.sent = set(), set()

    def decide(self, obs):
        for ev in obs["events"]:
            if ev[0] == "work":
                self.done[ev[1]] = ev[2]
            if ev[0] == "verify" and ev[3]:
                self.passed.add(ev[1])
        acts = [("accept", d) for d in sorted(self.passed - self.sent)]
        self.sent |= self.passed
        if obs["final"]:
            return acts
        for d, n in self.done.items():
            if d not in self.passed:
                return acts + ([("work", d, 0, None)] if n < self.K[d] else [("verify", d, 0, None)])
        return acts + [("stop",)]


def check(f):
    for i in range(4):
        key = world_key(f["name"], "regress", i)
        s = Env(f, key, ctrl_model="free").run(Sequential())["score"]
        ub = upper_bound(f, key)["ub"]
        assert ub >= s - 1e-12, (f["name"], s, ub)


def test_near_constant_theta_not_merged():
    check(family("near-constant", 1, 2, 3, theta=[0.5, 0.500004]))


def test_latent_verifier_duration_override():
    check(family("latent-verifier", 1, 1, 2, latent=dict(verifiers=[dict(dur=2)])))


def test_shared_subtask_copy_time():
    check(family("reuse-copy", 3, 1, 11, dur=6, value=6, reuse=True))
