"""Deterministic regressions for the audited defect classes (V3-04..V3-09, C3).

Each test first runs the scenario on a tiny, deliberately naive implementation defined in this file and asserts that
it exhibits the defect, then runs the same scenario on the kernel and asserts the contract behaviour.
"""
import copy
import math

import pytest

from kit import *  # noqa: F401,F403
from qmp.kernel.core import Kernel, Rejection, canon, new_state


# ============================================================================ V3-04: over-invoice clipped
class NaiveClip:
    """settle() clips the actual charge to whatever is still available (the V3-04 defect)."""

    def __init__(self, limit):
        self.limit, self.confirmed, self.reserved, self.violation = limit, 0, {}, False

    def admit(self, a, mx):
        assert self.confirmed + sum(self.reserved.values()) + mx <= self.limit
        self.reserved[a] = mx

    def settle(self, a, actual):
        self.reserved.pop(a)
        avail = self.limit - self.confirmed - sum(self.reserved.values())
        self.confirmed += min(actual, avail)  # BUG: the invoice is cut down to fit


def test_v3_04_over_invoice_is_never_clipped_and_stays_visible():
    n = NaiveClip(300)
    for a in ("a1", "a2", "a3"):
        n.admit(a, 100)
    n.settle("a1", 450)
    assert n.confirmed == 100 and not n.violation, "naive: 450 invoiced, 100 recorded, no violation anywhere"

    s = Sim(limits={"usd_u": 300})
    for a in ("a1", "a2", "a3"):
        s.ok(propose(a))
        s.ok(admit(a))
    s.run(dispatch("a1"), report("a1"))
    r = s.ok(settle("a1", {"usd_u": 450}))
    assert [e["e"] for e in r] == ["Charged", "BoundViolation"] and r[1]["excess"] == {"usd_u": 350}
    assert s.P["confirmed"] == {"usd_u": 450}  # full liability visible, nothing clipped
    assert s.P["frozen"] == "BOUND_VIOLATION" and s.P["providers"]["pa"]["frozen"]
    assert s.P["violations"] == [{"action": "a1", "excess": {"usd_u": 350}}]
    s.ok(propose("a4"))
    s.no(admit("a4"), "PROJECT_FROZEN")
    s.audit()  # over the limit is allowed only while frozen; the audit knows


def test_v3_04_invalid_arguments_duplicates_partials_multiple_unresolved_and_repeated_recovery():
    s = Sim(providers={**PROVIDERS, "pa": ({"usd_u": 100}, None, 8)})
    for a in ("a1", "a2", "a3", "a4"):
        s.run(propose(a, intent=a), admit(a), dispatch(a, holder="w1" if a != "a4" else "w2"))
    s.run(report("a1"), report("a4", who="w2"))
    before = canon(s.s)
    for bad in (-1, math.nan, math.inf, 0.5, True, "9", 2**70):
        s.no(settle("a1", {"usd_u": bad}), "BAD_AMOUNT")
    s.no(settle("a1", {"gold": 1}), "UNKNOWN_UNIT")
    s.no(c("settle", "op", "c_op", action="a1", actual={"usd_u": 1}, evidence=""), "BAD_FIELD")
    assert canon(s.s) == before, "rejected commands leave no trace"
    s.ok(settle("a1", {"usd_u": 30}))  # partial charge: 70 released, only with the invoice as evidence
    assert s.P["confirmed"] == {"usd_u": 30}
    assert s.ok(settle("a1", {"usd_u": 30})) == [] and s.P["confirmed"] == {"usd_u": 30}
    assert s.ok(settle("a1", {"usd_u": 99}))[0]["e"] == "ChargeConflict" and s.P["confirmed"] == {"usd_u": 30}
    s.ok(ambiguous("a2")), s.ok(ambiguous("a3")), s.ok(ambiguous("a4"))
    assert s.P["liability"] == {"usd_u": 300}  # three unresolved operations, each at its max
    s.ok(reconcile("a3", {"usd_u": 10}))
    assert s.P["liability"] == {"usd_u": 200} and s.P["confirmed"] == {"usd_u": 40}
    r = s.ok(reconcile("a2", {"usd_u": 700}))  # over-invoice discovered at reconciliation: still not clipped
    assert [e["e"] for e in r] == ["Charged", "BoundViolation"] and s.P["confirmed"] == {"usd_u": 740}
    assert s.P["liability"] == {"usd_u": 100}
    rec = {"type": "recover_ambiguous", "principal": ROOT}
    assert s.ok(rec) == [] and s.ok(rec) == []  # repeated recovery changes nothing
    s.audit()


