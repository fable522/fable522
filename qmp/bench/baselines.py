"""Competing controllers. Every candidate uses the same PolicyState, the same locality-aware slot choice and
the same public information; only decision rules differ. Labels describe what each actually does."""
import math

from .policy_base import Policy


def slot_for(r, free):
    return r["last_slot"] if r["last_slot"] in free else free[0]


def commit(s, d, m=None, v=None):
    """Myopic value of finishing d with model m and one verification v, accepting on pass: (gain, cost)."""
    r = s.dirs[d]
    f = s.spec
    left = r["K"] - r["stage"]
    m = s.cheapest_model() if m is None else m
    eps = s.models[m]["eps"]
    rho_p = s.prem_factor(d)
    rho_f = s.noflaw_past(d) * (1 - eps) ** left
    vs = [v] if v is not None else range(len(s.vers))
    best = (-math.inf, 1.0, 0)
    vb = s.vbar(d)
    for vv in vs:
        vd = s.vers[vv]
        if vd["human"] and s.human_left <= 0:
            continue
        pri = s.type_prior(d, rho_p, rho_f)
        pfa = pri["nc"] * vd["alpha_nc"] + pri["cm"] * vd["alpha_cm"] + pri["prem"] * vd["alpha_prem"]
        gain = pri["valid"] * (1 - vd["beta"]) * vb - f["pen"] * pfa
        cost = left * s.prices[m] + vd["cost"]
        if best[0] == -math.inf or gain / cost > best[0] / best[1]:
            best = (gain, cost, vv)
    return best


class RANDOM(Policy):
    name = "RANDOM"

    def act(self, obs):
        s, rng = self.s, self.rng
        free = [sl for sl, _ in s.free_slots]
        acts, fv = [], s.free_v
        for d, r in s.dirs.items():
            if r["ready"] and not r["accepted"] and any(ok for _, ok in r["ver"]):
                acts.append(("accept", d))
        rng.shuffle(free)
        for sl in free:
            x = rng.random()
            ready = [d for d, r in s.dirs.items() if r["ready"] and not r["accepted"] and s.vbusy.get(d, 0) == 0]
            if x < 0.2 and ready and fv > 0:
                acts.append(("verify", rng.choice(ready), rng.randrange(len(s.vers)), sl))
                fv -= 1
                continue
            prem = [p for p, pr in s.prem.items() if pr["status"] is None and not pr["busy"]]
            if x < 0.3 and prem:
                acts.append(("probe", rng.choice(prem), sl))
                continue
            opn = [d for d, r in s.dirs.items() if not r["ready"] and not r["busy"]]
            if opn:
                d = rng.choice(opn)
                s.dirs[d]["busy"] = True
                ms = [m for m in range(len(s.models)) if s.avail[m]]
                acts.append(("work", d, rng.choice(ms), sl))
        return acts


class FIFO(Policy):
    """Plain queue: directions in id order, cheapest model, verify once with the cheapest verifier, accept on
    pass, drop on fail, retry timeouts. No probes, no reprioritisation."""
    name = "FIFO"

    def act(self, obs):
        s = self.s
        free = [sl for sl, _ in s.free_slots]
        acts, fv = [], s.free_v
        m, v = s.cheapest_model(), s.cheapest_verifier()
        for d, r in sorted(s.dirs.items()):
            if r["ready"] and not r["accepted"] and not r["dropped"] and s.vbusy.get(d, 0) == 0:
                if any(ok for _, ok in r["ver"]):
                    acts.append(("accept", d))
                elif r["ver"]:
                    r["dropped"] = True
                elif free and fv > 0 and s.vers[v]["cost"] <= s.budget_left:
                    acts.append(("verify", d, v, free.pop(0)))
                    fv -= 1
        for d, r in sorted(s.dirs.items()):
            if not free:
                break
            if r["ready"] or r["busy"] or r["dropped"] or s.prices[m] > s.budget_left:
                continue
            sl = slot_for(r, free)
            free.remove(sl)
            acts.append(("work", d, m, sl))
        return acts


