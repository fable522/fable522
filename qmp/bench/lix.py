"""LIX — Lagrangian-index research allocator (the new candidate under test).

Decision rule (all quantities are the policy's own Bayesian estimates from public information):
1. Shadow prices. For every open direction compute the optimal single-direction policy value
   W_d(lam, mu) = sup E[reward - lam*money - mu*slot_time] by exact DP over its signal tree (option to stop
   after any stage, best model, best verification strategy). Choose (lam*, mu*) minimising the Lagrangian dual
   L(lam, mu) = lam*B_rem + mu*Cap_rem + sum_d W_d(lam, mu) over a grid (expected-resource relaxation).
2. Work. Continue direction d iff its DP says "continue" at (lam*, mu*); rank by the fair-charge index
   g_d = sup{a : W_d(a*lam*, a*mu*) > 0} (a Gittins-type index for the priced problem); keep context locality.
3. Premises. Probe p iff its joint expected value of sample information over all dependent directions,
   computed with the priced continuation values W_d, exceeds its priced cost (joint, not additive exposure).
   Optional empirical-Bayes calibration of premise priors from probe outcomes (leave-one-out).
4. Verification/acceptance. Exact type posterior (incl. comonotone verifier blind spots) and a depth-2
   lookahead over verifiers at shadow prices; accept iff posterior expected score > 0; retract when negative.
Prior art: Whittle (1988) restless-bandit indices; Gittins indices; Brown & Smith (2020) Lagrangian index
policies and bounds for dynamic selection; Frazier et al. knowledge gradient. Combination here is ours.
"""
import math

import numpy as np

from .armdp import tree_levels, backward, policy_terminal
from .policy_base import Policy

LAM = np.concatenate([[0.0], np.logspace(-2.5, 1.5, 40)])
MU = np.concatenate([[0.0], np.logspace(-3, 0.5, 7)])
GL = np.repeat(LAM, len(MU))
GM = np.tile(MU, len(LAM))
ALPHA = np.logspace(-1.5, 2.0, 22)
DELTA = np.linspace(-3, 3, 25)
DPRIOR = np.exp(-0.5 * DELTA ** 2)


def _sig(x):
    return 1.0 / (1.0 + math.exp(-x))