# ============================================================================ V3-05: timeout drops speculation
class NaiveSpec:
    """A timeout removes the active speculation exposure and reconcile never restores it (the V3-05 defect)."""

    def __init__(self):
        self.expo, self.res = {}, {}

    def admit(self, a, asm, mx):
        self.expo[asm] = self.expo.get(asm, 0) + mx
        self.res[a] = (asm, mx)

    def timeout(self, a):
        asm, mx = self.res[a]
        self.expo[asm] -= mx  # BUG: exposure vanishes while the provider may still bill

    def reconcile(self, a, observed):
        pass  # BUG: the assumption-attributed charge is never restored


def test_v3_05_timeout_keeps_assumption_exposure_and_reconcile_restores_observed_charge():
    n = NaiveSpec()
    n.admit("a1", "h1", 100)
    n.timeout("a1")
    n.reconcile("a1", 60)
    assert n.expo["h1"] == 0, "naive: a charged timeout leaves zero exposure on the assumption"

    s = Sim()
    expo = lambda: s.P["expo"].get("h1", {}).get("usd_u", 0)  # noqa: E731
    s.run(bump("premise", "p1", {"holds": True}))
    s.run(propose("a1", intent="i", assumption="h1", inputs=["premise:p1"], branch="b1"), admit("a1"), dispatch("a1"))
    assert expo() == 100
    s.ok(ambiguous("a1", "timeout"))
    assert expo() == 100, "timeout moves reserved->liability; the exposure must stay"
    s.ok(bump("premise", "p1", {"holds": False}))  # premise status changes between dispatch and settlement
    assert expo() == 100
    s.ok(reconcile("a1", {"usd_u": 60}))
    assert expo() == 60 and s.P["confirmed"] == {"usd_u": 60}  # the observed charge stays attributed
    # retry on a renamed branch under the same assumption: attribution follows the assumption, not the branch name
    s.run(propose("a2", intent="i", assumption="h1", branch="b1-renamed"), admit("a2"), dispatch("a2", holder="w2"))
    assert expo() == 160
    s.ok(ambiguous("a2", "timeout"))  # repeated charged timeouts accumulate
    s.run(propose("a3", intent="i", assumption="h1"), admit("a3"), dispatch("a3"))
    s.ok(ambiguous("a3", "timeout"))
    assert expo() == 60 + 100 + 100 and s.P["liability"] == {"usd_u": 200}
    s.ok(reconcile("a2", {"usd_u": 100})), s.ok(reconcile("a3", {"usd_u": 0}))
    assert expo() == 160
    # partial cancellation: charged 40 of 100 after a logical cancel
    s.run(propose("a4", intent="j", assumption="h1"), admit("a4"), dispatch("a4"), cancel("a4"))
    assert expo() == 260
    s.ok(confirm_stopped("a4", {"usd_u": 40}))
    assert expo() == 200
    s.audit()  # recomputes exposure from per-action facts and compares with the incremental account


# ============================================================================ V3-06: protected exploration/verification
class NaiveFloor:
    """Management/verification actions fall back to is_exploration=True and draw on the floor (V3-06 defect)."""

    def __init__(self, limit, floor):
        self.limit, self.floor, self.used, self.floor_used = limit, floor, 0, 0

    def admit(self, kind, branch_exploratory, amount):
        is_exploration = branch_exploratory or kind in ("management", "verification")  # BUG: fallback
        general = self.limit - self.floor
        if is_exploration and self.used + amount > general:
            take = min(amount, self.floor - self.floor_used)
            if take < amount - max(0, general - self.used):
                return False
            self.floor_used += take
        elif self.used + amount > general:
            return False
        self.used += amount
        return True