class REF_FIFO(Policy):
    """Exactly the single-slot reference policy of world_model.md Section 8 (for simulator cross-checks)."""
    name = "REF_FIFO"
    probe_first = False

    def setup(self):
        self.idx = 0
        self.order = sorted(self.s.dirs)
        self.pidx = 0

    def _work_ok(self, d, m):
        s = self.s
        r = s.dirs[d]
        j = r["stage"] + 1
        last = s.free_slots[0][1] if s.free_slots else None
        cost = s.prices[m]
        if j == 1 and r.get("subtask") is not None and r["subtask"] in s.sub_done:
            return s.spec["structure"].get("reuse_cost", 0.1) <= s.budget_left + 1e-9 and s.t + 1 <= s.T
        if j >= 2 and tuple(last or ()) != ("work", d, j - 1):
            cost += s.spec["reload"] * (j - 1)
        return cost <= s.budget_left + 1e-9 and s.t + s.models[m]["dur"] <= s.T

    def act(self, obs):
        s = self.s
        if not s.free_slots:
            return []
        out = []
        if self.probe_first:
            pc = s.spec["probe"]
            while self.pidx < len(s.prem):
                p = sorted(s.prem)[self.pidx]
                if s.prem[p]["busy"]:
                    return []
                if s.prem[p].get("_done"):
                    self.pidx += 1
                    continue
                if s.prem[p]["status"] is None and pc["cost"] <= s.budget_left + 1e-9 and s.t + pc["dur"] <= s.T:
                    s.prem[p]["_done"] = True
                    return [("probe", p, 0)]
                s.prem[p]["_done"] = True
                self.pidx += 1
        m = min(range(len(s.models)), key=lambda i: (s.prices[i], i))
        v = s.cheapest_verifier()
        while self.idx < len(self.order):
            d = self.order[self.idx]
            r = s.dirs[d]
            if r["busy"] or s.vbusy.get(d, 0) > 0:
                return out
            if self.probe_first and any(s.prem[p]["status"] == "refuted" for p in r["S"]):
                self.idx += 1
                continue
            if not r["ready"]:
                if self._work_ok(d, m):
                    return out + [("work", d, m, 0)]
                self.idx += 1
                continue
            if not r["ver"]:
                vd = s.vers[v]
                if vd["cost"] <= s.budget_left + 1e-9 and s.t + vd["dur"] <= s.T:
                    return out + [("verify", d, v, 0)]
                self.idx += 1
                continue
            if r["ver"][-1][1]:
                out.append(("accept", d))
                r["accepted"] = True
            self.idx += 1
        return out + [("stop",)]


class REF_PROBEFIRST(REF_FIFO):
    name = "REF_PROBEFIRST"
    probe_first = True


class GREEDY(Policy):
    """Myopic density: posterior commit value / remaining cost; cheapest model; best single verifier; accept on pass."""
    name = "GREEDY"
    defaults = dict(min_density=0.0)
    space = dict(min_density=[0.0, 0.05, 0.15, 0.3])

    def act(self, obs):
        s = self.s
        free = [sl for sl, _ in s.free_slots]
        acts, fv = [], s.free_v
        for d, r in s.dirs.items():
            if r["ready"] and not r["accepted"] and not r["dropped"] and s.vbusy.get(d, 0) == 0:
                if any(ok for _, ok in r["ver"]):
                    acts.append(("accept", d))
                elif r["ver"]:
                    r["dropped"] = True
                elif free and fv > 0:
                    g, c, v = commit(s, d)
                    if s.vers[v]["cost"] <= s.budget_left:
                        acts.append(("verify", d, v, free.pop(0)))
                        fv -= 1
        cand = []
        for d, r in s.dirs.items():
            if r["ready"] or r["busy"] or r["dropped"]:
                continue
            g, c, v = commit(s, d)
            if g > 0 and g / c > self.p["min_density"]:
                cand.append((g / c, d))
        m = s.cheapest_model()
        for _, d in sorted(cand, reverse=True):
            if not free or s.prices[m] > s.budget_left:
                break
            sl = slot_for(s.dirs[d], free)
            free.remove(sl)
            acts.append(("work", d, m, sl))
        return acts


