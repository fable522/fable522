"""Tournament runner with structural policy isolation.

Isolation: the policy runs in a *spawned* child process (no inherited memory) that drops privileges to an
unprivileged uid/gid before importing any policy code, and only ever receives the public init message and
observation dicts over a pipe. The world, its key and the evaluator live only in the parent.
"""
import json
import multiprocessing as mp
import os
import time

from . import baselines, lix
from .env import Env
from .families import FAMILIES
from .rng import world_key

REGISTRY = {c.name: c for c in baselines.ALL + [baselines.REF_FIFO, baselines.REF_PROBEFIRST,
                                                lix.LIX, lix.LIX_NOPROBE, lix.LIX_FIXVER, lix.LIX_NOPRICE, lix.LIX_NOCOMMIT]}


def make_policy(name, params=None):
    return REGISTRY[name](**(params or {}))


def _child(conn, drop_uid):
    if drop_uid is not None and os.getuid() == 0:
        os.setgroups([])
        os.setgid(drop_uid)
        os.setuid(drop_uid)
    from qmp.bench.runner import make_policy as mk   # import only after dropping privileges
    pol = None
    while True:
        msg = conn.recv()
        kind = msg[0]
        try:
            if kind == "init":
                pol = mk(msg[1], msg[2])
                pol.init(msg[3])
                conn.send(("ok", None))
            elif kind == "decide":
                conn.send(("ok", pol.decide(msg[1])))
            elif kind == "eval":                 # used only by adversarial isolation tests
                conn.send(("ok", eval(msg[1], {"os": os})))
            elif kind == "quit":
                return
        except Exception as e:                   # policy crash is reported, never hidden
            conn.send(("err", repr(e)))


class IsolatedPolicy:
    def __init__(self, name, params=None, drop_uid=65534):
        ctx = mp.get_context("spawn")
        self.conn, child = ctx.Pipe()
        self.proc = ctx.Process(target=_child, args=(child, drop_uid), daemon=True)
        self.proc.start()
        self.name, self.params = name, params or {}
        self.ctrl = REGISTRY[name].ctrl

    def _call(self, msg):
        self.conn.send(msg)
        st, val = self.conn.recv()
        if st == "err":
            raise RuntimeError(f"policy {self.name} crashed: {val}")
        return val

    def init(self, msg):
        self._call(("init", self.name, self.params, msg))

    def decide(self, obs):
        return self._call(("decide", obs))

    def close(self):
        try:
            self.conn.send(("quit",))
        except Exception:
            pass
        self.proc.join(timeout=2)


def run_one(name, params, fam, stream, index, secret=b"", isolated=None, ctrl=None, trace=False):
    if isinstance(fam, str):
        fam = FAMILIES[fam]
    key = world_key(fam["name"], stream, index, secret)
    ctrl_model = ctrl or REGISTRY[name].ctrl
    env = Env(fam, key, ctrl_model=ctrl_model, run_id=f"{stream}:{index}")
    if trace:
        env.trace = []
    pol = isolated if isolated is not None else make_policy(name, params)
    t0 = time.process_time()
    res = env.run(pol)
    res["cpu"] = time.process_time() - t0
    res.update(policy=name, family=fam["name"], stream=stream, index=index,
               params=json.dumps(params or {}, sort_keys=True), ctrl_model=ctrl_model)
    if trace:
        res["trace"] = env.trace
    return res


def _batch(args):
    name, params, fam, stream, indices, secret, isolate, ctrl = args
    iso = IsolatedPolicy(name, params) if isolate else None
    out = []
    try:
        for i in indices:
            out.append(run_one(name, params, fam, stream, i, secret, isolated=iso, ctrl=ctrl))
    finally:
        if iso:
            iso.close()
    return out


def run_many(jobs, procs=2):
    """jobs: list of (name, params, fam_dict_or_name, stream, indices, secret, isolate, ctrl)."""
    if procs <= 1:
        res = []
        for j in jobs:
            res.extend(_batch(j))
        return res
    from concurrent.futures import ProcessPoolExecutor   # non-daemonic workers may spawn isolated children
    res = []
    with ProcessPoolExecutor(procs, mp_context=mp.get_context("fork")) as ex:
        for r in ex.map(_batch, jobs):
            res.extend(r)
    return res

# Post-hoc v1.1 candidate (added after the freeze; not a frozen QMP-BENCH-1 contestant)
from . import lix_cal as _lix_cal  # noqa: E402
REGISTRY[_lix_cal.LIX_CAL.name] = _lix_cal.LIX_CAL