def test_v3_06_management_and_verification_cannot_consume_the_exploration_floor():
    n = NaiveFloor(400, 100)
    assert n.admit("work", False, 100) and n.admit("work", False, 100) and n.admit("work", False, 100)
    assert n.admit("management", False, 100)  # naive: management quietly eats the whole floor
    assert not n.admit("work", True, 100), "naive: the exploration commitment is gone"

    s = Sim(limits={"usd_u": 400}, floor={"usd_u": 100},
            providers={**PROVIDERS, "pv": ({"usd_u": 30}, None, 4)})
    s.ok(adm("mark_branch", branch="x1", floor_cap={"usd_u": 100}))
    for i in (1, 2, 3):
        s.run(propose(f"w{i}", branch="b1"), admit(f"w{i}"))
    s.ok(propose("m1", kind="management", branch="b1"))
    s.no(admit("m1"), "INSUFFICIENT")  # general capacity (300) is exhausted; the floor is not for management
    s.ok(propose("m2", kind="management", branch="x1"))
    s.no(admit("m2"), "INSUFFICIENT")  # not even on an exploratory branch
    s.ok(propose("v9", kind="verification", provider="pv", branch="x1"))
    s.no(admit("v9"), "INSUFFICIENT")  # verification without a finishing reserve cannot use the floor either
    s.ok(propose("e1", branch="x1"))
    s.ok(admit("e1"))  # the exploration commitment is intact: exploratory work gets it
    assert s.P["reserved"] == {"usd_u": 400}
    s.run(dispatch("e1", holder="w2"))  # ...and has a real scheduling opportunity
    # per-branch cap: one exploratory branch cannot take more than its cap of the floor
    s2 = Sim(limits={"usd_u": 400}, floor={"usd_u": 100})
    s2.ok(adm("mark_branch", branch="x1", floor_cap={"usd_u": 50}))
    for i in (1, 2, 3):
        s2.run(propose(f"w{i}", branch="b1"), admit(f"w{i}"))
    s2.ok(propose("e1", branch="x1"))
    s2.no(admit("e1"), "INSUFFICIENT")  # needs 100 but the cap is 50 and the general pool is full
    s.audit(), s2.audit()


def test_v3_06_protected_artifact_finalization_cost_survives_reserve_exhaustion():
    s = Sim(limits={"usd_u": 260}, providers={**PROVIDERS, "pv": ({"usd_u": 30}, None, 4)})
    for i in (1, 2):
        s.run(propose(f"w{i}", needs_verification={"usd_u": 30}), admit(f"w{i}"))
    assert s.P["fin"] == {"usd_u": 60}
    s.ok(propose("greedy"))
    s.no(admit("greedy"), "INSUFFICIENT")  # nobody may spend the protected finalization money
    s.ok(propose("greedy2", kind="management", provider="pv", branch="mg"))
    s.no(admit("greedy2"), "INSUFFICIENT")
    s.audit()


# ============================================================================ V3-07: fixed cancellation refund
class NaiveCancel:
    """cancel_midflight books a fixed 35% sunk charge and refunds 65% (the V3-07 defect)."""

    def __init__(self):
        self.confirmed, self.reserved = 0, 0

    def admit(self, mx):
        self.reserved += mx

    def cancel(self, mx):
        self.reserved -= mx
        self.confirmed += mx * 35 // 100  # BUG: no provider evidence, fixed percentage