class STRONG(Policy):
    """Strongest-capable: lowest-flaw model, two verifications from different families, accept after two passes."""
    name = "STRONG"

    def act(self, obs):
        s = self.s
        free = [sl for sl, _ in s.free_slots]
        acts, fv = [], s.free_v
        order = sorted(range(len(s.vers)), key=lambda v: (s.vers[v]["alpha_nc"] + s.vers[v]["alpha_cm"], s.vers[v]["cost"]))
        for d, r in s.dirs.items():
            if not r["ready"] or r["accepted"] or r["dropped"] or s.vbusy.get(d, 0):
                continue
            passes = [v for v, ok in r["ver"] if ok]
            if any(not ok for _, ok in r["ver"]):
                r["dropped"] = True
            elif len(passes) >= min(2, len(s.vers)):
                acts.append(("accept", d))
            elif free and fv > 0:
                fams = {s.vers[v]["family"] for v in passes}
                nxt = [v for v in order if s.vers[v]["family"] not in fams and (not s.vers[v]["human"] or s.human_left > 0)]
                if nxt and s.vers[nxt[0]]["cost"] <= s.budget_left:
                    acts.append(("verify", d, nxt[0], free.pop(0)))
                    fv -= 1
                elif not nxt and passes:
                    acts.append(("accept", d))
        ms = [m for m in range(len(s.models)) if s.avail[m]]
        m = min(ms, key=lambda i: (s.models[i]["eps"], s.prices[i]))
        cand = sorted(((commit(s, d, m)[0] / commit(s, d, m)[1], d) for d, r in s.dirs.items()
                       if not (r["ready"] or r["busy"] or r["dropped"])), reverse=True)
        for val, d in cand:
            if not free or val <= 0 or s.prices[m] > s.budget_left:
                break
            sl = slot_for(s.dirs[d], free)
            free.remove(sl)
            acts.append(("work", d, m, sl))
        return acts


class SINGLE_AGENT(Policy):
    """A sequential agent with LLM-like noisy judgement: one worker slot, keeps focus (anchoring threshold),
    checks the focus direction's doubtful premise, verifies once, accepts on pass. Charged as LLM control."""
    name = "SINGLE_AGENT"
    ctrl = "llm"
    defaults = dict(noise=0.3, switch=2.0, doubt=0.6)
    space = dict(noise=[0.3], switch=[1.2, 2.0, 3.0], doubt=[0.4, 0.6, 0.8])

    def setup(self):
        self.focus = None

    def perceived(self, d):
        r = self.s.dirs[d]
        g, c, v = commit(self.s, d)
        noise = math.exp(self.p["noise"] * _gauss(self.s.run_id, d, r["stage"]))
        return g * noise / c

    def act(self, obs):
        s = self.s
        free = [sl for sl, _ in s.free_slots if sl == 0]
        if not free:
            return []
        acts = []
        for d, r in s.dirs.items():
            if r["ready"] and not r["accepted"] and not r["dropped"] and any(ok for _, ok in r["ver"]):
                acts.append(("accept", d))
        for d, r in s.dirs.items():
            if r["ready"] and not r["accepted"] and not r["dropped"] and s.vbusy.get(d, 0) == 0:
                if r["ver"]:
                    r["dropped"] = True
                    continue
                g, c, v = commit(s, d)
                if g > 0 and s.free_v > 0:
                    return acts + [("verify", d, v, 0)]
                r["dropped"] = True
        opn = [d for d, r in s.dirs.items() if not r["ready"] and not r["dropped"] and not r["busy"]]
        if not opn:
            return acts
        scores = {d: self.perceived(d) for d in opn}
        best = max(opn, key=lambda d: scores[d])
        f = self.focus
        if f not in scores or scores[f] <= 0 or scores[best] > self.p["switch"] * max(scores[f], 1e-9):
            f = self.focus = best if scores[best] > 0 else None
        if f is None:
            return acts
        for p in s.dirs[f]["S"]:
            pr = s.prem[p]
            if pr["status"] is None and not pr["busy"] and pr["n_inc"] == 0 and s.q_post(p) < self.p["doubt"]:
                return acts + [("probe", p, 0)]
        if any(s.prem[p]["status"] == "refuted" for p in s.dirs[f]["S"]):
            s.dirs[f]["dropped"] = True
            self.focus = None
            return acts
        return acts + [("work", f, s.cheapest_model(), 0)]


def _gauss(run_id, *key):
    import hashlib
    h = hashlib.sha256(repr((run_id,) + key).encode()).digest()
    u1 = (int.from_bytes(h[:8], "big") + 0.5) / 2 ** 64
    u2 = (int.from_bytes(h[8:16], "big") + 0.5) / 2 ** 64
    return math.sqrt(-2 * math.log(u1)) * math.cos(2 * math.pi * u2)


