"""Random-sequence fault-injection campaign (>= 100,000 generated command sequences, in memory).

Faults: duplicates, reordering, late results after re-lease, ambiguous billing, over-invoice, cancellation charged
in full, unbounded provider, malformed/unauthorised commands that MUST be rejected. Every step checks the full
structural audit plus event-level invariants; every sequence checks fold(events) == apply(commands) and a sample
checks command-replay determinism and verification liveness (I08). A failure carries a delta-minimised trace.
"""
import copy
import json
import multiprocessing as mp
import os
import random
import time
from collections import Counter

from kit import *  # noqa: F401,F403
from workload import INIT, TERMINAL, advance, bad_command, next_cmds, scenario_relese  # noqa: F401
from qmp.kernel.core import Kernel, Rejection, canon, fold, new_state, vle

N = int(os.environ.get("KERNEL_CAMPAIGN_N", "100000"))
WORKERS = int(os.environ.get("KERNEL_CAMPAIGN_WORKERS", "2"))
START = int(os.environ.get("KERNEL_CAMPAIGN_START", "0"))  # first seed; extra campaigns use disjoint seed ranges



class Violation(AssertionError):
    pass


def snap(s):
    P = s["projects"][P_]
    return {"frozen": P["frozen"], "pf": {n: pv["frozen"] for n, pv in P["providers"].items()},
            "liab": {k: a["liab"] for k, a in s["actions"].items() if a["liab"]},
            "ver": {k: x["n"] for k, x in s["versions"].items()}, "conf": dict(P["confirmed"]), "stat": s["clock"]}


P_ = P


def check_events(pre, s, cmd, r):
    P = s["projects"][P_]
    charged = Counter()
    for e in r:
        t = e["e"]
        if t == "Admitted":  # frozen means no admission
            pv = s["actions"][e["action"]]["provider"]
            if pre["frozen"] or pre["pf"][pv]:
                raise Violation("admission while frozen")
        elif t == "ResultReceived" and e["disp"] == "PUBLISHED":  # I04
            snap_ = s["actions"][e["action"]]["lease"]["snap"]
            if snap_ != {k: pre["ver"][f"{P_}/{k}"] for k in snap_}:
                raise Violation(f"published stale snapshot {snap_} vs {pre['ver']}")
        elif t == "Promoted":  # I05, recomputed from raw records
            cl = s["claims"][e["claim"]]
            v = s["versions"][f"{P_}/claim:{e['claim'].split('/')[1]}"]
            A = s["artifacts"][e["artifact"]]
            if A["snap"].get(f"claim:{e['claim'].split('/')[1]}") != e["version"] or v["n"] != e["version"]:
                raise Violation("promotion not bound to version")
            authors = {v["author"], A["author"]}
            fams = {s["principals"][x]["family"] for x in authors}
            ok = {x["verifier"] for x in cl["records"] if x["verdict"] == "pass" and x["version"] == e["version"]
                  and x["artifact"] == e["artifact"] and x["verifier"] not in authors
                  and (not cl["contract"]["fam"] or (x["family"] and x["family"] not in fams))}
            if len(ok) < cl["contract"]["min"]:
                raise Violation("promotion without satisfied contract")
        elif t == "Charged":
            invoice = cmd[{"settle": "actual", "reconcile": "observed", "confirm_stopped": "charged"}[cmd["type"]]]
            if e["actual"] != {u: x for u, x in invoice.items() if x}:  # the booked charge is exactly the invoice
                raise Violation(f"charge {e['actual']} differs from the invoice {invoice}: clipped?")
            for u, x in e["actual"].items():
                charged[u] += x
    for u in set(pre["conf"]) | set(P["confirmed"]) | set(charged):  # confirmed grows by exactly the actual: no clipping
        if P["confirmed"].get(u, 0) - pre["conf"].get(u, 0) != charged[u]:
            raise Violation(f"confirmed delta != actual charged in {u}")
    gone = {k for k in pre["liab"] if not s["actions"][k]["liab"]}
    if gone - {e["action"] for e in r if e["e"] == "Charged" and e["bucket"] == "liab"}:
        raise Violation("liability disappeared without reconcile")


