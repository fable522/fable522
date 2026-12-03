"""Model-based stateful test: the kernel against a deliberately simple reference model written here.

The reference imports no kernel logic. It keeps plain per-action integers (single dimension `usd_u`) and recomputes
every ledger total from the action table on demand, so incremental-aggregate drift in the kernel shows up as a
divergence. Accept/reject decisions and all observable state are compared after every step; the contract
invariants are checked independently of both on every step.
"""
import copy
import json
import os
import time
from collections import Counter

from hypothesis import HealthCheck, Phase, settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, precondition, rule

from kit import *  # noqa: F401,F403
from qmp.kernel.core import Kernel, Rejection, new_state

EXAMPLES = int(os.environ.get("KERNEL_STATEFUL_EXAMPLES", "3000"))
STEPS = int(os.environ.get("KERNEL_STATEFUL_STEPS", "40"))
U = "usd_u"
LIVE = {"PROPOSED", "ADMITTED", "DISPATCHED", "RESULT_RECEIVED"}
AIDS = [f"a{i}" for i in range(10)]
INTENTS = [f"i{i}" for i in range(5)]
PROV = {"pa": ({U: 100}, None, 2), "pu": (None, {U: 100}, 2), "pv": ({U: 30}, None, 3)}


def v(n):
    return {U: n} if n else {}


def world():
    s = new_state(ROOT)
    cmds = setup_cmds(limits={U: 600}, floor={U: 100}, providers=PROV)
    cmds += [adm("mark_branch", branch="x1", floor_cap={U: 100}),
             adm("register_principal", name="pol2", kind="policy"),
             adm("grant", grantee="pol2", verbs=["propose", "admit"], expiry=40, new_cap="c_pol2", envelope={U: 250})]
    for cmd in cmds:
        assert not isinstance(Kernel.apply(s, cmd), Rejection), cmd
    return s


INIT = world()


class Act:
    def __init__(self, **kw):
        self.__dict__.update(kw, status="PROPOSED", reserved=0, liab=0, confirmed=0, fin=0, from_fin=0, unb=False,
                             lease=None, cancel=False, reports={}, published=False, slot=False, settled=False)