class COORDINATOR(Policy):
    """Simulated LLM orchestrator (NOT a real LLM): re-plans every round with noisy value judgements; planning
    is charged per round proportional to the number of open directions."""
    name = "COORDINATOR"
    ctrl = "llm_plan"
    defaults = dict(noise=0.4, probe_share=3, probe_q=0.7)
    space = dict(noise=[0.4], probe_share=[2, 3, 5], probe_q=[0.6, 0.7, 0.85])

    def act(self, obs):
        s = self.s
        free = [sl for sl, _ in s.free_slots]
        acts, fv = [], s.free_v
        vbest = min(range(len(s.vers)), key=lambda v: (s.vers[v]["human"], s.vers[v]["alpha_nc"]))
        for d, r in s.dirs.items():
            if r["ready"] and not r["accepted"] and not r["dropped"] and s.vbusy.get(d, 0) == 0:
                if any(ok for _, ok in r["ver"]):
                    acts.append(("accept", d))
                elif r["ver"]:
                    r["dropped"] = True
                elif free and fv > 0:
                    acts.append(("verify", d, vbest, free.pop(0)))
                    fv -= 1
        opn = [d for d, r in s.dirs.items() if not r["ready"] and not r["dropped"] and not r["busy"]]
        for p, pr in s.prem.items():
            if not free:
                break
            deps = [d for d in opn if p in s.dirs[d]["S"]]
            if pr["status"] is None and not pr["busy"] and pr["n_inc"] == 0 and len(deps) >= self.p["probe_share"] \
                    and s.q_post(p) < self.p["probe_q"]:
                acts.append(("probe", p, free.pop(0)))
        rnd = s.n_events
        scored = []
        for d in opn:
            if any(s.prem[p]["status"] == "refuted" for p in s.dirs[d]["S"]):
                s.dirs[d]["dropped"] = True
                continue
            g, c, v = commit(s, d)
            noise = math.exp(self.p["noise"] * _gauss(s.run_id, d, rnd))
            sc = g * noise / c
            if sc > 0:
                scored.append((sc, d))
        m = s.cheapest_model()
        for _, d in sorted(scored, reverse=True):
            if not free or s.prices[m] > s.budget_left:
                break
            sl = slot_for(s.dirs[d], free)
            free.remove(sl)
            acts.append(("work", d, m, sl))
        return acts


class V1_RULES(Policy):
    """V1-style decision-centred controller with five ordered tiers: (1) contradictions, (2) critical path,
    (3) premise probes by exposure per cost (exposure = cost at risk, no probability), (4) known operations with
    historically best model, (5) exploration floor. Refutation cancels dependants and retracts accepted ones."""
    name = "V1_RULES"
    defaults = dict(tau=2.0, floor=0, track=True)
    space = dict(tau=[0.0, 2.0, 5.0, 10.0], floor=[0, 1], track=[True, False])

    def act(self, obs):
        s = self.s
        free = [sl for sl, _ in s.free_slots]
        acts, fv = [], s.free_v
        for d, r in s.dirs.items():
            if any(s.prem[p]["status"] == "refuted" for p in r["S"]):
                if r["accepted"]:
                    acts.append(("retract", d))
                r["dropped"] = True
        # tier 1: contradictions blocking acceptance
        for d, r in s.dirs.items():
            if r["ready"] and not r["accepted"] and not r["dropped"] and s.vbusy.get(d, 0) == 0 and free and fv > 0:
                oks = [ok for _, ok in r["ver"]]
                if True in oks and False in oks and len(oks) < 3:
                    used = {s.vers[v]["family"] for v, _ in r["ver"]}
                    nxt = [v for v in range(len(s.vers)) if s.vers[v]["family"] not in used
                           and (not s.vers[v]["human"] or s.human_left > 0)]
                    if nxt:
                        acts.append(("verify", d, nxt[0], free.pop(0)))
                        fv -= 1
        # tier 2: critical path
        vc = s.cheapest_verifier()
        for d, r in s.dirs.items():
            if r["ready"] and not r["accepted"] and not r["dropped"] and s.vbusy.get(d, 0) == 0:
                oks = [ok for _, ok in r["ver"]]
                if oks and all(oks):
                    acts.append(("accept", d))
                elif oks and not any(oks):
                    r["dropped"] = True
                elif not oks and free and fv > 0:
                    acts.append(("verify", d, vc, free.pop(0)))
                    fv -= 1
        m = self.best_model()
        inprog = sorted((r["K"] - r["stage"], d) for d, r in s.dirs.items()
                        if 0 < r["stage"] < r["K"] and not r["busy"] and not r["dropped"])
        for _, d in inprog:
            if not free or s.prices[m] > s.budget_left:
                break
            sl = slot_for(s.dirs[d], free)
            free.remove(sl)
            acts.append(("work", d, m, sl))
        # tier 3: premise probes by exposure per cost
        pc = s.spec["probe"]
        exp = []
        for p, pr in s.prem.items():
            if pr["status"] is not None or pr["busy"]:
                continue
            e = sum((r["K"]) * s.prices[m] for r in s.dirs.values()
                    if p in r["S"] and not r["dropped"] and not r["ready"])
            if e >= self.p["tau"] and e > 0 and pr["n_inc"] < 2:
                exp.append((e / pc["cost"], p))
        for _, p in sorted(exp, reverse=True):
            if not free:
                break
            acts.append(("probe", p, free.pop(0)))
        # tier 5 floor then tier 4: new directions
        new = [d for d, r in sorted(s.dirs.items()) if r["stage"] == 0 and not r["busy"] and not r["dropped"]]
        nfloor = min(self.p["floor"], len(free))
        for i in range(nfloor):
            if new:
                d = self.rng.choice(new)
                new.remove(d)
                acts.append(("work", d, m, free.pop(0)))
        for d in new:
            if not free or s.prices[m] > s.budget_left:
                break
            acts.append(("work", d, m, free.pop(0)))
        return acts

    def best_model(self):
        s = self.s
        ms = [m for m in range(len(s.models)) if s.avail[m]]
        if not self.p["track"]:
            return s.cheapest_model()
        stats = {m: [1, 2] for m in ms}       # Laplace pass-rate prior
        for r in s.dirs.values():
            if r["ver"] and r["used"]:
                mm = max(set(r["used"]), key=r["used"].count)
                if mm in stats:
                    stats[mm][0] += sum(ok for _, ok in r["ver"])
                    stats[mm][1] += len(r["ver"])
        return max(ms, key=lambda m: (stats[m][0] / stats[m][1]) / s.prices[m])