def check_promote_independent(s):
    keys = Counter()
    for a in s["actions"].values():
        if a["published"]:
            keys[(a["ikey"], canon(a["lease"]["snap"]))] += 1
    if any(n > 1 for n in keys.values()) or len(keys) != len(s["published"]):
        raise Violation("two PUBLISHED results for one (task, version)")


class Runner:
    def __init__(self, cmds=None, state=None):
        self.s, self.log, self.events, self.stats = copy.deepcopy(state or INIT), [], [], Counter()

    def do(self, cmd, must_reject=False, sample=False):
        pre = snap(self.s)
        before = canon(self.s) if sample else None
        r = Kernel.apply(self.s, cmd)
        if isinstance(r, Rejection):
            self.stats["rejected"] += 1
            if sample and canon(self.s) != before:
                raise Violation("rejection changed state")
        else:
            if must_reject:
                raise Violation(f"must-reject command accepted: {cmd}")
            self.stats["noop" if not r else "applied"] += 1
            self.log.append(cmd)
            self.events += r
            check_events(pre, self.s, cmd, r)
        bad = Kernel.audit(self.s)
        if bad:
            raise Violation(f"audit: {bad}")
        return r


def liveness_check(rg):
    """I08: published work that declared a verification cost still holds that reserve unless a verification action
    consumed it, and (while nothing is frozen) its verification can always be admitted, whatever else is going on."""
    s = rg.s
    P = s["projects"][P_]
    if P["frozen"] or P["providers"]["pv"]["frozen"]:
        return 0
    for k, w in sorted(s["actions"].items()):
        if (w["kind"] == "work" and w["published"] and w["needs_ver"] and w["status"] in ("RESULT_RECEIVED", "SETTLED", "COMPLETED")
                and not any(x["fin_for"] == k for x in s["actions"].values())):
            if w["fin"] != w["needs_ver"]:
                raise Violation(f"finishing reserve of published work {k} was lost: {w['fin']} != {w['needs_ver']}")
            probe = copy.deepcopy(s)
            for cmd in (propose("vprobe", intent="vprobe", provider="pv", branch="vb", kind="verification", finishing_for=k), admit("vprobe")):
                r = Kernel.apply(probe, cmd)
                if isinstance(r, Rejection):
                    raise Violation(f"verification deadlock: finished work {k} cannot be verified: {r}")
            return 1
    return 0


def _sequence(seed, rg):
    rng = random.Random(seed)
    ctr, delayed, steps = 0, [], rng.randint(10, 30)
    rg.do(adm("set_limits", limits={"usd_u": rng.choice([250, 400, 700, 1000]), "tokens": 1000}, floor={"usd_u": rng.choice([0, 100])}))
    for i in range(steps):
        for item in [d for d in delayed if d[0] <= i]:  # reordered / late delivery
            delayed.remove(item)
            rg.do(item[1], sample=(seed % 32 == 0))
        for cmd, must in next_cmds(rng, rg.s, ctr, rg.log):
            ctr += 1
            if not must and rng.random() < 0.06:
                delayed.append((i + rng.randint(1, 3), cmd))  # reorder
                continue
            rg.do(cmd, must, sample=(seed % 32 == 0))
            if not must and rng.random() < 0.08:
                rg.do(copy.deepcopy(cmd), sample=(seed % 32 == 0))  # duplicate delivery
    for _, cmd in delayed:
        rg.do(cmd)
    check_promote_independent(rg.s)
    st = Counter(rg.stats)
    st["liveness_probes"] += liveness_check(rg)
    t = copy.deepcopy(INIT)  # replay from the event stream alone, and from commands alone
    for e in rg.events:
        fold(t, json.loads(json.dumps(e)))  # through JSON, as the store does
    if Kernel.state_hash(t) != Kernel.state_hash(rg.s):
        raise Violation("fold(events) != applied state")
    if seed % 10 == 0:
        u, evs = copy.deepcopy(INIT), []
        for cmd in rg.log:
            r = Kernel.apply(u, copy.deepcopy(cmd))
            assert not isinstance(r, Rejection)
            evs += r
        if [canon(e) for e in evs] != [canon(e) for e in rg.events] or Kernel.state_hash(u) != Kernel.state_hash(rg.s):
            raise Violation("command replay not deterministic")
        st["replays"] += 1
    st["commands"] = len(rg.log)
    for e in rg.events:
        st["ev:" + e["e"]] += 1
    return st, rg.log