class Ref:
    ALL = {"propose", "admit", "dispatch", "report", "verify", "accept", "retract", "amend_goal", "set_limits", "grant"}

    def __init__(self):
        self.clock, self.lim, self.floor, self.frozen = 0, 600, 100, False
        self.xcap = {"x1": 100}
        self.prov = {"pa": [100, None, 2], "pu": [None, 100, 2], "pv": [30, None, 3]}
        self.pf = {n: False for n in self.prov}  # provider frozen
        self.unb = {n: 0 for n in self.prov}
        self.caps = {"c_pol": ("pol", {"propose", "admit"}, 10**6, 10**9), "c_pol2": ("pol2", {"propose", "admit"}, 250, 40),
                     "c_au": ("au", {"propose"}, None, 10**9), "c_op": ("op", {"dispatch"}, None, 10**9),
                     "c_w1": ("w1", {"report"}, None, 10**9), "c_w2": ("w2", {"report"}, None, 10**9),
                     "c_v1": ("v1", {"verify"}, None, 10**9), "c_v2": ("v2", {"verify"}, None, 10**9),
                     "c_v3": ("v3", {"verify"}, None, 10**9), "c_rv": ("rv", {"accept", "retract"}, None, 10**9),
                     "root@p": ("root", self.ALL, None, 1 << 62)}
        self.used = Counter()
        self.fam = {"au": "F1", "v1": "F1", "v2": "F2", "v3": "F1"}
        self.worker = {"w1", "w2"}
        self.acts, self.gen, self.pub, self.progress = {}, Counter(), set(), Counter()
        self.ver = {}  # "claim:c" -> [n, content, author]
        self.arts, self.recs, self.contract, self.accepted = {}, [], None, None

    # ---- derived totals, always recomputed from the action table
    def A(self, f):
        return sum(getattr(a, f) for a in self.acts.values())

    def spend(self, b):
        return sum(a.reserved + a.liab + a.confirmed for a in self.acts.values() if a.kind == "work" and a.branch == b)

    def floor_rem(self, extra_b=None, extra=0, floor=None):
        used = sum(min(self.spend(b) + (extra if b == extra_b else 0), cap) for b, cap in self.xcap.items())
        return max(0, (self.floor if floor is None else floor) - used)

    def load(self, floor=None):
        return self.A("reserved") + self.A("liab") + self.A("confirmed") + self.A("fin") + self.floor_rem(floor=floor)

    def inuse(self, p):
        return sum(1 for a in self.acts.values() if a.provider == p and a.slot)

    def authz(self, cmd, verb):
        cap = self.caps.get(cmd.get("cap"))
        return bool(cap and cap[0] == cmd["principal"] and cmd.get("project") == "p" and self.clock < cap[3]
                    and verb in cap[1])

    def step(self, cmd):
        return getattr(self, "c_" + cmd["type"])(cmd)

    # ---- commands
    def c_tick(self, c):
        if c["principal"] != ROOT or c["to"] <= self.clock:
            return False
        self.clock = c["to"]
        return True

    def c_set_limits(self, c):
        lim, fl = c["limits"].get(U, 0), c.get("floor", {}).get(U, 0)
        if not self.authz(c, "set_limits") or fl > lim or self.load(floor=fl) > lim:
            return False
        self.lim, self.floor = lim, fl
        return True

    def c_resolve_freeze(self, c):
        if not self.authz(c, "set_limits"):
            return False
        if c["scope"] == "project":
            if not self.frozen or self.load() > self.lim:
                return False
            self.frozen = False
        else:
            p = c["scope"]
            if p not in self.pf or not self.pf[p] or self.unb[p]:
                return False
            self.pf[p] = False
        return True

    def c_bump_version(self, c):
        verb = {"claim": "propose", "model": "amend_goal"}[c["kind"]]
        if not self.authz(c, verb):
            return False
        key = f"{c['kind']}:{c['name']}"
        cur = self.ver.get(key)
        if cur and cur[1] == c["content"]:
            return False
        self.ver[key] = [1 if not cur else cur[0] + 1, c["content"], c["principal"]]
        return True

    def c_propose(self, c):
        if not self.authz(c, "propose"):
            return False
        nv = c.get("needs_verification", {}).get(U, 0)
        ff = c.get("finishing_for")
        if any(i not in self.ver for i in c["inputs"]) or (nv and c["kind"] != "work"):
            return False
        if ff is not None and not (c["kind"] == "verification" and ff in self.acts and self.acts[ff].kind == "work"):
            return False
        spec = dict(intent=c["intent"], provider=c["provider"], branch=c["branch"], kind=c["kind"],
                    inputs=list(c["inputs"]), assumption=c.get("assumption"), deadline=c.get("deadline"), nv=nv, ff=ff)
        old = self.acts.get(c["action"])
        if old:
            return all(getattr(old, k) == x for k, x in spec.items())
        if any(a.intent == spec["intent"] and a.status in LIVE for a in self.acts.values()):
            return False
        self.acts[c["action"]] = Act(id=c["action"], **spec)
        return True

    def c_release_finishing(self, c):
        a = self.acts.get(c["action"])
        if not self.authz(c, "set_limits") or not a or not a.fin or a.status not in ("RESULT_RECEIVED", "SETTLED", "COMPLETED", "RECONCILING"):
            return False
        a.fin = 0
        return True

    def c_reject(self, c):
        return False  # not exercised by the machine

    def c_admit(self, c):
        a = self.acts.get(c["action"])
        if not self.authz(c, "admit") or not a:
            return False
        if a.status == "ADMITTED":
            return True
        pv = self.prov[a.provider]
        basis = pv[0] if pv[0] is not None else pv[1]
        if (a.status != "PROPOSED" or self.frozen or self.pf[a.provider] or basis is None
                or (a.deadline is not None and self.clock >= a.deadline)):
            return False
        consume = 0
        if a.ff:
            w = self.acts[a.ff]
            if w.status not in ("RESULT_RECEIVED", "SETTLED", "COMPLETED") or not w.published:
                return False
            consume = min(basis, w.fin)
        draw = basis + a.nv - consume
        cap = self.caps[c["cap"]]
        if cap[2] is not None and draw > cap[2] - self.used[c["cap"]]:
            return False
        elig = a.kind == "work" and a.branch in self.xcap
        total = self.load() - self.floor_rem() + draw + self.floor_rem(a.branch if elig else None, basis if elig else 0)
        if total > self.lim:
            return False
        a.status, a.reserved, a.fin, a.unb, a.from_fin = "ADMITTED", basis, a.nv, pv[0] is None, consume
        if consume:
            self.acts[a.ff].fin -= consume
        self.used[c["cap"]] += draw
        return True

    def c_dispatch(self, c):
        a = self.acts.get(c["action"])
        if not self.authz(c, "dispatch") or not a or a.status != "ADMITTED":
            return False
        if (a.deadline is not None and self.clock >= a.deadline) or c["holder"] not in self.worker or c["ttl"] < 1:
            return False
        if self.inuse(a.provider) >= self.prov[a.provider][2]:
            return False
        self.gen[a.intent] += 1
        a.status, a.slot = "DISPATCHED", True
        a.lease = dict(gen=self.gen[a.intent], holder=c["holder"], expiry=self.clock + c["ttl"], live=True,
                       snap={i: self.ver[i][0] for i in a.inputs})
        return True

    def c_report_result(self, c):
        a = self.acts.get(c["action"])
        if not self.authz(c, "report") or not a or not a.lease:
            return False
        L, rk = a.lease, (c["principal"], c["generation"])
        if rk in a.reports:
            return True
        key = (a.intent, tuple(sorted(L["snap"].items())))
        stale = (c["generation"] != L["gen"] or L["gen"] != self.gen[a.intent] or not L["live"] or a.status != "DISPATCHED"
                 or self.clock >= L["expiry"] or c["principal"] != L["holder"] or key in self.pub
                 or any(self.ver[i][0] != n for i, n in L["snap"].items()))
        a.reports[rk] = c["result_hash"]
        if c["principal"] == L["holder"] and c["generation"] == L["gen"]:
            L["live"], a.slot = False, False
            if a.status == "DISPATCHED":
                a.status = "RESULT_RECEIVED"
        if not stale:
            a.published = True
            self.pub.add(key)
            self.arts.setdefault(c["result_hash"], (dict(L["snap"]), c["principal"]))
            self.progress[a.branch] += 1
        return True

    def charge(self, a, bucket, actual, status, own_fin):
        bound = getattr(a, bucket)
        setattr(a, bucket, 0)
        a.confirmed, a.status, a.settled, a.slot = actual, status, True, False
        if a.lease:
            a.lease["live"] = False
        if bucket == "liab" and a.unb:
            self.unb[a.provider] -= 1
        if actual > bound:
            self.frozen, self.pf[a.provider] = True, True
        if a.ff:
            self.acts[a.ff].fin = 0
        if own_fin:
            a.fin = 0

    def ledger(self, c, field, name, src, bucket, status):
        a = self.acts.get(c["action"])
        if not self.authz(c, "dispatch") or not a:
            return False
        actual = c[field].get(U, 0)
        if a.settled:
            return True  # identical = no-op, differing = recorded conflict; ledger untouched either way
        if a.status != src or (name == "confirm_stopped" and not a.cancel):
            return False
        own = status == "CANCELLED" or (name != "confirm_stopped" and a.kind == "work" and not a.published)
        self.charge(a, bucket, actual, status, own)
        return True

    def c_settle(self, c):
        return self.ledger(c, "actual", "settle", "RESULT_RECEIVED", "reserved", "SETTLED")

    def c_reconcile(self, c):
        return self.ledger(c, "observed", "reconcile", "RECONCILING", "liab", "SETTLED")

    def c_confirm_stopped(self, c):
        return self.ledger(c, "charged", "confirm_stopped", "DISPATCHED", "reserved", "CANCELLED")

    def ambiguous(self, a):
        a.status, a.liab, a.reserved = "RECONCILING", a.reserved, 0
        if a.lease:
            a.lease["live"] = False
        if a.unb:
            self.unb[a.provider] += 1
            self.pf[a.provider] = True

    def c_mark_ambiguous(self, c):
        a = self.acts.get(c["action"])
        if not self.authz(c, "dispatch") or not a:
            return False
        if a.status == "RECONCILING":
            return True
        if a.status not in ("DISPATCHED", "RESULT_RECEIVED"):
            return False
        self.ambiguous(a)
        return True

    def close(self, a, status):
        if a.from_fin:
            self.acts[a.ff].fin += a.from_fin
        a.status, a.reserved, a.fin, a.from_fin = status, 0, 0, 0

    def c_cancel(self, c):
        a = self.acts.get(c["action"])
        if not self.authz(c, "dispatch") or not a:
            return False
        if a.status == "CANCELLED" or (a.status == "DISPATCHED" and a.cancel):
            return True
        if a.status in ("PROPOSED", "ADMITTED"):
            self.close(a, "CANCELLED")
            return True
        if a.status != "DISPATCHED":
            return False
        a.cancel, a.lease["live"] = True, False
        return True

    def c_expire_lease(self, c):
        a = self.acts.get(c["action"])
        if not self.authz(c, "dispatch") or not a:
            return False
        if a.status == "EXPIRED":
            return True
        if a.status in ("PROPOSED", "ADMITTED"):
            if a.deadline is None or self.clock < a.deadline:
                return False
            self.close(a, "EXPIRED")
            return True
        if a.status != "DISPATCHED" or self.clock < a.lease["expiry"]:
            return False
        self.ambiguous(a)
        return True

    def c_complete(self, c):
        a = self.acts.get(c["action"])
        if not self.authz(c, "dispatch") or not a or a.status not in ("SETTLED", "COMPLETED"):
            return False
        a.status = "COMPLETED"
        return True

    def c_recover_ambiguous(self, c):
        if c["principal"] != ROOT:
            return False
        for a in self.acts.values():
            if a.status == "DISPATCHED":
                self.ambiguous(a)
        return True

    def c_set_contract(self, c):
        if not self.authz(c, "amend_goal"):
            return False
        self.contract = (c["min_passes"], c["family_diff"])
        return True

    def passers(self, ver, art):
        cl = self.ver["claim:c"]
        authors = {cl[2], self.arts[art][1]}
        fams = {self.fam.get(x, "") for x in authors}
        return {r[0] for r in self.recs if r[3] == "pass" and r[1] == ver and r[2] == art and r[0] not in authors
                and (not self.contract[1] or (self.fam.get(r[0], "") and self.fam.get(r[0], "") not in fams))}

    def bound(self, ver, art):
        return art in self.arts and self.arts[art][0].get("claim:c") == ver

    def c_record_verification(self, c):
        if not self.authz(c, "verify"):
            return False
        cl = self.ver.get("claim:c")
        if not cl or cl[0] != c["claim_version"] or not self.bound(c["claim_version"], c["artifact"]):
            return False
        rec = (c["principal"], c["claim_version"], c["artifact"], c["verdict"])
        if rec not in self.recs:
            self.recs.append(rec)
        return True

    def c_promote_claim(self, c):
        cl = self.ver.get("claim:c")
        if not self.authz(c, "accept") or not cl or cl[0] != c["version"] or not self.contract:
            return False
        if not self.bound(c["version"], c["artifact"]) or len(self.passers(c["version"], c["artifact"])) < self.contract[0]:
            return False
        self.accepted = (c["version"], c["artifact"])
        return True

    def c_retract_claim(self, c):
        if not self.authz(c, "retract") or self.accepted is None:
            return False
        self.accepted = None
        return True