class VOI_MYOPIC(Policy):
    """Bayesian one-step value of information with a fixed exchange rate (value per credit = lam0): knowledge-
    gradient bonus for work, one-step EVSI for probes over dependants' commit values, depth-1 verification
    lookahead, posterior-based acceptance/retraction. No option-value DP and no budget-adaptive prices."""
    name = "VOI_MYOPIC"
    defaults = dict(lam0=0.2)
    space = dict(lam0=[0.05, 0.1, 0.2, 0.4])

    def act(self, obs):
        from .lix import LIX
        s = self.s
        lam = self.p["lam0"]
        free = [sl for sl, _ in s.free_slots]
        acts, fv = [], s.free_v
        helper = getattr(self, "_h", None)
        if helper is None:
            helper = self._h = LIX(lookahead=1)
            helper.s, helper.rng = s, self.rng
            helper.setup()
        for d, r in s.dirs.items():
            if not r["ready"] or r["dropped"] or s.vbusy.get(d, 0):
                continue
            if r["accepted"]:
                if s.accept_value(d) < 0:
                    acts.append(("retract", d))
                continue
            if s.claim_taken(d):
                continue
            val, v = helper._ver_value(d, list(r["ver"]), 1, lam, 0.0, None)
            if v is not None and free and fv > 0:
                acts.append(("verify", d, v, free.pop(0)))
                fv -= 1
            elif v is None:
                if any(ok for _, ok in r["ver"]) and s.accept_value(d) > 0:
                    acts.append(("accept", d))
                else:
                    r["dropped"] = True
        opn = [d for d, r in s.dirs.items() if not r["ready"] and not r["dropped"]]

        def cv(d, qmap=None):
            g, c, v = commit(s, d) if qmap is None else _commit_q(s, d, qmap)
            return max(0.0, g - lam * c)
        pc = s.spec["probe"]
        for p, pr in s.prem.items():
            if not free or pr["status"] is not None or pr["busy"]:
                continue
            deps = [d for d in opn if p in s.dirs[d]["S"]]
            if not deps:
                continue
            q = s.q_post(p)
            ps = pc
            outs = [((1 - q) * ps["r"], 0.0), (q * ps["s"], 1.0)]
            pin = 1 - outs[0][0] - outs[1][0]
            if pin > 1e-12:
                outs.append((pin, q * (1 - ps["s"]) / pin))
            now = sum(cv(d) for d in deps)
            ev = sum(pr_ * sum(cv(d, {p: qq}) for d in deps) for pr_, qq in outs) - now
            if ev > lam * pc["cost"]:
                acts.append(("probe", p, free.pop(0)))
        cand = []
        th = s.theta
        for d in opn:
            r = s.dirs[d]
            if r["busy"]:
                continue
            g, c, v = commit(s, d)
            base = g - lam * c
            j = r["stage"]
            post = s.class_post(r["claim"])
            p1 = float(post @ th[:, j])
            kg = 0.0
            if r["stage"] + 1 < r["K"]:
                vals = []
                for sig, ps_ in ((1, p1), (0, 1 - p1)):
                    r["sig"].append(sig); r["stage"] += 1
                    g2, c2, _ = commit(s, d)
                    r["sig"].pop(); r["stage"] -= 1
                    vals.append(ps_ * max(0.0, g2 - lam * c2))
                kg = sum(vals) - max(0.0, base - lam * s.prices[s.cheapest_model()]) if base > 0 else sum(vals)
            score = max(0.0, base) + max(0.0, kg)
            if score > 0:
                cand.append((score / s.prices[s.cheapest_model()], d))
        m = s.cheapest_model()
        for _, d in sorted(cand, reverse=True):
            if not free or s.prices[m] > s.budget_left:
                break
            sl = slot_for(s.dirs[d], free)
            free.remove(sl)
            acts.append(("work", d, m, sl))
        return acts

    def final(self, obs):
        s = self.s
        out = []
        for d, r in s.dirs.items():
            if r["accepted"] and s.accept_value(d) < 0:
                out.append(("retract", d))
        return out


