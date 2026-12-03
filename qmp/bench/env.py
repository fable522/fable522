"""Event-driven environment. Owns the latent world; a policy only receives observations.

Policy protocol (in-process object or an isolated proxy with the same methods):
    init(msg: dict) -> None          msg = public spec + public structure + opaque run id
    decide(obs: dict) -> list        actions:
        ("work", d, m, slot|None) ("probe", p, slot|None) ("verify", d, v, slot|None)
        ("accept", d) ("retract", d) ("stop",)
"""
import heapq

from .families import public_spec
from .rng import u
from .world import make_world, prem_ok, eps_true

TOL = 1e-9


class Env:
    def __init__(self, fam: dict, key: bytes, ctrl_model: str = "code", run_id: str = "run"):
        self.fam = fam
        self.key = key
        self.w = make_world(fam, key)
        self.ctrl_model = ctrl_model
        self.run_id = run_id
        f = fam
        self.W, self.V, self.T, self.B = f["W"], f["V"], f["T"], f["B"]
        self.t = 0
        self.spent = 0.0
        self.reserved = 0.0
        self.ctrl_spent = 0.0
        self.slot_busy = [False] * self.W
        self.slot_last = [None] * self.W
        self.vbusy = 0
        self.heap = []
        self.seq = 0
        nd = len(self.w.dirs)
        self.stage = [0] * nd
        self.flaws = [[] for _ in range(nd)]
        self.work_busy = [False] * nd
        self.work_attempt = {}
        self.ready = [False] * nd
        self.passes = [0] * nd
        self.ver_n = {}
        self.accepted = {}
        self.ever_accepted_invalid = 0
        self.n_retract = 0
        self.pstatus = [None] * len(self.w.q)
        self.probe_busy = [False] * len(self.w.q)
        self.probe_n = [0] * len(self.w.q)
        self.human_used = 0
        self.sub_done = {}
        self.cost_now = [m["cost"] for m in f["models"]]
        self.events = []
        self.counts = dict(work=0, probe=0, verify=0, timeout=0, rejected=0, reuse=0, decisions=0)
        self.first_valid_t = None
        sched = []
        for ev in f.get("events", []):
            if ev[0] == "price":
                sched.append((ev[1], "price", ev[2], ev[3]))
        for m, md in enumerate(f["models"]):
            if md.get("avail_from", 0) > 0:
                sched.append((md["avail_from"], "avail", m, True))
        for p, tr in self.w.forced:
            sched.append((tr, "refuted", p, None))
        self.sched = sorted(sched)
        self.trace = None

    # ------------------------------------------------------------------ helpers
    def model_avail(self, m):
        return self.t >= self.fam["models"][m].get("avail_from", 0)

    def vtype(self, d):
        flawed = any(self.flaws[d])
        if flawed:
            return "cm" if u(self.key, "cm", d) < self.w.lat["kappa"] else "nc"
        return "valid" if prem_ok(self.w, d) else "prem"

    def valid(self, d):
        return (not any(self.flaws[d])) and prem_ok(self.w, d)

    def _free_slot(self, pref):
        if pref is not None and 0 <= pref < self.W and not self.slot_busy[pref]:
            return pref
        for i in range(self.W):
            if not self.slot_busy[i]:
                return i
        return None

    def _reject(self, a, why):
        self.counts["rejected"] += 1
        self.events.append(("rejected", tuple(a), why))

    def _admit(self, cost, dur):
        return self.t + dur <= self.T and self.spent + self.reserved + cost <= self.B + TOL

    def _push(self, dur, kind, payload, cost, slot, uses_v):
        self.reserved += cost
        self.slot_busy[slot] = True
        if uses_v:
            self.vbusy += 1
        self.seq += 1
        heapq.heappush(self.heap, (self.t + dur, self.seq, kind, payload, cost, slot, uses_v, self.t))

    # ------------------------------------------------------------------ actions
    def work_cost(self, d, m, slot):
        x = self.w.dirs[d]
        j = self.stage[d] + 1
        if j == 1 and x.subtask is not None and x.subtask in self.sub_done:
            return self.fam["structure"].get("reuse_cost", 0.1), 1, True
        md = self.fam["models"][m]
        c = self.cost_now[m]
        if j >= 2 and self.slot_last[slot] != ("work", d, j - 1):
            c += self.fam["reload"] * (j - 1)
        return c, md["dur"], False

    def act(self, a):
        kind = a[0]
        if kind == "work":
            _, d, m, pref = a
            if not (0 <= d < len(self.w.dirs)) or not self.w.dirs[d].visible or self.ready[d] or self.work_busy[d]:
                return self._reject(a, "state")
            if not (0 <= m < len(self.fam["models"])) or not self.model_avail(m):
                return self._reject(a, "model")
            slot = self._free_slot(pref)
            if slot is None:
                return self._reject(a, "slot")
            cost, dur, reuse = self.work_cost(d, m, slot)
            if not self._admit(cost, dur):
                return self._reject(a, "budget_or_deadline")
            self.work_busy[d] = True
            j = self.stage[d] + 1
            self.slot_last[slot] = ("work", d, j)
            self._push(dur, "work", (d, m, j, reuse), cost, slot, False)
            self.counts["work"] += 1
        elif kind == "probe":
            _, p, pref = a
            if not (0 <= p < len(self.w.q)) or self.pstatus[p] is not None or self.probe_busy[p]:
                return self._reject(a, "state")
            slot = self._free_slot(pref)
            if slot is None:
                return self._reject(a, "slot")
            pr = self.fam["probe"]
            if not self._admit(pr["cost"], pr["dur"]):
                return self._reject(a, "budget_or_deadline")
            self.probe_busy[p] = True
            self.slot_last[slot] = ("probe", p)
            self._push(pr["dur"], "probe", (p,), pr["cost"], slot, False)
            self.counts["probe"] += 1
        elif kind == "verify":
            _, d, v, pref = a
            if not (0 <= d < len(self.w.dirs)) or not self.ready[d] or not (0 <= v < len(self.fam["verifiers"])):
                return self._reject(a, "state")
            vd = self.fam["verifiers"][v]
            if vd["human"] and self.human_used >= self.fam["human_cap"]:
                return self._reject(a, "human_cap")
            if self.vbusy >= self.V:
                return self._reject(a, "vslot")
            slot = self._free_slot(pref)
            if slot is None:
                return self._reject(a, "slot")
            if not self._admit(vd["cost"], vd["dur"]):
                return self._reject(a, "budget_or_deadline")
            if vd["human"]:
                self.human_used += 1
            self.slot_last[slot] = ("verify", d, v)
            self._push(vd["dur"], "verify", (d, v), vd["cost"], slot, True)
            self.counts["verify"] += 1
        elif kind == "accept":
            d = a[1]
            if 0 <= d < len(self.w.dirs) and self.ready[d] and self.passes[d] >= 1 and d not in self.accepted:
                self.accepted[d] = self.t
                if self.valid(d):
                    if self.first_valid_t is None:
                        self.first_valid_t = self.t
                else:
                    self.ever_accepted_invalid += 1
            else:
                self._reject(a, "accept_contract")
        elif kind == "retract":
            d = a[1]
            if d in self.accepted:
                del self.accepted[d]
                self.n_retract += 1
        else:
            self._reject(a, "unknown")

    # ------------------------------------------------------------------ completion
    def complete(self, item):
        ft, _, kind, payload, cost, slot, uses_v, t0 = item
        self.reserved -= cost
        self.spent += cost
        self.slot_busy[slot] = False
        if uses_v:
            self.vbusy -= 1
        key = self.key
        if kind == "work":
            d, m, j, reuse = payload
            self.work_busy[d] = False
            n = self.work_attempt.get((d, j), 0)
            self.work_attempt[(d, j)] = n + 1
            if u(key, "fault", "work", d, j, n) < self.fam["fault"]:
                self.counts["timeout"] += 1
                self.events.append(("timeout", "work", d, slot))
                return
            x = self.w.dirs[d]
            if reuse:
                flaw = self.sub_done[x.subtask]
                self.counts["reuse"] += 1
            elif j == 1 and x.subtask is not None:
                flaw = u(key, "flawsub", x.subtask) < eps_true(self.w, m, t0)
                self.sub_done.setdefault(x.subtask, flaw)
            else:
                flaw = u(key, "flaw", d, j) < eps_true(self.w, m, t0)
            self.flaws[d].append(flaw)
            self.stage[d] = j
            c = self.w.cls[x.claim]
            sig = 1 if u(key, "sig", d, j) < self.w.lat["theta"][c][j - 1] else 0
            self.events.append(("work", d, j, sig, m, slot, bool(reuse)))
            if j == x.K:
                self.ready[d] = True
                ch = self.w.child_of.get(d)
                if ch is not None and not self.w.dirs[ch].visible:
                    self.w.dirs[ch].visible = True
                    self.events.append(("reveal", self.w.public_dir(ch)))
        elif kind == "probe":
            (p,) = payload
            self.probe_busy[p] = False
            n = self.probe_n[p]
            self.probe_n[p] += 1
            if u(key, "fault", "probe", p, n) < self.fam["fault"]:
                self.counts["timeout"] += 1
                self.events.append(("timeout", "probe", p, slot))
                return
            pr = self.w.lat["probe"]
            x = u(key, "probe", p, n)
            if self.pstatus[p] is not None:      # resolved meanwhile (e.g. public retraction)
                out = self.pstatus[p]
            elif self.w.z[p] == 0:
                out = "refuted" if x < pr["r"] else "inconclusive"
            else:
                out = "proved" if x < pr["s"] else "inconclusive"
            if out != "inconclusive":
                self.pstatus[p] = out
            self.events.append(("probe", p, out))
        elif kind == "verify":
            d, v = payload
            n = self.ver_n.get((d, v), 0)
            self.ver_n[(d, v)] = n + 1
            if u(key, "fault", "verify", d, v, n) < self.fam["fault"]:
                self.counts["timeout"] += 1
                self.events.append(("timeout", "verify", d, slot))
                return
            vd = self.w.lat["verifiers"][v]
            ty = self.vtype(d)
            x = u(key, "ver", d, v, n)
            if ty == "valid":
                ok = x >= vd["beta"]
            elif ty == "nc":
                ok = x < vd["alpha_nc"]
            elif ty == "cm":
                ok = (u(key, "U", d) if not vd["human"] else x) < vd["alpha_cm"]
            else:
                ok = (u(key, "Up", d, vd["family"]) if not vd["human"] else x) < vd["alpha_prem"]
            self.passes[d] += int(ok)
            self.events.append(("verify", d, v, bool(ok)))

    def _apply_sched(self):
        while self.sched and self.sched[0][0] <= self.t:
            ts, kind, a, b = self.sched.pop(0)
            if kind == "price":
                self.cost_now[a] = b
                self.events.append(("price", a, b))
            elif kind == "avail":
                self.events.append(("avail", a))
            elif kind == "refuted":
                self.pstatus[a] = "refuted"
                self.events.append(("premise_refuted", a))

    def obs(self, final=False):
        o = dict(t=self.t, budget_left=self.B - self.spent - self.reserved, spent=self.spent,
                 free_slots=[(i, self.slot_last[i]) for i in range(self.W) if not self.slot_busy[i]],
                 free_v=self.V - self.vbusy, human_left=self.fam["human_cap"] - self.human_used,
                 prices=list(self.cost_now), avail=[self.model_avail(m) for m in range(len(self.fam["models"]))],
                 events=self.events, final=final)
        self.events = []
        return o

    def init_msg(self):
        return dict(spec=public_spec(self.fam), run_id=self.run_id,
                    directions=[self.w.public_dir(d) for d in range(len(self.w.dirs)) if self.w.dirs[d].visible],
                    premises=[dict(id=p, q=q) for p, q in enumerate(self.w.q)])

    def ctrl_charge(self):
        f = self.fam
        if self.ctrl_model == "code":
            return f["ctrl_code"]
        if self.ctrl_model == "llm":
            return f["ctrl_llm"]
        if self.ctrl_model == "llm_plan":
            n_open = sum(1 for x in self.w.dirs if x.visible and not self.ready[x.id])
            return f["ctrl_llm"] * (1.0 + n_open / 20.0)
        if self.ctrl_model == "free":
            return 0.0
        raise ValueError(self.ctrl_model)

    # ------------------------------------------------------------------ main loop
    def run(self, policy, max_calls=100000):
        policy.init(self.init_msg())
        idle = 0
        stopping = False
        end_reason = "deadline"
        calls = 0
        while True:
            self._apply_sched()
            if self.t >= self.T:
                break
            if not stopping:
                ch = self.ctrl_charge()
                if self.spent + self.reserved + ch > self.B + TOL:
                    end_reason = "ctrl_budget"
                    stopping = True
                else:
                    self.spent += ch
                    self.ctrl_spent += ch
                    o = self.obs()
                    acts = policy.decide(o)
                    calls += 1
                    self.counts["decisions"] += 1
                    if self.trace is not None:
                        self.trace.append((o, acts))
                    n_before = len(self.heap)
                    for a in acts:
                        if a[0] == "stop":
                            stopping = True
                            end_reason = "stop"
                        else:
                            self.act(a)
                    progressed = len(self.heap) > n_before
                    if not self.heap:
                        if stopping:
                            break
                        idle = 0 if progressed else idle + 1
                        if idle >= 2 and not (self.sched and self.sched[0][0] < self.T):
                            end_reason = "idle"
                            break
                        if idle >= 2:   # nothing to do until a scheduled public event
                            self.t = self.sched[0][0]
                            idle = 0
                        continue
                    if calls > max_calls:
                        end_reason = "max_calls"
                        break
            if not self.heap:
                break
            nxt = self.heap[0][0]
            if self.sched and self.sched[0][0] < nxt and not stopping:
                self.t = self.sched[0][0]
                continue
            self.t = nxt
            while self.heap and self.heap[0][0] <= self.t:
                self.complete(heapq.heappop(self.heap))
        # in-flight work at the horizon is charged and produces nothing
        while self.heap:
            it = heapq.heappop(self.heap)
            self.reserved -= it[4]
            self.spent += it[4]
        # final acceptance/retraction opportunity (no new work)
        o = self.obs(final=True)
        acts = policy.decide(o)
        if self.trace is not None:
            self.trace.append((o, acts))
        for a in acts:
            if a[0] in ("accept", "retract"):
                self.act(a)
        return self.score(end_reason)

    # ------------------------------------------------------------------ evaluator
    def score(self, end_reason=""):
        f = self.fam
        v = f["classes"]["v"]
        top = len(v) - 1
        by_claim = {}
        n_invalid = 0
        for d in self.accepted:
            if self.valid(d):
                by_claim.setdefault(self.w.dirs[d].claim, []).append(d)
            else:
                n_invalid += 1
        value = sum(v[self.w.cls[k]] for k in by_claim)
        dups = sum(len(ds) - 1 for ds in by_claim.values())
        S = value - f["pen"] * n_invalid - f["dup"] * dups
        jack_capt = sum(1 for k in by_claim if self.w.cls[k] == top)
        jack_avail = len({x.claim for x in self.w.dirs if self.w.cls[x.claim] == top and prem_ok(self.w, x.id)})
        return dict(score=S, value=value, n_valid_claims=len(by_claim), n_invalid=n_invalid, dups=dups,
                    ever_invalid=self.ever_accepted_invalid, retracts=self.n_retract,
                    spent=self.spent, ctrl_spent=self.ctrl_spent, budget=self.B,
                    jack_capt=jack_capt, jack_avail=jack_avail, first_valid_t=self.first_valid_t,
                    end_t=self.t, end_reason=end_reason, **self.counts)
