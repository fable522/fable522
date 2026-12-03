"""Shared randomized workload: the world, a state-directed command generator with fault injection, and `drive`.

Faults: duplicates, reordering, late results after re-lease, ambiguous billing, over-invoice, cancellation charged
in full, unbounded provider, malformed/unauthorised commands that MUST be rejected.
`drive` is a pure function of (seed, state): replaying it against an in-memory kernel reproduces exactly the
command stream a durable-store worker issued, which lets the crash tests compare a recovered log to a model.
"""
import copy
import random

from kit import *  # noqa: F401,F403
from qmp.kernel.core import Kernel, Rejection, new_state

PROV = {**PROVIDERS, "pv": ({"usd_u": 30}, None, 4)}
TERMINAL = ("COMPLETED", "EXPIRED", "REJECTED", "CANCELLED")


WORLD_CMDS = setup_cmds(limits={"usd_u": 1000, "tokens": 1000}, floor={"usd_u": 100}, providers=PROV) + [
    adm("mark_branch", branch="x1", floor_cap={"usd_u": 60}), bump("claim", "c", claim("t0")),
    bump("model", "m", {"v": 0}), adm("set_contract", claim="c", min_passes=1, family_diff=False)]


def world():
    s = new_state(ROOT)
    for cmd in WORLD_CMDS:
        assert not isinstance(Kernel.apply(s, cmd), Rejection), cmd
    return s


INIT = world()

# ---------------------------------------------------------------- generator
def frac(rng, vec):
    return {u: rng.randint(0, x) for u, x in vec.items()}


def over(vec):
    return {u: x * 3 + 1 for u, x in vec.items()} or {"usd_u": 1}


def bad_command(rng, s, log):
    """A command that must be rejected: invalid numbers, wrong authority, wrong project, unknown units."""
    k = rng.randrange(8)
    if k == 0:
        bad = rng.choice([float("nan"), float("inf"), -5, 1.5, True, "7", 2**70])
        return adm("set_limits", limits={"usd_u": bad}), True
    if k == 1:
        return adm("set_limits", limits={"bitcoin": 10}), True
    if k == 2:
        return c("set_limits", "pol", "c_pol", limits={"usd_u": 10**9}), True
    if k == 3:
        return c("grant", "pol", "c_pol", grantee="pol", verbs=["set_limits"], expiry=10**6, new_cap="evil"), True
    if k == 4:
        return propose("zz", who="pol") | {"project": "other"}, True
    if k == 5 and log:
        old = copy.deepcopy(rng.choice(log))
        for key in ("actual", "observed", "charged"):
            if key in old:
                old[key] = {"usd_u": rng.choice([float("nan"), float("inf"), -1, 0.5])}
                return old, True
    if k == 6:
        return report(rng.choice(list(s["actions"]) or ["a0"]), who="v1"), True  # verifier has no report verb
    return c("admit", "op", "c_op", action=rng.choice(list(s["actions"]) or ["a0"])), True


def scenario_relese(rng, s, aid, ctr):
    """Lease expires, the intent is re-leased, and the old holder's result arrives late (zombie)."""
    a = s["actions"][aid]
    new = f"r{ctr}"
    old_holder, gen = a["lease"]["holder"], a["lease"]["gen"]
    other = "w2" if old_holder == "w1" else "w1"
    return [tick(max(s["clock"], a["lease"]["expiry"]) + 1), expire(aid),
            propose(new, intent=a["intent"], provider=a["provider"], branch=a["branch"], inputs=a["inputs"]),
            admit(new), dispatch(new, holder=other, ttl=20),
            report(aid, gen=gen, h="zombie", who=old_holder), report(new, gen=gen + 1, h="fresh", who=other),
            report(aid, gen=gen, h="zombie", who=old_holder)]


def advance(rng, s, aid):
    a = s["actions"][aid]
    stt, L = a["status"], a["lease"]
    k = rng.randrange(10)
    if stt == "PROPOSED":
        return admit(aid, who=rng.choice(["pol", "pol", "pol", "pol"])) if k < 8 else (cancel(aid) if k < 9 else c("reject", "pol", "c_pol", action=aid))
    if stt == "ADMITTED":
        return dispatch(aid, holder=rng.choice(["w1", "w2"]), ttl=rng.choice([1, 5, 50])) if k < 7 else (cancel(aid) if k < 9 else expire(aid))
    if stt == "DISPATCHED":
        if a["cancel"]:
            return confirm_stopped(aid, a["reserved"] if k < 3 else (over(a["reserved"]) if k < 4 else frac(rng, a["reserved"])))  # k<3: charged the whole request
        if k < 6:
            gen, who = L["gen"], L["holder"]
            f = rng.randrange(8)
            gen += {5: -1, 6: 1}.get(f, 0)
            who = ("w2" if who == "w1" else "w1") if f == 7 else who
            return report(aid, gen=max(gen, 0), h=rng.choice(["h1", "h2", "h3"]), who=who)
        return [ambiguous, cancel, expire, lambda x: confirm_stopped(x, a["reserved"])][k - 6](aid)
    if stt == "RESULT_RECEIVED":
        n = over(a["reserved"]) if k < 1 else (a["reserved"] if k < 2 else frac(rng, a["reserved"]))  # k<1: over-invoice
        return settle(aid, n) if k < 7 else (ambiguous(aid) if k < 9 else report(aid, h="h9"))
    if stt == "RECONCILING":
        return reconcile(aid, frac(rng, a["liab"]) if k < 6 else (a["liab"] if k < 7 else over(a["liab"]))) if k < 8 else report(aid, gen=L["gen"], h="late", who=L["holder"])
    if stt == "SETTLED":
        return c("complete", "op", "c_op", action=aid) if k < 8 else settle(aid, frac(rng, a["confirmed"]))
    return None