def _commit_q(s, d, qmap):
    saved = {p: (s.prem[p]["status"], s.prem[p]["n_inc"], s.prem[p]["q"]) for p in qmap}
    for p, q in qmap.items():
        s.prem[p]["status"] = "proved" if q >= 1 else ("refuted" if q <= 0 else None)
        s.prem[p]["n_inc"] = 0
        s.prem[p]["q"] = q
    out = commit(s, d)
    for p, (st, n, q) in saved.items():
        s.prem[p]["status"], s.prem[p]["n_inc"], s.prem[p]["q"] = st, n, q
    return out


class BANDIT_SH(Policy):
    """Asynchronous successive halving (ASHA-style) over directions with rungs at depth 1,2,4,8; promotion if in
    the top 1/eta of the rung by posterior mean value; a protected random fraction is always promoted."""
    name = "BANDIT_SH"
    defaults = dict(eta=2.0, protect=0.1)
    space = dict(eta=[2.0, 3.0], protect=[0.0, 0.1, 0.25])

    def setup(self):
        self.target = {}
        self.rung_scores = {}

    def act(self, obs):
        s = self.s
        free = [sl for sl, _ in s.free_slots]
        acts, fv = [], s.free_v
        vc = s.cheapest_verifier()
        for d, r in s.dirs.items():
            if r["ready"] and not r["accepted"] and not r["dropped"] and s.vbusy.get(d, 0) == 0:
                if any(ok for _, ok in r["ver"]):
                    acts.append(("accept", d))
                elif r["ver"]:
                    r["dropped"] = True
                elif free and fv > 0:
                    acts.append(("verify", d, vc, free.pop(0)))
                    fv -= 1
        m = s.cheapest_model()
        for d, r in s.dirs.items():
            t = self.target.setdefault(d, min(1, r["K"]))
            if r["stage"] >= t and not r["ready"]:
                rs = self.rung_scores.setdefault(t, {})
                rs.setdefault(d, s.vbar(d))
        work = []
        for d, r in s.dirs.items():
            if r["ready"] or r["busy"] or r["dropped"]:
                continue
            t = self.target[d]
            if r["stage"] < t:
                work.append((t, d))
                continue
            rs = self.rung_scores.get(t, {})
            ranked = sorted(rs.values(), reverse=True)
            k = max(1, int(len(ranked) / self.p["eta"]))
            prot = _gauss(s.run_id, "protect", d) < -1.2816 + 2.5631 * self.p["protect"] if self.p["protect"] else False
            if rs.get(d, -1) >= ranked[k - 1] or prot:
                self.target[d] = min(2 * t, r["K"])
                work.append((self.target[d], d))
        for _, d in sorted(work, reverse=True):
            if not free or s.prices[m] > s.budget_left:
                break
            sl = slot_for(s.dirs[d], free)
            free.remove(sl)
            acts.append(("work", d, m, sl))
        return acts


