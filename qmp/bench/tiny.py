"""Exact expected values in tiny worlds by exhaustive enumeration of the simulator's keyed randomness.

Each keyed uniform is replaced by a symbolic value whose interval is split lazily at every comparison the
simulator makes (re-execution depth-first search over the resulting choice points). For a deterministic policy
this gives E[score] exactly (up to float rounding), using the simulator's own code paths.
"""
import itertools
import json

import numpy as np

from . import env as env_mod, world as world_mod
from .bounds import arms_from_world, LAMG, MUG, _eval, _bound_verifiers
from .env import Env
from .world import World, Direction


class _Ctx:
    trail, pos, prob, iv = [], 0, 1.0, {}


class Sym:
    __slots__ = ("label",)

    def __init__(self, label):
        self.label = label

    def _split(self, t):
        lo, hi = _Ctx.iv.get(self.label, (0.0, 1.0))
        if t <= lo:
            return False
        if t >= hi:
            return True
        p = (t - lo) / (hi - lo)
        if _Ctx.pos < len(_Ctx.trail):
            b = _Ctx.trail[_Ctx.pos][0]
            _Ctx.trail[_Ctx.pos] = (b, p)
        else:
            b = 0
            _Ctx.trail.append((0, p))
        _Ctx.pos += 1
        if b == 0:
            _Ctx.prob *= p
            _Ctx.iv[self.label] = (lo, t)
            return True
        _Ctx.prob *= 1 - p
        _Ctx.iv[self.label] = (t, hi)
        return False

    def __lt__(self, t):
        return self._split(t)

    def __ge__(self, t):
        return not self._split(t)

    def __gt__(self, t):
        raise TypeError("unsupported comparison")

    __le__ = __gt__


def _sym_u(key, *label):
    return Sym(label)


def tiny_family(tw):
    vers = [dict(v, family=v.get("family", "A"), human=v.get("human", False)) for v in tw["verifiers"]]
    return dict(name=tw["id"], W=1, V=1, T=tw["T"], B=tw["B"], pen=tw["pen"], dup=tw["dup"], reload=tw.get("reload", 0.0),
                fault=0.0, psi=0.0, kappa=tw["kappa"], h=0.0, sp=0.0, human_cap=10 ** 6, ctrl_code=0.0, ctrl_llm=0.0,
                classes=tw["classes"], theta=tw["theta"], pi_child=None, models=tw["models"], probe=tw["probe"],
                verifiers=vers, structure=dict(D=(1, 1), K=(1, 1), P=len(tw["premises"])), events=[], latent={},
                fixed=dict(directions=tw["directions"], premises=tw["premises"]))


def exact_policy_value(fam, make_policy, max_paths=2_000_000):
    saved = (env_mod.u, world_mod.u)
    env_mod.u = world_mod.u = _sym_u
    total, n = 0.0, 0
    _Ctx.trail = []
    try:
        while True:
            _Ctx.pos, _Ctx.prob, _Ctx.iv = 0, 1.0, {}
            e = Env(fam, b"tiny", ctrl_model="free", run_id="tiny")
            sc = e.run(make_policy())["score"]
            total += _Ctx.prob * sc
            n += 1
            del _Ctx.trail[_Ctx.pos:]
            while _Ctx.trail and (_Ctx.trail[-1][0] == 1 or _Ctx.trail[-1][1] >= 1.0):
                _Ctx.trail.pop()
            if not _Ctx.trail or n >= max_paths:
                break
            b, p = _Ctx.trail[-1]
            _Ctx.trail[-1] = (1, p)
    finally:
        env_mod.u, world_mod.u = saved
    return total, n


def exact_ub(fam):
    """E over revealed xi (premise truths, classes of multi-route claims) of the Lagrangian bound, enumerated."""
    fx = fam["fixed"]
    q = [p["q"] for p in fx["premises"]]
    pi = fam["classes"]["pi"]
    dirs = [Direction(x["id"], x["K"], x["claim"], tuple(sorted(x["S"])), None, True) for x in fx["directions"]]
    routes = {}
    for x in dirs:
        routes[x.claim] = routes.get(x.claim, 0) + 1
    multi = sorted(k for k, n in routes.items() if n > 1)
    vals = np.array(fam["classes"]["v"], float)
    GL, GM = np.repeat(LAMG, len(MUG)), np.tile(MUG, len(LAMG))
    tot = 0.0
    for z in itertools.product([0, 1], repeat=len(q)):
        pz = float(np.prod([qq if zz else 1 - qq for qq, zz in zip(q, z)]))
        for cl in itertools.product(range(len(pi)), repeat=len(multi)):
            pc = float(np.prod([pi[c] for c in cl]))
            if pz * pc == 0:
                continue
            w = World(fam, b"tiny", dirs, q, lat=world_mod._resolve_latent(fam))
            w.z = list(z)
            w.cls = {k: 0 for k in routes}
            w.cls.update(dict(zip(multi, cl)))
            w.S_true = {x.id: x.S for x in dirs}
            arm_list, theta = arms_from_world(fam, w, b"tiny")
            L = _eval(arm_list, theta, vals, _bound_verifiers(fam, w), fam["fault"], fam["B"], fam["W"] * fam["T"], GL, GM)
            tot += pz * pc * float(L.min())
    return tot


def load(path):
    return json.load(open(path))