def next_cmds(rng, s, ctr, log):
    live = [k for k, a in s["actions"].items() if a["status"] not in TERMINAL]
    r = rng.random()
    if r < 0.24 or not live:
        kind = rng.choice(["work", "work", "work", "verification", "management"])
        kw = {}
        if kind == "work" and rng.random() < .5:
            kw["needs_verification"] = {"usd_u": 30}
        if kind == "verification":
            done = [k for k, a in s["actions"].items() if a["status"] in ("RESULT_RECEIVED", "SETTLED", "COMPLETED") and a["kind"] == "work"]
            if done and rng.random() < .8:
                kw["finishing_for"] = rng.choice(done)
        if rng.random() < .2:
            kw["assumption"] = rng.choice(["h1", "h2"])
        if rng.random() < .15:
            kw["deadline"] = s["clock"] + rng.choice([2, 10, 40])
        aid = f"a{ctr}"
        cmds = [propose(aid, intent=f"i{rng.randrange(5)}", provider=rng.choice(["pa", "pa", "pb", "pu", "pv"]),
                        branch=rng.choice(["b1", "b2", "x1"]), kind=kind, inputs=rng.choice([[], ["model:m"], ["claim:c"]]), **kw)]
        if rng.random() < .8:
            cmds.append(admit(aid))
        return [(x, False) for x in cmds]
    if r < 0.32:
        k = rng.randrange(8)
        if k == 0:
            return [(bump(rng.choice(["claim", "model"]), "c", claim(f"t{rng.randrange(3)}")) if rng.random() < .5 else bump("model", "m", {"v": rng.randrange(3)}), False)]
        if k == 1:
            return [(adm("set_limits", limits={"usd_u": rng.choice([150, 400, 1000, 1500]), "tokens": rng.choice([50, 1000])}, floor={"usd_u": rng.choice([0, 100])}), False)]
        if k == 2:
            return [(adm("resolve_freeze", scope=rng.choice(["project", "pa", "pb", "pu", "pv"])), False)]
        if k == 3:
            return [(adm("set_contract", claim="c", min_passes=rng.choice([1, 2]), family_diff=rng.random() < .5), False)]
        if k == 4 and s["artifacts"]:
            art = rng.choice(sorted(s["artifacts"]))
            return [(verify("c", s["versions"]["p/claim:c"]["n"], art, who=rng.choice(["v1", "v2", "v3"]), verdict=rng.choice(["pass", "pass", "fail"])), False),
                    (promote("c", s["versions"]["p/claim:c"]["n"], art), False)]
        if k == 5:
            return [({"type": "recover_ambiguous", "principal": ROOT}, False)]
        return [(tick(s["clock"] + rng.choice([1, 3, 10, 30])), False)]
    if r < 0.37:
        return [bad_command(rng, s, log)]
    aid = rng.choice(sorted(live))
    a = s["actions"][aid]
    if a["status"] == "DISPATCHED" and not a["cancel"] and rng.random() < .12:
        return [(x, False) for x in scenario_relese(rng, s, aid, ctr)]
    cmd = advance(rng, s, aid)
    return [(cmd, False)] if cmd else []




def drive(seed, submit, get_state, n_cmds):
    """Yield (index, command) after each submission; world setup first, then `n_cmds` generated commands."""
    rng, log, ctr, i = random.Random(seed), [], 0, 0

    def go(cmd):
        nonlocal i
        r = submit(cmd)
        i += 1
        if not isinstance(r, Rejection):
            log.append(cmd)
        return i, cmd
    for cmd in WORLD_CMDS:
        yield go(cmd)
    while i < n_cmds + len(WORLD_CMDS):
        for cmd, must in next_cmds(rng, get_state(), ctr, log):
            ctr += 1
            yield go(cmd)
            if not must and rng.random() < 0.08:
                yield go(copy.deepcopy(cmd))