STATS = Counter()
START = time.time()


def ledger_ok(s):
    """The K3 inequality recomputed from the raw action table, independent of kernel helpers and of the ref."""
    P = s["projects"]["p"]
    if P["frozen"]:
        return True
    tot, spend = 0, Counter()
    for a in s["actions"].values():
        held = sum(x.get(U, 0) for x in (a["reserved"], a["liab"], a["confirmed"]))
        tot += held + a["fin"].get(U, 0)
        if a["kind"] == "work":
            spend[a["branch"]] += held
    rem = max(0, P["floor"].get(U, 0) - sum(min(spend[b], br["cap"].get(U, 0)) for b, br in P["branches"].items()))
    return tot + rem <= P["limits"].get(U, 0)


def compare(m):
    s, r = m.s, m.ref
    P = s["projects"]["p"]
    for aid, ra in r.acts.items():
        ka = s["actions"][aid]
        got = (ka["status"], ka["reserved"].get(U, 0), ka["liab"].get(U, 0), ka["confirmed"].get(U, 0), ka["fin"].get(U, 0),
               ka["slot"], ka["published"], bool(ka["lease"] and ka["lease"]["live"]))
        exp = (ra.status, ra.reserved, ra.liab, ra.confirmed, ra.fin, ra.slot, ra.published,
               bool(ra.lease and ra.lease["live"]))
        assert got == exp, (aid, got, exp)
    assert set(r.acts) == set(s["actions"])
    assert (P["confirmed"].get(U, 0), P["reserved"].get(U, 0), P["liability"].get(U, 0), P["fin"].get(U, 0)) == (
        r.A("confirmed"), r.A("reserved"), r.A("liab"), r.A("fin"))
    assert bool(P["frozen"]) == r.frozen and (P["limits"].get(U, 0), P["floor"].get(U, 0)) == (r.lim, r.floor)
    for n, pv in P["providers"].items():
        assert (bool(pv["frozen"]), pv["in_use"], pv["unb_open"]) == (r.pf[n], r.inuse(n), r.unb[n]), n
    assert P["progress"] == {b: n for b, n in r.progress.items() if n}
    assert len(s["published"]) == len(r.pub) and s["clock"] == r.clock
    assert {k: x["n"] for k, x in s["versions"].items()} == {"p/" + k: x[0] for k, x in r.ver.items()}
    acc = s["claims"].get("p/c", {}).get("accepted")
    assert (acc and (acc["version"], acc["artifact"])) == (r.accepted or None)


class KernelMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.s, self.ref, self.hist = copy.deepcopy(INIT), Ref(), []
        STATS["examples"] += 1

    def run_cmd(self, cmd):
        exp_ok = self.ref.step(cmd)
        P = self.s["projects"]["p"]
        pre_frozen = (bool(P["frozen"]), {n: bool(pv["frozen"]) for n, pv in P["providers"].items()})
        pre_liab = {k: a["liab"] for k, a in self.s["actions"].items() if a["liab"]}
        pre_ver = {k: x["n"] for k, x in self.s["versions"].items()}
        r = Kernel.apply(self.s, cmd)
        got_ok = not isinstance(r, Rejection)
        STATS["steps"] += 1
        assert got_ok == exp_ok, f"kernel {'accepted' if got_ok else r} but reference says {exp_ok}: {json.dumps(cmd)}"
        if not got_ok:
            STATS["rejected"] += 1
            return
        STATS["noop" if not r else "applied"] += 1
        self.hist.append(cmd)
        for e in r:
            STATS["ev:" + e["e"]] += 1
            if e["e"] == "Admitted":  # frozen means no admission
                a = self.s["actions"][e["action"]]
                assert not pre_frozen[0] and not pre_frozen[1][a["provider"]], "admission while frozen"
            if e["e"] == "ResultReceived" and e["disp"] == "PUBLISHED":  # I04: snapshot == current versions
                snap = self.s["actions"][e["action"]]["lease"]["snap"]
                assert snap == {k: pre_ver["p/" + k] for k in snap}, ("published with stale snapshot", snap, pre_ver)
            if e["e"] == "Promoted":  # I05: contract independently satisfied
                assert len(self.ref.passers(e["version"], e["artifact"])) >= self.ref.contract[0]
        charged = {e["action"] for e in r if e["e"] == "Charged" and e["bucket"] == "liab"}
        for k, lv in pre_liab.items():  # no liability disappears without a reconcile/settle event
            if not self.s["actions"][k]["liab"]:
                assert k in charged, f"liability of {k} vanished without a reconcile event"
        compare(self)

    @invariant()
    def invariants(self):
        assert not Kernel.audit(self.s), Kernel.audit(self.s)
        assert ledger_ok(self.s), "ledger inequality violated while admissions are not frozen"
        keys = Counter()  # I03: at most one PUBLISHED result per (task, version)
        for a in self.s["actions"].values():
            if a["published"]:
                keys[(a["ikey"], json.dumps(a["lease"]["snap"], sort_keys=True))] += 1
        assert all(n == 1 for n in keys.values()) and len(keys) == len(self.s["published"])

    # ---- state-directed generation (generation only; the reference model decides what is correct)
    def ids(self, *statuses):
        return sorted(k for k, a in self.s["actions"].items() if a["status"] in statuses)

    @initialize()
    def seed_versions(self):
        self.run_cmd(bump("claim", "c", claim("t0")))
        self.run_cmd(bump("model", "m", {"v": 0}))
        self.run_cmd(adm("set_contract", claim="c", min_passes=1, family_diff=False))

    def new_work(self, data):
        d = data.draw
        fresh = [i for i in AIDS if i not in self.s["actions"]]
        aid = d(st.sampled_from(fresh if fresh and d(st.integers(0, 9)) else AIDS))
        kind = d(st.sampled_from(["work", "work", "work", "verification", "management"]))
        kw = {}
        if kind == "work" and d(st.booleans()):
            kw["needs_verification"] = v(30)
        if kind == "verification":
            done = self.ids("RESULT_RECEIVED", "SETTLED", "COMPLETED")
            if done and d(st.integers(0, 3)):
                kw["finishing_for"] = d(st.sampled_from(done))
        if d(st.integers(0, 3)) == 0:
            kw["assumption"] = d(st.sampled_from(["h1", "h2"]))
        if d(st.integers(0, 3)) == 0:
            kw["deadline"] = d(st.sampled_from([8, 20, 60]))
        self.run_cmd(propose(aid, intent=d(st.sampled_from(INTENTS)), provider=d(st.sampled_from(["pa", "pa", "pu", "pv"])),
                             branch=d(st.sampled_from(["b1", "b2", "x1"])), kind=kind,
                             inputs=d(st.sampled_from([[], [], ["model:m"], ["claim:c"], ["claim:c", "model:m"]])),
                             who=d(st.sampled_from(["pol", "pol", "pol", "pol2"])), **kw))

    def advance_one(self, data):
        """Take the next lifecycle step of a random live action, with fault variants."""
        d = data.draw
        live = [k for k, a in self.s["actions"].items() if a["status"] not in ("COMPLETED", "EXPIRED", "REJECTED", "CANCELLED")]
        if not live:
            return self.new_work(data)
        aid = d(st.sampled_from(sorted(live)))
        a = self.s["actions"][aid]
        stt, L = a["status"], a["lease"]
        n = d(st.sampled_from([0, 10, 30, 100, 130, 900]))
        pick = d(st.integers(0, 9))
        if stt == "PROPOSED":
            cmd = admit(aid, who=d(st.sampled_from(["pol", "pol", "pol", "pol2", "op"]))) if pick < 8 else cancel(aid)
        elif stt == "ADMITTED":
            cmd = (dispatch(aid, holder=d(st.sampled_from(["w1", "w2", "w1", "v1"])), ttl=d(st.sampled_from([1, 5, 50])))
                   if pick < 7 else (cancel(aid) if pick < 9 else expire(aid)))
        elif stt == "DISPATCHED":
            if L["snap"] and d(st.integers(0, 4)) == 0:  # an input changes while the work is in flight
                obj = d(st.sampled_from(sorted(L["snap"])))
                kind_, name_ = obj.split(":")
                n_ = d(st.integers(0, 3))
                self.run_cmd(bump(kind_, name_, claim(f"t{n_}") if kind_ == "claim" else {"v": n_}, who="au" if kind_ == "claim" else "root"))
            fault = d(st.sampled_from(["ok", "ok", "ok", "gen", "who", "hash"]))
            gen, who = L["gen"], L["holder"]
            if fault == "gen":
                gen = max(0, gen + d(st.sampled_from([-1, 1])))
            if fault == "who":
                who = "w2" if who == "w1" else "w1"
            h = d(st.sampled_from(["h1", "h2", "h3"])) + ("x" if fault == "hash" else "")
            if a["cancel"] and pick < 6:
                cmd = confirm_stopped(aid, v(n))
            elif pick < 6:
                cmd = report(aid, gen=gen, h=h, who=who)
            else:
                cmd = [ambiguous, cancel, expire, lambda x: confirm_stopped(x, v(n))][pick - 6](aid)
        elif stt == "RESULT_RECEIVED":
            cmd = settle(aid, v(n)) if pick < 7 else (ambiguous(aid) if pick < 9 else report(aid, h="h2"))
        elif stt == "RECONCILING":
            cmd = reconcile(aid, v(n)) if pick < 7 else report(aid, gen=L["gen"], h="late", who=L["holder"])
        else:  # SETTLED
            cmd = c("complete", "op", "c_op", action=aid) if pick < 7 else settle(aid, v(n))
        self.run_cmd(cmd)

    def gen_of(self, aid):
        a = self.s["actions"].get(aid)
        return a["lease"]["gen"] if a and a["lease"] else 1

    def verification_step(self, data):
        d = data.draw
        cur = self.s["versions"]["p/claim:c"]["n"]
        bound = sorted(h for h, A in self.s["artifacts"].items() if A["snap"].get("claim:c") == cur)
        fresh = [i for i in AIDS if i not in self.s["actions"]]
        if not bound and fresh and d(st.integers(0, 3)):  # mini-flow: produce an artifact bound to the current claim version
            aid, h = fresh[0], d(st.sampled_from(["h1", "h2", "h3"]))
            for cmd in (propose(aid, intent="vf" + aid, provider="pv", inputs=["claim:c"]), admit(aid), dispatch(aid, holder="w1", ttl=50),
                        report(aid, gen=self.gen_of(aid), h=h, who="w1")):
                self.run_cmd(cmd)
            bound = sorted(h for h, A in self.s["artifacts"].items() if A["snap"].get("claim:c") == cur)
        if not self.s["artifacts"]:
            return self.new_work(data)
        art = d(st.sampled_from(bound if bound and d(st.integers(0, 4)) else sorted(self.s["artifacts"])))
        if d(st.integers(0, 2)):
            self.run_cmd(verify("c", max(cur + d(st.sampled_from([0, 0, 0, -1])), 1), art,
                                who=d(st.sampled_from(["v1", "v2", "v3", "v2", "rv"])),
                                verdict=d(st.sampled_from(["pass", "pass", "fail"]))))
        elif d(st.integers(0, 5)):
            self.run_cmd(promote("c", cur, art, who=d(st.sampled_from(["rv", "rv", "rv", "v1"]))))
        else:
            self.run_cmd(c("retract_claim", "rv", "c_rv", claim="c"))

    def structural(self, data):
        d = data.draw
        k = d(st.integers(0, 8))
        if k == 0:
            kind = d(st.sampled_from(["claim", "model"]))
            n = d(st.integers(0, 3))
            content = claim(f"t{n}", ["A"] if n % 2 else []) if kind == "claim" else {"v": n}
            self.run_cmd(bump(kind, "c" if kind == "claim" else "m", content, who=d(st.sampled_from(["au", "au", "root", "pol"]))))
        elif k == 1:
            who = d(st.sampled_from(["root", "root", "rv"]))
            self.run_cmd(c("set_contract", who, f"c_{who}" if who != "root" else "root@p", claim="c",
                           min_passes=d(st.sampled_from([1, 2])), family_diff=d(st.booleans())))
        elif k == 2:
            self.run_cmd(adm("set_limits", limits=v(d(st.sampled_from([100, 250, 400, 600, 600, 800]))),
                             floor=v(d(st.sampled_from([0, 50, 100])))))
        elif k == 3:
            self.run_cmd(adm("resolve_freeze", scope=d(st.sampled_from(["project", "pa", "pu", "pv"]))))
        elif k == 4:
            self.run_cmd({"type": "recover_ambiguous", "principal": ROOT})
        elif k == 5 and self.hist:
            self.run_cmd(copy.deepcopy(d(st.sampled_from(self.hist))))  # duplicate / reordered / late delivery
        elif k == 7:
            held = sorted(x for x, a in self.s["actions"].items() if a["fin"])
            self.run_cmd(adm("release_finishing", action=d(st.sampled_from(held or AIDS))))
        elif k == 6 and self.hist:
            old = copy.deepcopy(d(st.sampled_from(self.hist)))
            if "project" in old:
                old["project"] = "other"
                self.run_cmd(old)
        else:
            self.run_cmd(tick(self.s["clock"] + d(st.sampled_from([1, 3, 10, 20]))))

    @rule(data=st.data())
    def propose_a(self, data):
        self.new_work(data)

    @rule(data=st.data())
    def propose_b(self, data):
        self.new_work(data)

    @rule(data=st.data())
    def advance_a(self, data):
        self.advance_one(data)

    @rule(data=st.data())
    def advance_b(self, data):
        self.advance_one(data)

    @rule(data=st.data())
    def advance_c(self, data):
        self.advance_one(data)

    @rule(data=st.data())
    def advance_d(self, data):
        self.advance_one(data)

    @rule(data=st.data())
    def advance_e(self, data):
        self.advance_one(data)

    @rule(data=st.data())
    def advance_f(self, data):
        self.advance_one(data)

    @rule(data=st.data())
    def verification_b(self, data):
        self.verification_step(data)

    @rule(data=st.data())
    def verification_(self, data):
        self.verification_step(data)

    @rule(data=st.data())
    def structural_(self, data):
        self.structural(data)

    @rule(k=st.sampled_from([1, 3, 10, 20]))
    def tick_(self, k):
        self.run_cmd(tick(self.s["clock"] + k))


KernelMachine.TestCase.settings = settings(
    max_examples=EXAMPLES, stateful_step_count=STEPS, deadline=None, database=None, print_blob=True,
    phases=(Phase.generate,) if os.environ.get("KERNEL_NO_SHRINK") else tuple(Phase),  # no shrinking in mutation runs
    suppress_health_check=list(HealthCheck))
TestKernelStateful = KernelMachine.TestCase


def test_zz_report_stateful_counts():
    """Runs after the machine (alphabetical order): persist the counters for the implementation notes."""
    STATS["seconds"] = round(time.time() - START, 1)
    os.makedirs("/tmp/qmp_kernel_stats", exist_ok=True)
    with open("/tmp/qmp_kernel_stats/stateful.json", "w") as f:
        json.dump(dict(STATS, max_examples=EXAMPLES, step_count=STEPS), f, indent=1, sort_keys=True)
    print("STATEFUL", dict(STATS))