def test_v3_07_cancellation_books_no_refund_without_provider_evidence():
    n = NaiveCancel()
    n.admit(100)
    n.cancel(100)
    assert (n.confirmed, n.reserved) == (35, 0), "naive: 65 refunded although the provider may charge it all"

    s = Sim()
    # provider charges the entire request
    s.run(propose("a1"), admit("a1"), dispatch("a1"), cancel("a1"))
    assert s.P["reserved"] == {"usd_u": 100} and s.P["confirmed"] == {}, "logical revocation: nothing refunded"
    s.ok(confirm_stopped("a1", {"usd_u": 100}))
    assert s.P["confirmed"] == {"usd_u": 100} and s.P["reserved"] == {}
    # provider cannot cancel: the work runs to completion and its late result arrives after the revocation
    s.run(propose("a2", intent="b"), admit("a2"), dispatch("a2"), cancel("a2"))
    r = s.ok(report("a2", h="late"))
    assert r[0]["disp"] == "STALE" and "LEASE_NOT_LIVE" in r[0]["why"]
    assert s.P["reserved"] == {"usd_u": 100}
    s.ok(settle("a2", {"usd_u": 100}))
    # partial charge confirmed later, with evidence; the difference is refunded only now
    s.run(propose("a3", intent="c"), admit("a3"), dispatch("a3"), cancel("a3"))
    assert s.P["reserved"] == {"usd_u": 100}
    s.ok(confirm_stopped("a3", {"usd_u": 35}, ev="provider-receipt-77"))
    assert s.P["confirmed"] == {"usd_u": 235} and s.P["reserved"] == {}
    # ambiguous outcome after cancel: full max stays visible as liability until reconciled
    s.run(propose("a4", intent="d"), admit("a4"), dispatch("a4"), cancel("a4"), ambiguous("a4", "cancel-timeout"))
    assert s.P["liability"] == {"usd_u": 100}
    s.ok(reconcile("a4", {"usd_u": 60}))
    assert s.P["confirmed"] == {"usd_u": 295} and s.P["liability"] == {}
    s.no(c("confirm_stopped", "op", "c_op", action="a4", charged={}, evidence="")) # evidence is mandatory
    s.audit()


# ============================================================================ V3-08: versions from current state
class NaiveCAS:
    """Result versions are rebuilt from the current premises at completion, not from the dispatch snapshot."""

    def __init__(self):
        self.current, self.progress = {"premise:p": 1, "model:m": 1}, 0

    def dispatch(self):
        return {"id": 1}  # BUG: nothing is recorded at dispatch

    def complete(self, task):
        versions = dict(self.current)  # BUG: reconstructed now
        if versions == self.current:  # the CAS is a tautology
            self.progress += 1


@pytest.mark.parametrize("kind,name", [("premise", "p"), ("model", "m"), ("procedure", "pr"), ("goal", "g")])
def test_v3_08_stale_result_is_not_published_and_does_not_advance_progress(kind, name):
    n = NaiveCAS()
    t = n.dispatch()
    n.current["premise:p"] = 2  # an input changes mid-flight
    n.complete(t)
    assert n.progress == 1, "naive: the stale output is accepted and advances the branch"

    s = Sim()
    s.run(bump("premise", "p", {"v": 1}), bump("model", "m", {"v": 1}), bump("procedure", "pr", {"v": 1}),
          bump("goal", "g", {"v": 1}))
    s.run(propose("a1", inputs=["premise:p", "model:m", "procedure:pr", "goal:g"]), admit("a1"), dispatch("a1"))
    assert s.a("a1")["lease"]["snap"] == {"premise:p": 1, "model:m": 1, "procedure:pr": 1, "goal:g": 1}
    s.ok(bump(kind, name, {"v": 2}))
    r = s.ok(report("a1"))
    assert r[0]["disp"] == "STALE" and f"SNAPSHOT:{kind}:{name}" in r[0]["why"]
    assert s.P["progress"] == {} and s.s["published"] == {} and s.s["artifacts"] == {}
    assert s.a("a1")["lease"]["snap"][f"{kind}:{name}"] == 1  # the snapshot is immutable
    s.audit()


# ============================================================================ V3-09: lease lifecycle and progress
class NaiveLease:
    """progress before CAS success, leases left active after failures, logical preemption frees capacity."""

    def __init__(self, slots):
        self.progress, self.slots, self.leases, self.version = 0, slots, {}, 1

    def dispatch(self, a):
        assert len(self.leases) < self.slots
        self.leases[a] = {"active": True, "version": self.version, "physical": True}

    def complete(self, a):
        self.progress += 1  # BUG: advanced before the CAS
        if self.leases[a]["version"] != self.version:
            return "stale"  # BUG: lease stays active on this failure path
        self.leases[a]["active"] = False
        return "ok"

    def preempt(self, a):
        self.leases.pop(a)  # BUG: capacity freed logically while the worker still runs
        self.leases[a + "-ghost"] = {"active": False, "physical": True}
        del self.leases[a + "-ghost"]

    def physically_running(self):
        return 1