def shrink(cmds, fails):
    """Greedy delta-debugging: drop chunks of commands while `fails(cmds)` still holds."""
    n = len(cmds) // 2
    while n >= 1:
        i, changed = 0, False
        while i < len(cmds):
            cand = cmds[:i] + cmds[i + n:]
            if cand and fails(cand):
                cmds, changed = cand, True
            else:
                i += n
        if not changed:
            n //= 2
    return cmds


def replay_fails(cmds):
    rg = Runner()
    try:
        for cmd in cmds:
            rg.do(copy.deepcopy(cmd))
    except (Violation, KeyError, AssertionError):
        return True
    return False


def run_sequence(seed):
    rg = Runner()
    try:
        return _sequence(seed, rg)
    except Exception as ex:
        ex.trace = list(rg.log)  # accepted commands up to the failure, for delta-minimisation
        raise


def run_range(args):
    lo, hi = args
    tot, bad = Counter(), []
    for seed in range(lo, hi):
        try:
            st, _ = run_sequence(seed)
            tot.update(st)
            tot["sequences"] += 1
        except Exception as ex:  # keep going: collect every counterexample
            bad.append((seed, f"{type(ex).__name__}: {ex}", getattr(ex, "trace", None)))
            if len(bad) >= 5:
                break
    return tot, bad


def test_campaign_100k_sequences():
    t0 = time.time()
    chunks = [(START + i, START + min(i + 2000, N)) for i in range(0, N, 2000)]
    with mp.get_context("fork").Pool(WORKERS) as pool:
        results = pool.map(run_range, chunks, chunksize=1)
    tot, bad = Counter(), []
    for t, b in results:
        tot.update(t)
        bad += b
    secs = round(time.time() - t0, 1)
    os.makedirs("/tmp/qmp_kernel_stats", exist_ok=True)
    out = dict(tot, seconds=secs, workers=WORKERS, counterexamples=len(bad), first_seed=START)
    with open("/tmp/qmp_kernel_stats/campaign.json", "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    print("CAMPAIGN", out)
    if bad:
        seed, msg, trace = bad[0]
        minimal = shrink(trace, replay_fails) if trace and replay_fails(trace) else trace
        raise AssertionError(f"{len(bad)} counterexample(s); first: seed={seed} {msg}\nminimal trace "
                             f"({len(minimal or [])} commands):\n" + "\n".join(json.dumps(x) for x in minimal or []))
    assert tot["sequences"] == N
    if N < 100000:
        print("NOTE: smoke run, fewer than the required 100000 sequences")


def test_shrinker_minimises_a_known_bad_trace():
    cmds = [propose("a1"), admit("a1"), dispatch("a1"), tick(3), report("a1"), settle("a1", {"usd_u": 20}),
            propose("a2"), admit("a2"), dispatch("a2", holder="w2")]

    def fails(cs):  # "bug": any run in which a2 is admitted
        rg = Runner()
        for cmd in cs:
            rg.do(copy.deepcopy(cmd))
        return "a2" in rg.s["actions"] and rg.s["actions"]["a2"]["status"] == "ADMITTED"

    assert shrink(cmds, fails) == [propose("a2"), admit("a2")]
