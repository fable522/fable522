"""LIX_CAL — post-hoc v1.1 candidate (NOT part of the frozen QMP-BENCH-1 contestants).

Motivation: adversarial family H2 (designed after the freeze) showed that LIX trusts the published model card;
when the card understates a model's flaw rate and machine verifiers share the blind spot, LIX accepts many false
results. Repair, following the mandate's calibration rule (§3.3): estimate per-model flaw rates and per-machine-
verifier false-pass rates ONLY from independent gold-standard checks (the human verifier), never from the
controller's own accept/reject labels. A small protected audit budget converts the first acceptances into human
checks; posteriors (grid, prior centred on the card) replace the card values inside LIX's computations.
"""
import math

import numpy as np

from .lix import LIX

EGRID = np.linspace(0.005, 0.7, 60)
AGRID = np.linspace(0.01, 0.98, 60)


def _logprior(grid, nominal, sd):
    if grid is EGRID:
        x = np.log(grid) - math.log(max(nominal, 1e-4))
    else:
        lg = lambda p: np.log(p / (1 - p))
        x = lg(grid) - lg(min(max(nominal, 1e-4), 1 - 1e-4))
    return -0.5 * (x / sd) ** 2


class LIX_CAL(LIX):
    name = "LIX_CAL"
    defaults = dict(LIX.defaults, audits=3, eps_sd=2.0, a_sd=2.5, defer_accept=True)

    def setup(self):
        super().setup()
        s = self.s
        s.models = [dict(m) for m in s.models]      # policy-local copies of the card
        s.vers = [dict(v) for v in s.vers]
        self.card_eps = [m["eps"] for m in s.models]
        self.card_a = [v["alpha_nc"] for v in s.vers]
        self.ll_eps = [_logprior(EGRID, e, self.p["eps_sd"]) for e in self.card_eps]
        self.ll_a = [_logprior(AGRID, a, self.p["a_sd"]) for a in self.card_a]
        self.done = set()
        self.n_audit = 0
        self.gold = [i for i, v in enumerate(s.vers) if v["human"]]

    def _mean(self, ll, grid):
        w = np.exp(ll - ll.max())
        return float(w @ grid / w.sum())

    def calibrate(self):
        s = self.s
        if not self.gold:
            return
        changed = False
        for d, r in s.dirs.items():
            hv = [(v, ok) for v, ok in r["ver"] if s.vers[v]["human"]]
            if not hv or d in self.done or not r["used"]:
                continue
            self.done.add(d)
            v_h, ok_h = hv[0]
            vh = s.vers[v_h]
            p_pass_valid, p_pass_inv = 1 - vh["beta"], vh["alpha_nc"]
            rho_p = s.prem_factor(d)
            used = [max(m, 0) for m in r["used"]]
            ebar = [self._mean(self.ll_eps[m], EGRID) for m in range(len(s.models))]
            for m in set(used):
                n_m = used.count(m)
                other = math.prod((1 - ebar[k]) ** used.count(k) for k in set(used) if k != m)
                pv = rho_p * other * (1 - EGRID) ** n_m
                lik = pv * (p_pass_valid if ok_h else 1 - p_pass_valid) + (1 - pv) * (p_pass_inv if ok_h else 1 - p_pass_inv)
                self.ll_eps[m] = self.ll_eps[m] + np.log(np.maximum(lik, 1e-300))
            if not ok_h:          # gold says invalid: machine outcomes on d inform their false-pass rate
                for v, ok in r["ver"]:
                    if not s.vers[v]["human"]:
                        self.ll_a[v] = self.ll_a[v] + np.log(AGRID if ok else 1 - AGRID)
            changed = True
        if changed:
            for m, md in enumerate(s.models):
                md["eps"] = self._mean(self.ll_eps[m], EGRID)
            for v, vd in enumerate(s.vers):
                if not vd["human"]:
                    a = self._mean(self.ll_a[v], AGRID)
                    vd["alpha_nc"] = a
                    vd["alpha_cm"] = max(vd["alpha_cm"], a)
            self._cache.clear()

    def final(self, obs):
        self.calibrate()
        return super().final(obs)

    def act(self, obs):
        self.calibrate()
        acts = super().act(obs)
        s = self.s
        if self.p["defer_accept"]:
            # acceptance is free, instantaneous and has no effect on dynamics: deferring it to the horizon is without
            # loss in this model; candidates with a machine pass become audit targets instead
            cands = [d for d, r in s.dirs.items() if r["ready"] and not r["accepted"] and any(ok for _, ok in r["ver"])]
            acts = [a for a in acts if a[0] != "accept"] + [("accept", d) for d in cands]
        if self.n_audit >= self.p["audits"] or not self.gold or s.human_left <= 0:
            return [a for a in acts if not (self.p["defer_accept"] and a[0] == "accept")]
        used_slots = {a[-1] for a in acts if a[0] in ("work", "probe", "verify")}
        free = [sl for sl, _ in s.free_slots if sl not in used_slots]
        free_v = s.free_v - sum(1 for a in acts if a[0] == "verify")
        spent = sum(s.prices[a[2]] for a in acts if a[0] == "work") + sum(s.vers[a[2]]["cost"] for a in acts if a[0] == "verify")
        out = []
        g = self.gold[0]
        for a in acts:
            if (a[0] == "accept" and self.n_audit < self.p["audits"] and free and free_v > 0
                    and s.vers[g]["cost"] <= s.budget_left - spent and not any(s.vers[v]["human"] for v, _ in s.dirs[a[1]]["ver"])):
                out.append(("verify", a[1], g, free.pop(0)))
                free_v -= 1
                spent += s.vers[g]["cost"]
                self.n_audit += 1
            elif not (self.p["defer_accept"] and a[0] == "accept"):
                out.append(a)
        return out