def test_v3_09_progress_changes_only_on_publication_leases_close_and_logical_preemption_keeps_capacity():
    n = NaiveLease(1)
    n.dispatch("a")
    n.version = 2
    assert n.complete("a") == "stale" and n.progress == 1 and n.leases["a"]["active"]  # both defects
    n2 = NaiveLease(1)
    n2.dispatch("a")
    n2.preempt("a")
    n2.dispatch("b")  # second execution admitted although "a" still runs: oversubscribed
    assert len(n2.leases) == 1

    s = Sim()
    s.ok(bump("model", "m", {"v": 1}))
    # (1) stale success, duplicate callback, rejected artifact: progress only on the first publication
    s.run(propose("a1", intent="i", inputs=["model:m"], provider="pb"), admit("a1"), dispatch("a1"))
    s.ok(bump("model", "m", {"v": 2}))
    assert s.ok(report("a1"))[0]["disp"] == "STALE" and s.P["progress"] == {}
    assert not s.a("a1")["lease"]["live"] and s.a("a1")["status"] == "RESULT_RECEIVED"  # lease closed on the failure path
    assert s.ok(report("a1")) == [] and s.P["progress"] == {}
    s.ok(settle("a1", {"usd_u": 1}))
    s.run(propose("a2", intent="i", inputs=["model:m"], provider="pb"), admit("a2"), dispatch("a2"))
    assert s.ok(report("a2", gen=2, h="r2"))[0]["disp"] == "PUBLISHED" and s.P["progress"] == {"b1": 1}
    assert s.ok(report("a2", gen=2, h="r2")) == [] and s.P["progress"] == {"b1": 1}
    s.ok(settle("a2", {"usd_u": 1}))
    s.run(propose("a3", intent="i", inputs=["model:m"], provider="pb"), admit("a3"), dispatch("a3"))
    r = s.ok(report("a3", gen=3, h="r3"))
    assert r[0]["disp"] == "STALE" and "ALREADY_PUBLISHED" in r[0]["why"] and s.P["progress"] == {"b1": 1}
    # (2) every non-publishing path leaves no live lease: timeout, cancel, ambiguity
    s.run(settle("a3", {"usd_u": 0}))
    s.run(propose("t1", intent="t"), admit("t1"), dispatch("t1", ttl=2), tick(s.s["clock"] + 2), expire("t1"))
    assert not s.a("t1")["lease"]["live"] and s.a("t1")["status"] == "RECONCILING"
    s.run(propose("t2", intent="u"), admit("t2"), dispatch("t2", holder="w2"), cancel("t2"))
    assert not s.a("t2")["lease"]["live"]
    s.s["projects"][P]["providers"]["pa"]["in_use"]  # exists
    s.audit()  # audit() also asserts: a live lease implies status DISPATCHED
    # (3) logical preemption does not free capacity; physical completion does
    s2 = Sim()
    s2.run(propose("a", provider="pb"), admit("a"), dispatch("a"), cancel("a"))
    assert s2.P["providers"]["pb"]["in_use"] == 1
    s2.run(propose("b", intent="b", provider="pb"), admit("b"))
    s2.no(dispatch("b"), "SLOT_FULL")
    s2.ok(report("a", h="done"))  # the preempted worker physically finished (late, stale result)
    assert s2.P["providers"]["pb"]["in_use"] == 0 and s2.a("a")["lease"]["live"] is False
    s2.ok(dispatch("b"))
    s2.audit()


# ============================================================================ C3: verification deadlock
class NaiveNoReserve:
    """Admission without a finishing reserve: finished work can hold all the budget while awaiting verification."""

    def __init__(self, limit):
        self.limit, self.held = limit, 0

    def admit(self, cost):
        if self.held + cost > self.limit:
            return False
        self.held += cost
        return True


