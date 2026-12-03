"""Shared helpers: a standard world and command builders. Pure data, no kernel logic."""
from __future__ import annotations

from qmp.kernel.core import Kernel, Rejection, new_state

ROOT = "root"
P = "p"
LIMITS = {"usd_u": 1000, "tokens": 1000}
PROVIDERS = {  # name -> (max_charge | None, assumed | None, slots)
    "pa": ({"usd_u": 100}, None, 2),
    "pb": ({"usd_u": 50, "tokens": 10}, None, 1),
    "pu": (None, {"usd_u": 100}, 2),
}
PRINCIPALS = {"pol": ("policy", ""), "au": ("policy", "F1"), "op": ("operator", ""), "w1": ("worker", ""),
              "w2": ("worker", ""), "v1": ("verifier", "F1"), "v2": ("verifier", "F2"), "v3": ("verifier", "F1"),
              "rv": ("reviewer", "")}
CAPS = {"pol": (["propose", "admit"], {"usd_u": 10**6, "tokens": 10**6}), "au": (["propose"], None),
        "op": (["dispatch"], None), "w1": (["report"], None), "w2": (["report"], None), "v1": (["verify"], None),
        "v2": (["verify"], None), "v3": (["verify"], None), "rv": (["accept", "retract"], None)}


def c(type, principal, cap=None, project=P, **kw):
    d = {"type": type, "principal": principal, **kw}
    if cap is not None:
        d["cap"], d["project"] = cap, project
    return d


def adm(type, **kw):  # command by the project administrator (root's all-verbs capability)
    return c(type, ROOT, f"root@{P}", **kw)


def setup_cmds(limits=None, floor=None, providers=None):
    out = [{"type": "create_project", "principal": ROOT, "project": P}]
    for n, (kind, fam) in PRINCIPALS.items():
        out.append(adm("register_principal", name=n, kind=kind, family=fam))
    for n, (verbs, env) in CAPS.items():
        kw = {"envelope": env} if env is not None else {}
        out.append(adm("grant", grantee=n, verbs=verbs, expiry=10**9, new_cap=f"c_{n}", **kw))
    out.append(adm("set_limits", limits=limits or LIMITS, **({"floor": floor} if floor else {})))
    for n, (mx, asm, slots) in (providers or PROVIDERS).items():
        out.append(adm("register_provider", provider=n, max_charge=mx, slots=slots, **({"assumed": asm} if asm else {})))
    return out


def propose(a, intent=None, provider="pa", branch="b1", kind="work", inputs=(), who="pol", **kw):
    return c("propose", who, f"c_{who}", action=a, intent=intent or a, provider=provider, branch=branch, kind=kind,
             inputs=list(inputs), **kw)


def admit(a, who="pol"):
    return c("admit", who, f"c_{who}", action=a)


def dispatch(a, holder="w1", ttl=10):
    return c("dispatch", "op", "c_op", action=a, holder=holder, ttl=ttl)


def report(a, gen=1, h="h1", who="w1"):
    return c("report_result", who, f"c_{who}", action=a, generation=gen, result_hash=h)


def settle(a, actual, ev="inv"):
    return c("settle", "op", "c_op", action=a, actual=actual, evidence=ev)


def reconcile(a, observed, ev="inv"):
    return c("reconcile", "op", "c_op", action=a, observed=observed, evidence=ev)


def confirm_stopped(a, charged, ev="rcpt"):
    return c("confirm_stopped", "op", "c_op", action=a, charged=charged, evidence=ev)


def ambiguous(a, why="timeout"):
    return c("mark_ambiguous", "op", "c_op", action=a, reason=why)


def cancel(a, why="x"):
    return c("cancel", "op", "c_op", action=a, reason=why)


def expire(a):
    return c("expire_lease", "op", "c_op", action=a)


def bump(kind, name, content, who=None):
    who = who or ("au" if kind in ("claim", "premise") else ROOT)
    return c("bump_version", who, f"c_{who}" if who != ROOT else f"root@{P}", kind=kind, name=name, content=content)


def claim(text, assumptions=()):
    return {"statement": text, "assumptions": list(assumptions)}


def tick(to):
    return {"type": "tick", "principal": ROOT, "to": to}


def verify(cl, ver, art, who="v1", verdict="pass"):
    return c("record_verification", who, f"c_{who}", claim=cl, claim_version=ver, artifact=art, verdict=verdict)


def contract(cl, min_passes=1, family_diff=False):
    return adm("set_contract", claim=cl, min_passes=min_passes, family_diff=family_diff)


def promote(cl, ver, art, who="rv"):
    return c("promote_claim", who, f"c_{who}", claim=cl, version=ver, artifact=art)


class Sim:
    """In-memory kernel with a command log; `ok` asserts acceptance, `no` asserts a rejection code."""

    def __init__(self, **kw):
        self.s, self.log = new_state(ROOT), []
        for cmd in setup_cmds(**kw):
            self.ok(cmd)

    def do(self, cmd):
        r = Kernel.apply(self.s, cmd)
        if not isinstance(r, Rejection):
            self.log.append(cmd)
        return r

    def ok(self, cmd):
        r = self.do(cmd)
        assert not isinstance(r, Rejection), (cmd, r)
        return r

    def no(self, cmd, code=None):
        r = self.do(cmd)
        assert isinstance(r, Rejection), (cmd, r)
        assert code is None or r.code == code, (cmd, r)
        return r

    def run(self, *cmds):
        for x in cmds:
            self.ok(x)

    @property
    def P(self):
        return self.s["projects"][P]

    def a(self, aid):
        return self.s["actions"][aid]

    def audit(self):
        bad = Kernel.audit(self.s)
        assert not bad, bad