class QD_NICHE(Policy):
    """Niche-diversity allocator (quality-diversity flavour): niches = declared-premise signature x depth class;
    round-robin across niches, working each niche's elite by posterior commit density."""
    name = "QD_NICHE"

    def setup(self):
        self.ptr = 0

    def act(self, obs):
        s = self.s
        free = [sl for sl, _ in s.free_slots]
        acts, fv = [], s.free_v
        vc = s.cheapest_verifier()
        for d, r in s.dirs.items():
            if r["ready"] and not r["accepted"] and not r["dropped"] and s.vbusy.get(d, 0) == 0:
                if any(ok for _, ok in r["ver"]):
                    acts.append(("accept", d))
                elif r["ver"]:
                    r["dropped"] = True
                elif free and fv > 0:
                    acts.append(("verify", d, vc, free.pop(0)))
                    fv -= 1
        niches = {}
        for d, r in s.dirs.items():
            if r["ready"] or r["busy"] or r["dropped"]:
                continue
            g, c, v = commit(s, d)
            if g <= 0:
                continue
            niches.setdefault((tuple(r["S"]), r["K"] >= 5), []).append((g / c, d))
        keys = sorted(niches)
        m = s.cheapest_model()
        i = 0
        while free and keys and i < 4 * len(keys) and s.prices[m] <= s.budget_left:
            k = keys[(self.ptr + i) % len(keys)]
            i += 1
            if niches[k]:
                niches[k].sort(reverse=True)
                _, d = niches[k].pop(0)
                sl = slot_for(s.dirs[d], free)
                free.remove(sl)
                acts.append(("work", d, m, sl))
        self.ptr += 1
        return acts


class BLACKBOARD(Policy):
    """Blackboard / opportunistic control: event-triggered knowledge sources post proposals with fixed ratings;
    the agenda is served in rating order."""
    name = "BLACKBOARD"
    defaults = dict(share=3, weak=0.9)
    space = dict(share=[2, 3, 4], weak=[0.6, 0.9, 1.2])

    def act(self, obs):
        s = self.s
        agenda = []
        vc = s.cheapest_verifier()
        alt = sorted(range(len(s.vers)), key=lambda v: s.vers[v]["alpha_nc"])
        for d, r in s.dirs.items():
            if any(s.prem[p]["status"] == "refuted" for p in r["S"]):
                if r["accepted"]:
                    agenda.append((8, ("retract", d)))
                r["dropped"] = True
            if r["ready"] and not r["accepted"] and not r["dropped"] and s.vbusy.get(d, 0) == 0:
                oks = [ok for _, ok in r["ver"]]
                if any(oks):
                    agenda.append((10, ("accept", d)))
                elif not oks:
                    agenda.append((9, ("verify", d, vc)))
                elif len(oks) == 1 and s.vbar(d) > 2.0:
                    agenda.append((7, ("verify", d, alt[0] if alt[0] != r["ver"][0][0] else alt[-1])))
                else:
                    r["dropped"] = True
        opn = [d for d, r in s.dirs.items() if not r["ready"] and not r["dropped"] and not r["busy"]]
        for p, pr in s.prem.items():
            if pr["status"] is None and not pr["busy"] and pr["n_inc"] == 0:
                if sum(1 for d in opn if p in s.dirs[d]["S"]) >= self.p["share"]:
                    agenda.append((6, ("probe", p)))
        m = s.cheapest_model()
        for d in opn:
            r = s.dirs[d]
            if r["sig"] and r["sig"][-1] == 1:
                agenda.append((5, ("work", d, m)))
            elif r["stage"] == 0:
                agenda.append((3, ("work", d, m)))
            elif s.vbar(d) > self.p["weak"]:
                agenda.append((1, ("work", d, m)))
        agenda.sort(key=lambda x: -x[0])
        free = [sl for sl, _ in s.free_slots]
        fv = s.free_v
        out = []
        for _, a in agenda:
            if a[0] in ("accept", "retract"):
                out.append(a)
            elif a[0] == "verify":
                if free and fv > 0:
                    out.append(a + (free.pop(0),))
                    fv -= 1
            elif free:
                if a[0] == "work":
                    if s.prices[m] > s.budget_left:
                        continue
                    sl = slot_for(s.dirs[a[1]], free)
                    free.remove(sl)
                    out.append(a + (sl,))
                else:
                    out.append(a + (free.pop(0),))
        return out