class LIX(Policy):
    name = "LIX"
    ctrl = "code"
    defaults = dict(probe=True, verify_opt=True, prices=True, eb=True, probe_margin=0.0, lookahead=2, commit=True, fill=True, defer=True)
    space = dict(probe_margin=[0.0, 0.01, 0.03, 0.1], eb=[True, False], lookahead=[1, 2])

    def setup(self):
        self._cache = {}
        self._eb_key = None
        self._q0 = {}

    # ---------------------------------------------------------------- premise priors (EB, leave-one-out)
    def _q0map(self):
        s = self.s
        if not self.p["eb"] or not s.prem:
            return {p: pr["q"] for p, pr in s.prem.items()}
        key = len(s.history)
        if key == self._eb_key:
            return self._q0
        ps = s.spec["probe"]
        data = {}
        for kind, p, out in s.history:
            if kind == "probe":
                n, res = data.get(p, (0, None))
                data[p] = (n + (out == "inconclusive"), out if out != "inconclusive" else res)
        loglik = {}
        for p, (n, res) in data.items():
            q = s.prem[p]["q"]
            lq = math.log(q / (1 - q)) if 0 < q < 1 else (8.0 if q >= 1 else -8.0)
            qd = 1.0 / (1.0 + np.exp(-(lq + DELTA)))
            a = qd * (1 - ps["s"]) ** n * (ps["s"] if res == "proved" else 1.0) * (0.0 if res == "refuted" else 1.0)
            b = (1 - qd) * (1 - ps["r"]) ** n * (ps["r"] if res == "refuted" else 1.0) * (0.0 if res == "proved" else 1.0)
            loglik[p] = np.log(np.maximum(a + b, 1e-300))
        tot = sum(loglik.values()) if loglik else np.zeros_like(DELTA)
        out = {}
        for p, pr in s.prem.items():
            ll = tot - loglik.get(p, 0.0)
            wts = DPRIOR * np.exp(ll - ll.max())
            wts /= wts.sum()
            q = pr["q"]
            lq = math.log(q / (1 - q)) if 0 < q < 1 else (8.0 if q >= 1 else -8.0)
            out[p] = float(wts @ (1.0 / (1.0 + np.exp(-(lq + DELTA)))))
        self._eb_key, self._q0 = key, out
        return out

    def qmap(self, override=None):
        q0 = self._q0map()
        m = {p: self.s.q_post(p, q0[p]) for p in self.s.prem}
        if override:
            m.update(override)
        return m

    # ---------------------------------------------------------------- per-direction priced DP
    def arm(self, d, lam, mu, qm, tag):
        s = self.s
        r = s.dirs[d]
        rho_p = s.prem_factor(d, qm)
        k, K = r["stage"], r["K"]
        vmin_dur = min(v["dur"] for v in s.vers)
        vmin_cost = min(v["cost"] for v in s.vers)
        feas = tuple(s.avail[m] and s.t + (K - k) * md["dur"] + vmin_dur <= s.T
                     and (K - k) * s.prices[m] + vmin_cost <= s.budget_left + 1e-9 for m, md in enumerate(s.models))
        nsig = sum(len(s.dirs[e]["sig"]) for e in s.claims[r["claim"]])
        key = (d, k, nsig, round(rho_p, 9), tuple(s.prices), feas, s.human_left > 0, s.claim_taken(d), tag)
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        f = s.spec
        post = s.class_post(r["claim"])
        fault = f["fault"]
        best = None
        vers = s.vers if self.p["verify_opt"] else [s.vers[s.cheapest_verifier()]]
        if s.claim_taken(d):
            out = (np.zeros(len(lam)), np.zeros(len(lam)), np.zeros(len(lam)), np.zeros(len(lam), bool), np.full(len(lam), -1))
            self._cache[key] = out
            return out
        mods = [m for m in range(len(s.models)) if s.avail[m]] if k < K else [-2]
        for m in mods:
            if m >= 0:
                md = s.models[m]
                left = K - k
                if not feas[m]:
                    continue
                money = [s.prices[m] / (1 - fault)] * left
                if k == 0 and r.get("subtask") is not None and r["subtask"] in s.sub_done:
                    money[0] = f["structure"].get("reuse_cost", 0.1) / (1 - fault)
                time = [md["dur"] / (1 - fault)] * left
                rho_f = s.noflaw_past(d) * (1 - md["eps"]) ** left
            else:
                money, time, rho_f = 0.0, 0.0, s.noflaw_past(d)
            levels, lat = tree_levels(post, s.theta, k, K)
            term = policy_terminal(s.v, rho_p, rho_f, f["kappa"], f["pen"], vers, fault, lam, mu, s.human_left)
            V, M, T, go = backward(levels, money, time, lam, mu, term, lat)
            if best is None:
                best = [V.copy(), M.copy(), T.copy(), go.copy(), np.full(len(lam), m)]
            else:
                b = V > best[0]
                best[0] = np.where(b, V, best[0]); best[1] = np.where(b, M, best[1]); best[2] = np.where(b, T, best[2])
                best[3] = np.where(b, go, best[3]); best[4] = np.where(b, m, best[4])
        if best is None:
            best = [np.zeros(len(lam)), np.zeros(len(lam)), np.zeros(len(lam)), np.zeros(len(lam), bool), np.full(len(lam), -1)]
        out = tuple(best)
        self._cache[key] = out
        return out

    def shadow(self, active, qm):
        s = self.s
        if not self.p["prices"]:
            return 0.0, 0.0
        busy = s.W - len(s.free_slots)
        cap = max(0.0, s.W * (s.T - s.t) - busy)
        L = GL * max(0.0, s.budget_left) + GM * cap
        for d in active:
            L = L + self.arm(d, GL, GM, qm, "grid")[0]
        i = int(np.argmin(L))
        return float(GL[i]), float(GM[i])

    def index(self, d, lam, mu, qm):
        if lam == 0 and mu == 0:
            lam = 1.0
        V = self.arm(d, ALPHA * lam, ALPHA * mu, qm, ("ray", lam, mu))[0]
        pos = np.nonzero(V > 1e-12)[0]
        return float(ALPHA[pos[-1]]) if len(pos) else 0.0

    # ---------------------------------------------------------------- verification lookahead
    def _ver_value(self, d, ver, depth, lam, mu, rho_p):
        s = self.s
        post, iv, fam = s.type_post(d, ver, rho_p)
        vb = s.vbar(d)
        pen = s.spec["pen"]
        has_pass = any(ok for _, ok in ver)
        acc = (post["valid"] * vb - (1 - post["valid"]) * pen) if has_pass else -math.inf
        here = max(0.0, acc)
        if depth == 0:
            return here, None
        best, arg = here, None
        used_h = sum(1 for v, _ in ver if s.vers[v]["human"])
        for v, vd in enumerate(s.vers):
            if vd["human"] and s.human_left - used_h <= 0:
                continue
            pp = s.p_pass(d, v, post, iv, fam)
            charge = (lam * vd["cost"] + mu * vd["dur"]) / (1 - s.fault)
            val = -charge
            if pp > 1e-12:
                val += pp * self._ver_value(d, ver + [(v, True)], depth - 1, lam, mu, rho_p)[0]
            if pp < 1 - 1e-12:
                val += (1 - pp) * self._ver_value(d, ver + [(v, False)], depth - 1, lam, mu, rho_p)[0]
            if val > best + 1e-9:
                best, arg = val, v
        return best, arg

    def ready_actions(self, lam, mu, qm):
        s = self.s
        acts, verif = [], []
        for d, r in s.dirs.items():
            if not r["ready"]:
                continue
            rho_p = s.prem_factor(d, qm)
            if r["accepted"]:
                if s.accept_value(d, rho_p) < 0:
                    acts.append(("retract", d))
                continue
            if r["dropped"] or s.claim_taken(d) or s.vbusy.get(d, 0) > 0:
                continue
            if not self.p["verify_opt"]:
                if any(ok for _, ok in r["ver"]):
                    if s.accept_value(d, rho_p) > 0:
                        acts.append(("accept", d))
                    else:
                        r["dropped"] = True
                elif not r["ver"]:
                    verif.append((1e9, d, s.cheapest_verifier()))
                else:
                    r["dropped"] = True
                continue
            val, v = self._ver_value(d, list(r["ver"]), self.p["lookahead"], lam, mu, rho_p)
            if v is not None:
                verif.append((val, d, v))
            elif any(ok for _, ok in r["ver"]) and s.accept_value(d, rho_p) > 0:
                acts.append(("accept", d))
            elif (not self.p["defer"]) or self._ver_value(d, list(r["ver"]), self.p["lookahead"], 0.0, 0.0, rho_p)[1] is None:
                r["dropped"] = True          # worthless even with free verification
            # otherwise defer: not worth verifying at current prices, re-evaluated at later decisions
        verif.sort(reverse=True)
        return acts, verif

    # ---------------------------------------------------------------- premise value of information
    def evsi(self, p, lam, mu, qm, active):
        s = self.s
        deps = [d for d in active if p in s.dirs[d]["S"]]
        accd = [d for d, r in s.dirs.items() if r["accepted"] and p in r["S"]]
        if not deps and not accd:
            return 0.0
        lamv, muv = np.array([lam]), np.array([mu])
        q = qm[p]
        ps = s.spec["probe"]
        outs = [((1 - q) * ps["r"], 0.0), (q * ps["s"], 1.0)]
        pin = 1.0 - outs[0][0] - outs[1][0]
        if pin > 1e-12:
            outs.append((pin, q * (1 - ps["s"]) / pin))

        def total(qq):
            om = dict(qm)
            om[p] = qq
            tot = sum(float(self.arm(d, lamv, muv, om, ("pt", lam, mu))[0][0]) for d in deps)
            for d in accd:
                tot += max(0.0, s.accept_value(d, s.prem_factor(d, om)))
            return tot
        now = total(q)
        return sum(pr * total(qq) for pr, qq in outs if pr > 0) - now

    # ---------------------------------------------------------------- main decision
    def act(self, obs):
        s = self.s
        if len(self._cache) > 20000:
            self._cache.clear()
        qm = self.qmap()
        active = [d for d, r in s.dirs.items() if not r["dropped"] and not r["accepted"]
                  and not (r["ready"] and s.claim_taken(d))]
        lam, mu = self.shadow(active, qm)
        acts, verif = self.ready_actions(lam, mu, qm)
        free = [sl for sl, _ in s.free_slots]
        free_v = s.free_v
        budget = s.budget_left
        for val, d, v in verif:
            if not free or free_v <= 0:
                break
            if s.vers[v]["cost"] > budget:
                continue
            acts.append(("verify", d, v, free.pop(0)))
            free_v -= 1
            budget -= s.vers[v]["cost"]
        probing = set()
        if self.p["probe"] and free:
            pc = s.spec["probe"]
            charge = (lam * pc["cost"] + mu * pc["dur"]) / (1 - s.fault)
            cands = []
            for p, pr in s.prem.items():
                if pr["status"] is None and not pr["busy"]:
                    net = self.evsi(p, lam, mu, qm, active) - charge - self.p["probe_margin"]
                    if net > 1e-9:
                        cands.append((net, p))
            for net, p in sorted(cands, reverse=True):
                if not free or pc["cost"] > budget:
                    break
                acts.append(("probe", p, free.pop(0)))
                budget -= pc["cost"]
                probing.add(p)
        pending = probing | {p for p, pr in s.prem.items() if pr["busy"]}
        lamv, muv = np.array([lam]), np.array([mu])
        vmin = min(v["cost"] for v in s.vers)
        work, committed, n_open_cont = [], 0.0, 0
        n_wait = sum(1 for d in active if s.dirs[d]["ready"] and not s.dirs[d]["accepted"])
        for d in active:
            r = s.dirs[d]
            if r["ready"]:
                if not r["accepted"]:
                    committed += vmin                      # finishing reserve for candidates awaiting verification
                continue
            V, M, T, go, mod = self.arm(d, lamv, muv, qm, ("pt", lam, mu))
            g = self.index(d, lam, mu, qm)
            m = int(mod[0])
            if r["stage"] > 0 and V[0] > 1e-12 and go[0] and m >= 0:
                committed += float(M[0])               # expected remaining spend under the arm's own priced policy
                n_open_cont += 1
            if r["busy"]:
                continue
            if r["stage"] == 0 and pending.intersection(r["S"]):
                continue                           # wait for the pending premise check before investing
            if V[0] > 1e-12 and go[0] and m >= 0:
                work.append((g, d, m, True, float(M[0])))
            elif g > 0 and self.p["fill"]:         # marginal arm: used only if capacity would otherwise idle;
                rl, rm = (lam, mu) if (lam or mu) else (1.0, 0.0)   # model chosen at the arm's own fair price
                a_ = np.array([0.98 * g])
                V0, M0, _, go0, mod0 = self.arm(d, a_ * rl, a_ * rm, qm, ("fair", rl, rm, g))
                if V0[0] > 1e-12 and go0[0] and mod0[0] >= 0:
                    work.append((g, d, int(mod0[0]), False, float(M0[0])))
        work.sort(key=lambda x: (x[3], x[0]), reverse=True)
        uncommitted = s.budget_left - committed
        vdur = min(v["dur"] for v in s.vers)
        vcap_left = s.V * max(0, s.T - s.t) - (n_wait + n_open_cont) * vdur   # verifier capacity not yet spoken for
        n_started = 0
        for g, d, m, main, exp_cost in work:
            if not free:
                break
            r = s.dirs[d]
            cost = s.prices[m]
            if cost > budget:
                continue
            if r["stage"] == 0 and self.p["commit"]:
                queue = n_wait + n_open_cont + n_started
                finish = s.t + r["K"] * s.models[m]["dur"] + (queue / s.V + 1) * vdur
                if exp_cost > uncommitted + 1e-9 or vdur > vcap_left or finish > s.T:
                    continue                       # starting it now risks stranding work or unverifiable results
                uncommitted -= exp_cost
                vcap_left -= vdur
                n_started += 1
            sl = r["last_slot"] if r["last_slot"] in free else free[0]
            free.remove(sl)
            budget -= cost
            acts.append(("work", d, m, sl))
        return acts

    def final(self, obs):
        s = self.s
        qm = self.qmap()
        out = []
        for d, r in s.dirs.items():
            rho_p = s.prem_factor(d, qm)
            if r["accepted"] and s.accept_value(d, rho_p) < 0:
                out.append(("retract", d))
            elif (r["ready"] and not r["accepted"] and any(ok for _, ok in r["ver"]) and not s.claim_taken(d)
                  and s.accept_value(d, rho_p) > 0):
                out.append(("accept", d))
                r["accepted"] = True
        return out


class LIX_NOPROBE(LIX):
    name = "LIX_NOPROBE"
    defaults = dict(LIX.defaults, probe=False)


class LIX_FIXVER(LIX):
    name = "LIX_FIXVER"
    defaults = dict(LIX.defaults, verify_opt=False)


class LIX_NOCOMMIT(LIX):
    name = "LIX_NOCOMMIT"
    defaults = dict(LIX.defaults, commit=False)


class LIX_NOPRICE(LIX):
    name = "LIX_NOPRICE"
    defaults = dict(LIX.defaults, prices=False)