def test_c3_verification_deadlock_when_all_budget_is_held_by_finished_work():
    n = NaiveNoReserve(260)
    assert n.admit(130) and n.admit(130)  # two work items finish and sit awaiting verification
    assert not n.admit(30), "naive: nothing can be verified and nothing can finish: deadlock"

    s = Sim(limits={"usd_u": 260}, providers={**PROVIDERS, "pv": ({"usd_u": 30}, None, 4)})
    for i in (1, 2):
        s.run(propose(f"w{i}", intent=f"w{i}", needs_verification={"usd_u": 30}), admit(f"w{i}"))
    s.ok(propose("w3", needs_verification={"usd_u": 30}))
    s.no(admit("w3"), "INSUFFICIENT")
    for i in (1, 2):
        s.run(dispatch(f"w{i}", holder="w1"), report(f"w{i}", h=f"art{i}"), settle(f"w{i}", {"usd_u": 100}))
    assert s.P["confirmed"] == {"usd_u": 200} and s.P["reserved"] == {} and s.P["fin"] == {"usd_u": 60}
    for i in (1, 2):  # free capacity is zero, yet every finished item can be verified
        s.run(propose(f"v{i}", kind="verification", provider="pv", finishing_for=f"w{i}", branch="vb"), admit(f"v{i}"))
        s.run(dispatch(f"v{i}", holder="w2"), report(f"v{i}", h=f"vr{i}", who="w2"), settle(f"v{i}", {"usd_u": 30}))
    assert s.P["fin"] == {} and s.P["confirmed"] == {"usd_u": 260}
    s.audit()


def test_c3_no_reachable_verification_deadlock_exhaustive_small_model():
    """Breadth-first over every command sequence (alphabet below, depth <= DEPTH) from a tiny world. In every
    reachable, unfrozen state each finished work item that still holds its finishing reserve can be verified."""
    base = Sim(limits={"usd_u": 260}, providers={**PROVIDERS, "pv": ({"usd_u": 30}, None, 4)})
    nv = {"usd_u": 30}
    alphabet = []
    for i in (1, 2):
        w = f"w{i}"
        alphabet += [propose(w, intent=w, needs_verification=nv), admit(w), dispatch(w), report(w, h=f"r{i}"),
                     settle(w, {"usd_u": 100}), settle(w, {"usd_u": 40}), cancel(w), ambiguous(w),
                     reconcile(w, {"usd_u": 100}), reconcile(w, {"usd_u": 20}),
                     propose(f"v{i}", kind="verification", provider="pv", finishing_for=w, branch="vb"), admit(f"v{i}"),
                     cancel(f"v{i}")]
    alphabet += [propose("g", intent="g"), admit("g")]  # a greedy third party competing for the same budget
    seen, frontier, checked, DEPTH = {Kernel.state_hash(base.s)}, [base.s], 0, 8
    for _ in range(DEPTH):
        nxt = []
        for st in frontier:
            for cmd in alphabet:
                t = copy.deepcopy(st)
                r = Kernel.apply(t, cmd)
                if isinstance(r, Rejection) or not r:
                    continue
                h = Kernel.state_hash(t)
                if h in seen:
                    continue
                seen.add(h)
                nxt.append(t)
                P_ = t["projects"][P]
                assert not Kernel.audit(t)
                if P_["frozen"] or P_["providers"]["pv"]["frozen"]:
                    continue
                for k, w in t["actions"].items():
                    if k.startswith("w") and w["published"] and w["status"] in ("RESULT_RECEIVED", "SETTLED", "COMPLETED") and w["fin"]:
                        probe = copy.deepcopy(t)
                        vid = f"vp-{k}"
                        for pc in (propose(vid, intent=vid, provider="pv", kind="verification", finishing_for=k, branch="vb"), admit(vid)):
                            res = Kernel.apply(probe, pc)
                            assert not isinstance(res, Rejection), f"deadlock: {k} cannot be verified in state reached by {cmd}: {res}"
                        checked += 1
        frontier = nxt
    assert len(seen) > 1000 and checked > 100
    print("EXHAUSTIVE", {"states": len(seen), "verification_probes": checked, "depth": DEPTH, "alphabet": len(alphabet)})