class MARKET(Policy):
    """Internal market: each free worker slot is sold by a sealed-bid second-price (Vickrey) auction among
    direction agents (bid = commit value per remaining stage) and premise agents (bid = refutation-avoided value);
    winners pay the second price in internal credits; payments are redistributed equally (credits conserved)."""
    name = "MARKET"
    defaults = dict(prem_w=0.5)
    space = dict(prem_w=[0.25, 0.5, 1.0])

    def setup(self):
        self.credits = {}
        self.total = None

    def act(self, obs):
        s = self.s
        free = [sl for sl, _ in s.free_slots]
        acts, fv = [], s.free_v
        vc = s.cheapest_verifier()
        for d, r in s.dirs.items():
            if r["ready"] and not r["accepted"] and not r["dropped"] and s.vbusy.get(d, 0) == 0:
                if any(ok for _, ok in r["ver"]):
                    acts.append(("accept", d))
                elif r["ver"]:
                    r["dropped"] = True
                elif free and fv > 0:
                    acts.append(("verify", d, vc, free.pop(0)))
                    fv -= 1
        agents = [("d", d) for d in s.dirs] + [("p", p) for p in s.prem]
        if self.total is None:
            for a in agents:
                self.credits[a] = s.B / len(agents)
            self.total = s.B
        for a in agents:
            if a not in self.credits:   # newly revealed direction gets the mean balance from the pool of others
                mean = self.total / (len(self.credits) + 1)
                for k in self.credits:
                    self.credits[k] *= (self.total - mean) / self.total
                self.credits[a] = mean
        bids = {}
        m = s.cheapest_model()
        for d, r in s.dirs.items():
            if r["ready"] or r["busy"] or r["dropped"]:
                continue
            g, c, v = commit(s, d)
            if g > 0:
                bids[("d", d)] = min(g / c * s.prices[m], self.credits[("d", d)])
        for p, pr in s.prem.items():
            if pr["status"] is None and not pr["busy"]:
                deps = [d for d, r in s.dirs.items() if p in r["S"] and not r["ready"] and not r["dropped"]]
                val = sum(max(0.0, commit(s, d)[0]) for d in deps)
                b = self.p["prem_w"] * (1 - s.q_post(p)) * val
                if b > 0:
                    bids[("p", p)] = min(b, self.credits[("p", p)])
        pool = 0.0
        m = s.cheapest_model()
        while free and bids:
            ranked = sorted(bids.items(), key=lambda kv: -kv[1])
            (win, b1) = ranked[0]
            price = ranked[1][1] if len(ranked) > 1 else 0.0
            del bids[win]
            if win[0] == "d":
                if s.prices[m] > s.budget_left:
                    continue
                r = s.dirs[win[1]]
                sl2 = slot_for(r, free)
                free.remove(sl2)
                acts.append(("work", win[1], m, sl2))
            else:
                acts.append(("probe", win[1], free.pop(0)))
            self.credits[win] -= price
            pool += price
        if pool:
            share = pool / len(self.credits)
            for k in self.credits:
                self.credits[k] += share
        assert abs(sum(self.credits.values()) - self.total) < 1e-6 * max(1.0, self.total), "credit conservation"
        return acts


class HYBRID(Policy):
    """Adaptive hybrid (V3-A6-like): selects a mechanism from observable regime features at start."""
    name = "HYBRID"

    def init(self, msg):
        dirs = msg["directions"]
        prem = msg["premises"]
        meanK = sum(x["K"] for x in dirs) / max(1, len(dirs))
        frac = sum(1 for x in dirs if x["S"]) / max(1, len(dirs))
        meanq = sum(p["q"] for p in prem) / max(1, len(prem)) if prem else 1.0
        W = msg["spec"]["W"]
        if meanK <= 1.5:
            sub = FIFO()
        elif frac >= 0.6 and meanq < 0.75:
            sub = V1_RULES()
        elif meanK >= 6 or W >= 16:
            sub = BANDIT_SH()
        else:
            sub = GREEDY()
        self.sub = sub
        self.chosen = sub.name
        sub.init(msg)

    def decide(self, obs):
        return self.sub.decide(obs)


ALL = [RANDOM, FIFO, GREEDY, STRONG, SINGLE_AGENT, COORDINATOR, V1_RULES, VOI_MYOPIC, BANDIT_SH, QD_NICHE,
       BLACKBOARD, MARKET, HYBRID]
