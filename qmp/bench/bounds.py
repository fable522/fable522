"""Rigorous evaluator-side upper bound on E[score] for ANY non-anticipating policy (QMP-BENCH-1).

UB(world) = min over (lam, mu) >= 0 on a grid (+ local refinement) of
            lam*B + mu*W*T + sum_d W_d(lam, mu; xi)
where xi reveals premise truths z, true dependency sets, latent children, classes of multi-route claims and
shared-subtask flaw draws; each arm is relaxed to the dominated model (min cost, min duration, min flaw rate
over all models and times), no reload surcharge, no verifier/human/slot-type limits, and its validity type is
revealed when its candidate completes. W_d is the exact optimal single-arm value of the priced problem (signal-
tree DP). Proof: docs/03_math_spec.md, Theorem 1. Every evaluated (lam, mu) yields a valid bound; the minimum
over evaluated points is reported, so optimisation error can only loosen (never invalidate) the bound.
"""
import numpy as np

from .armdp import tree_levels, backward, ub_terminal
from .rng import u
from .world import make_world, prem_ok

LAMG = np.concatenate([[0.0], np.logspace(-2.5, 2, 28)])
MUG = np.concatenate([[0.0], np.logspace(-3.5, 1, 16)])


def _menu(fam, w):
    lat = w.lat
    costs, durs, epss = [], [], []
    for m, md in enumerate(fam["models"]):
        c = [md["cost"]] + [ev[3] for ev in fam.get("events", []) if ev[0] == "price" and ev[2] == m]
        costs.append(min(c))
        durs.append(md["dur"])
        e = [md["eps"]] + [ee for t0, mm, ee in lat["eps_changes"] if mm == m]
        # eps_changes may override from t=0, in which case the nominal value never occurs
        if any(mm == m and t0 <= 0 for t0, mm, ee in lat["eps_changes"]):
            e = [ee for t0, mm, ee in lat["eps_changes"] if mm == m]
        epss.append(min(1.0, min(e) * lat["eps_scale"]))
    return min(costs), min(durs), min(epss)


def arms(fam, key):
    w = make_world(fam, key)
    arm_list, theta = arms_from_world(fam, w, key)
    return w, arm_list, theta


def arms_from_world(fam, w, key):
    lat = w.lat
    f = fam
    c_min, d_min, e_min = _menu(f, w)
    st = f["structure"]
    fault = f["fault"]
    theta = np.array(lat["theta"], float)
    nroutes = {}
    for x in w.dirs:
        nroutes[x.claim] = nroutes.get(x.claim, 0) + 1
    vmin_dur = min(v["dur"] for v in _bound_verifiers(fam, w))
    out = []
    for x in w.dirs:
        if not prem_ok(w, x.id):
            continue
        if x.K * d_min + vmin_dur > f["T"]:
            continue
        K = x.K
        rho_f = (1 - e_min) ** K
        money = [c_min / (1 - fault)] * K
        time = [d_min / (1 - fault)] * K
        if x.subtask is not None:
            if u(key, "flawsub", x.subtask) < e_min:
                continue
            rho_f = (1 - e_min) ** (K - 1)
            money[0] = min(c_min, st.get("reuse_cost", 0.1)) / (1 - fault)
            time[0] = min(d_min, 1) / (1 - fault)
        C = len(f["classes"]["v"])
        if nroutes[x.claim] > 1:
            post = np.zeros(C)
            post[w.cls[x.claim]] = 1.0
        else:
            post = np.array(lat["pi_child"] if x.parent >= 0 else lat["pi"], float)
        out.append((post, K, money, time, rho_f))
    return out, theta


def _bound_verifiers(fam, w):
    """Outcome probabilities from the latent card; charges and durations as low as either card allows (admission
    uses the public card, so the relaxation must not use a larger latent cost/duration) — v1.0.2 fix."""
    out = []
    for pub, lat in zip(fam["verifiers"], w.lat["verifiers"]):
        out.append(dict(lat, cost=min(pub["cost"], lat["cost"]), dur=min(pub["dur"], lat["dur"])))
    return out


def _eval(arm_list, theta, vals, vers, fault, B, cap, lam, mu):
    tot = lam * B + mu * cap
    for post, K, money, time, rho_f in arm_list:
        levels, lat = tree_levels(post, theta, 0, K)
        term = ub_terminal(vals, rho_f, vers, fault, lam, mu)
        V, _, _, _ = backward(levels, money, time, lam, mu, term, lat)
        tot = tot + V
    return tot


def upper_bound(fam, key, refine=True):
    w, arm_list, theta = arms(fam, key)
    vals = np.array(fam["classes"]["v"], float)
    vers = _bound_verifiers(fam, w)
    B, cap = fam["B"], fam["W"] * fam["T"]
    GLm = np.repeat(LAMG, len(MUG))
    GMm = np.tile(MUG, len(LAMG))
    L = _eval(arm_list, theta, vals, vers, fam["fault"], B, cap, GLm, GMm)
    i = int(np.argmin(L))
    best, lam, mu = float(L[i]), float(GLm[i]), float(GMm[i])
    if refine and arm_list:
        for scale in (0.5, 0.2, 0.08):
            fl = np.clip(lam * (1 + scale * np.linspace(-1, 1, 9)), 0, None)
            fm = np.clip(mu * (1 + scale * np.linspace(-1, 1, 9)), 0, None)
            gl = np.repeat(fl, len(fm))
            gm = np.tile(fm, len(fl))
            Lr = _eval(arm_list, theta, vals, vers, fam["fault"], B, cap, gl, gm)
            j = int(np.argmin(Lr))
            if Lr[j] < best:
                best, lam, mu = float(Lr[j]), float(gl[j]), float(gm[j])
    return dict(ub=best, lam=lam, mu=mu, n_arms=len(arm_list))
