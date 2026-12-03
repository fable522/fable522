"""Shared policy-side machinery. Lives entirely in the policy process: it is built only from the public
init message and observation events (never from the world). All candidates share it so that
differences in results come from decision rules, not from privileged bookkeeping."""
import hashlib
import random

import numpy as np


class PolicyState:
    def __init__(self, msg):
        f = self.spec = msg["spec"]
        self.run_id = msg["run_id"]
        self.v = np.array(f["classes"]["v"], float)
        self.pi = np.array(f["classes"]["pi"], float)
        self.pi_child = np.array(f.get("pi_child") or f["classes"]["pi"], float)
        self.theta = np.array(f["theta"], float)
        self.models = f["models"]
        self.vers = f["verifiers"]
        self.W, self.V, self.T, self.B = f["W"], f["V"], f["T"], f["B"]
        self.fault = f["fault"]
        self.dirs = {}
        self.claims = {}
        for x in msg["directions"]:
            self._add(x)
        self.prem = {p["id"]: dict(q=p["q"], status=None, n_inc=0, busy=False) for p in msg["premises"]}
        self.t = 0
        self.budget_left = f["B"]
        self.free_slots = [(i, None) for i in range(self.W)]
        self.free_v = self.V
        self.human_left = f["human_cap"]
        self.prices = [m["cost"] for m in self.models]
        self.avail = [m.get("avail_from", 0) <= 0 for m in self.models]
        self.sub_done = set()
        self.vbusy = {}
        self.n_events = 0
        self.history = []          # (kind, ok) records usable for learning, e.g. verification outcomes

    def _add(self, x):
        r = dict(x)
        r.update(stage=0, sig=[], used=[], busy=False, ready=False, ver=[], accepted=False, dropped=False,
                 last_slot=None, child=x.get("parent", -1) >= 0)
        self.dirs[x["id"]] = r
        self.claims.setdefault(x["claim"], []).append(x["id"])

    # ------------------------------------------------------------------ folding observations
    def update(self, obs):
        self.t = obs["t"]
        self.budget_left = obs["budget_left"]
        self.free_slots = obs["free_slots"]
        self.free_v = obs["free_v"]
        self.human_left = obs["human_left"]
        self.prices = obs["prices"]
        self.avail = obs["avail"]
        for e in obs["events"]:
            self.n_events += 1
            k = e[0]
            if k == "work":
                _, d, j, sig, m, slot, reuse = e
                r = self.dirs[d]
                r["stage"] = j
                r["sig"].append(sig)
                r["used"].append(-1 if reuse else m)
                r["busy"] = False
                r["last_slot"] = slot
                if j == r["K"]:
                    r["ready"] = True
                if j == 1 and r.get("subtask") is not None:
                    self.sub_done.add(r["subtask"])
            elif k == "timeout":
                if e[1] == "work":
                    self.dirs[e[2]]["busy"] = False
                elif e[1] == "probe":
                    self.prem[e[2]]["busy"] = False
                else:
                    self.vbusy[e[2]] = self.vbusy.get(e[2], 1) - 1
            elif k == "probe":
                _, p, out = e
                pr = self.prem[p]
                pr["busy"] = False
                if out == "inconclusive":
                    pr["n_inc"] += 1
                else:
                    pr["status"] = out
                self.history.append(("probe", p, out))
            elif k == "verify":
                _, d, v, ok = e
                self.dirs[d]["ver"].append((v, ok))
                self.vbusy[d] = self.vbusy.get(d, 1) - 1
            elif k == "reveal":
                self._add(e[1])
            elif k == "premise_refuted":
                self.prem[e[1]]["status"] = "refuted"
            elif k == "rejected":
                a = e[1]
                if len(a) > 1 and a[0] in ("work", "verify", "accept") and a[1] not in self.dirs:
                    continue                      # rejection of an invalid id: nothing to undo (v1.0.1 fix)
                if a[0] == "probe" and a[1] not in self.prem:
                    continue
                if a[0] == "work":
                    self.dirs[a[1]]["busy"] = False
                elif a[0] == "probe":
                    self.prem[a[1]]["busy"] = False
                elif a[0] == "verify":
                    self.vbusy[a[1]] = self.vbusy.get(a[1], 1) - 1
                elif a[0] == "accept":
                    self.dirs[a[1]]["accepted"] = False

    def issued(self, a):
        k = a[0]
        if k in ("work", "verify", "accept", "retract") and a[1] not in self.dirs:
            return
        if k == "probe" and a[1] not in self.prem:
            return
        if k == "work":
            self.dirs[a[1]]["busy"] = True
        elif k == "probe":
            self.prem[a[1]]["busy"] = True
        elif k == "verify":
            self.vbusy[a[1]] = self.vbusy.get(a[1], 0) + 1
        elif k == "accept":
            self.dirs[a[1]]["accepted"] = True
        elif k == "retract":
            self.dirs[a[1]]["accepted"] = False

    # ------------------------------------------------------------------ Bayesian helpers
    def class_post(self, claim):
        ds = self.claims[claim]
        prior = self.pi_child if self.dirs[ds[0]]["child"] else self.pi
        w = prior.copy()
        for d in ds:
            for j, s in enumerate(self.dirs[d]["sig"]):
                th = self.theta[:, j]
                w = w * (th if s else 1.0 - th)
        tot = w.sum()
        return w / tot if tot > 0 else prior.copy()

    def q_post(self, p, q0=None):
        pr = self.prem[p]
        if pr["status"] == "proved":
            return 1.0
        if pr["status"] == "refuted":
            return 0.0
        q = pr["q"] if q0 is None else q0
        ps = self.spec["probe"]
        n = pr["n_inc"]
        a = q * (1 - ps["s"]) ** n
        b = (1 - q) * (1 - ps["r"]) ** n
        return a / (a + b) if a + b > 0 else 0.0

    def prem_factor(self, d, qmap=None):
        S = self.dirs[d]["S"]
        sp = self.spec["sp"]
        qs = {p: (qmap[p] if qmap and p in qmap else self.q_post(p)) for p in self.prem}
        f = 1.0
        for p in S:
            f *= qs[p] + (1 - qs[p]) * sp
        rest = [p for p in self.prem if p not in S]
        if rest:
            f *= 1.0 - self.spec["h"] * sum(1 - qs[p] for p in rest) / len(rest)
        return f

    def eps_of(self, m):
        return self.models[m]["eps"] if m >= 0 else self.models[0]["eps"]

    def noflaw_past(self, d):
        x = 1.0
        for m in self.dirs[d]["used"]:
            x *= 1.0 - self.eps_of(m)
        return x

    def type_prior(self, d, rho_p=None, rho_f=None):
        if rho_p is None:
            rho_p = self.prem_factor(d)
        if rho_f is None:
            rho_f = self.noflaw_past(d)
        k = self.spec["kappa"]
        return dict(valid=rho_p * rho_f, nc=(1 - rho_f) * (1 - k), cm=(1 - rho_f) * k, prem=rho_f * (1 - rho_p))

    def type_post(self, d, ver=None, rho_p=None):
        """Exact posterior over validity types given verification records (comonotone blind spots tracked
        as intervals of the shared uniforms)."""
        pri = self.type_prior(d, rho_p)
        ver = self.dirs[d]["ver"] if ver is None else ver
        lik = dict(valid=1.0, nc=1.0, cm=1.0, prem=1.0)
        lo, hi = 0.0, 1.0
        fam = {}
        for v, ok in ver:
            vd = self.vers[v]
            lik["valid"] *= (1 - vd["beta"]) if ok else vd["beta"]
            lik["nc"] *= vd["alpha_nc"] if ok else 1 - vd["alpha_nc"]
            if vd["human"]:
                lik["cm"] *= vd["alpha_cm"] if ok else 1 - vd["alpha_cm"]
                lik["prem"] *= vd["alpha_prem"] if ok else 1 - vd["alpha_prem"]
            else:
                if ok:
                    hi = min(hi, vd["alpha_cm"])
                else:
                    lo = max(lo, vd["alpha_cm"])
                a, b = fam.get(vd["family"], (0.0, 1.0))
                fam[vd["family"]] = (a, min(b, vd["alpha_prem"])) if ok else (max(a, vd["alpha_prem"]), b)
        lik["cm"] *= max(0.0, hi - lo)
        for a, b in fam.values():
            lik["prem"] *= max(0.0, b - a)
        post = {t: pri[t] * lik[t] for t in pri}
        z = sum(post.values())
        if z <= 0:
            return pri, (lo, hi), fam
        return {t: x / z for t, x in post.items()}, (lo, hi), fam

    def p_pass(self, d, v, post, cm_iv, fam):
        vd = self.vers[v]
        p = post["valid"] * (1 - vd["beta"]) + post["nc"] * vd["alpha_nc"]
        if vd["human"]:
            p += post["cm"] * vd["alpha_cm"] + post["prem"] * vd["alpha_prem"]
        else:
            lo, hi = cm_iv
            p += post["cm"] * (max(0.0, min(hi, vd["alpha_cm"]) - lo) / (hi - lo) if hi > lo else 0.0)
            a, b = fam.get(vd["family"], (0.0, 1.0))
            p += post["prem"] * (max(0.0, min(b, vd["alpha_prem"]) - a) / (b - a) if b > a else 0.0)
        return p

    def vbar(self, d):
        return float(self.class_post(self.dirs[d]["claim"]) @ self.v)

    def accept_value(self, d, rho_p=None, ver=None):
        post, _, _ = self.type_post(d, ver, rho_p)
        return post["valid"] * self.vbar(d) - (1 - post["valid"]) * self.spec["pen"]

    def claim_taken(self, d):
        return any(self.dirs[e]["accepted"] for e in self.claims[self.dirs[d]["claim"]] if e != d)

    def open_dirs(self):
        return [r for r in self.dirs.values() if not r["ready"] and not r["dropped"]]

    def model_ok(self, m):
        return self.avail[m]

    def cheapest_model(self):
        c = [(self.prices[m], m) for m in range(len(self.models)) if self.avail[m]]
        return min(c)[1]

    def cheapest_verifier(self):
        return min(range(len(self.vers)), key=lambda v: (self.vers[v]["cost"], v))


class Policy:
    name = "base"
    ctrl = "code"            # registered control-charge model (enforced by the environment, not trusted from the policy)
    defaults = {}
    space = {}               # declared tuning space: name -> list of values

    def __init__(self, **params):
        self.p = dict(self.defaults)
        self.p.update(params)

    def init(self, msg):
        self.s = PolicyState(msg)
        seed = int.from_bytes(hashlib.sha256((self.name + msg["run_id"]).encode()).digest()[:8], "big")
        self.rng = random.Random(seed)
        self.setup()

    def setup(self):
        pass

    def decide(self, obs):
        self.s.update(obs)
        acts = self.final(obs) if obs["final"] else self.act(obs)
        for a in acts:
            self.s.issued(a)
        return acts

    def final(self, obs):
        """End of run: apply the policy's own acceptance/retraction rules to results that arrived at the horizon."""
        return [a for a in self.act(obs) if a[0] in ("accept", "retract")]

    def act(self, obs):
        raise NotImplementedError
