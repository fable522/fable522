"""Benchmark-instrument tests: isolation (V3-11/12 classes), budget/acceptance enforcement, decision replay,
and agreement with the independent tiny-world exact solver."""
import json
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from qmp.bench.env import Env
from qmp.bench.families import FAMILIES, PUBLIC_FAMILIES
from qmp.bench.policy_base import Policy
from qmp.bench.rng import world_key
from qmp.bench.runner import IsolatedPolicy, make_policy, run_one

LATENT_KEYS = {"z", "cls", "S_true", "child_of", "forced", "lat", "key", "latent"}


def _walk_keys(x, acc):
    if isinstance(x, dict):
        for k, v in x.items():
            acc.add(k)
            _walk_keys(v, acc)
    elif isinstance(x, (list, tuple)):
        for v in x:
            _walk_keys(v, acc)
    return acc


class Spy(Policy):
    """Records everything a policy is ever given."""
    name = "SPY"

    def __init__(self):
        super().__init__()
        self.msgs = []

    def init(self, msg):
        self.msgs.append(msg)
        super().init(msg)

    def act(self, obs):
        self.msgs.append(obs)
        return []


@pytest.mark.parametrize("fam", PUBLIC_FAMILIES)
def test_no_latent_fields_reach_policy(fam):
    f = dict(FAMILIES[fam])
    f["latent"] = {"q_shift": -0.2, "kappa": 0.9}
    spy = Spy()
    Env(f, world_key(fam, "test", 0)).run(spy)
    keys = set()
    for m in spy.msgs:
        _walk_keys(m, keys)
    assert not (keys & LATENT_KEYS), keys & LATENT_KEYS
    assert "latent" not in spy.msgs[0]["spec"]


@pytest.mark.skipif(os.getuid() != 0, reason="privilege drop requires root")
def test_isolated_child_is_unprivileged_and_cannot_read_parent_or_secret(tmp_path):
    secret = tmp_path / "secret.bin"
    secret.write_bytes(b"x" * 32)
    os.chmod(secret, 0o600)
    os.chmod(tmp_path, 0o700)
    iso = IsolatedPolicy("FIFO")
    try:
        assert iso._call(("eval", "os.getuid()")) == 65534
        r = iso._call(("eval", f"(lambda: (lambda f: f.read(1))(open('/proc/{os.getpid()}/mem','rb')))() if False else "
                               f"__import__('os').access('/proc/{os.getpid()}/mem', __import__('os').R_OK)"))
        assert r is False
        assert iso._call(("eval", f"__import__('os').access('{secret}', __import__('os').R_OK)")) is False
        with pytest.raises(RuntimeError):
            iso._call(("eval", f"open('{secret}','rb').read()"))
    finally:
        iso.close()


class Greedy_Cheater(Policy):
    """Hostile policy: floods admissions, accepts without passes, invents ids, abuses retracts."""
    name = "CHEAT"

    def act(self, obs):
        s = self.s
        out = [("accept", d) for d in s.dirs] + [("retract", 999), ("work", 10 ** 6, 0, None), ("verify", 0, 99, None)]
        for d in list(s.dirs)[:50]:
            out.append(("work", d, 0, None))
            out.append(("verify", d, 0, None))
        for p in s.prem:
            out.append(("probe", p, None))
        return out


@pytest.mark.parametrize("fam", PUBLIC_FAMILIES)
def test_budget_and_acceptance_contract_enforced(fam):
    for i in range(3):
        e = Env(FAMILIES[fam], world_key(fam, "test", i))
        res = e.run(Greedy_Cheater())
        assert res["spent"] <= e.B + 1e-6
        for d in e.accepted:
            assert e.ready[d] and e.passes[d] >= 1


def test_decision_replay_1000_runs():
    """Replaying recorded observations into a fresh policy instance reproduces every recorded decision."""
    rng = random.Random(1)
    names = ["FIFO", "GREEDY", "V1_RULES", "VOI_MYOPIC", "MARKET", "BLACKBOARD", "BANDIT_SH", "COORDINATOR"]
    n_dec = 0
    for k in range(1000):
        nm = names[k % len(names)] if k % 10 else "LIX"
        fam = PUBLIC_FAMILIES[rng.randrange(12)] if nm != "LIX" else rng.choice(["F02", "F05", "F11"])
        r = run_one(nm, None, fam, "replay", k, trace=True)
        env = Env(FAMILIES[fam], world_key(fam, "replay", k), run_id=f"replay:{k}")
        pol = make_policy(nm)
        pol.init(env.init_msg())
        for obs, acts in r["trace"]:
            assert [tuple(a) for a in pol.decide(obs)] == [tuple(a) for a in acts]
            n_dec += 1
    assert n_dec > 10000


def test_simulator_matches_independent_exact_solver():
    from qmp.bench.tiny import tiny_family, exact_policy_value
    ref = json.load(open("tests/reference/exact_results.json"))
    import glob
    paths = sorted(glob.glob("tests/reference/tiny_worlds/*.json"))[:16]
    for p in paths:
        tw = json.load(open(p))
        fam = tiny_family(tw)
        for nm in ("REF_FIFO", "REF_PROBEFIRST"):
            v, _ = exact_policy_value(fam, lambda nm=nm: make_policy(nm))
            assert abs(v - ref[tw["id"]][nm]) < 1e-9
