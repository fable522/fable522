"""Vectorised per-direction ("arm") dynamic programming over the signal tree.

An arm at completed stage k with class posterior `post` evolves through K-k further stages; after each
stage a binary signal with P(1|c) = theta[c][stage] arrives. Values are computed *unnormalised*
(multiplied by the probability of reaching the node) and vectorised over G columns of resource prices
(lam = value per credit, mu = value per slot-tick).

Used by (a) the evaluator's rigorous upper bound (bounds.py) and (b) policies (lix.py, baselines).
"""
import numpy as np


def tree_levels(post, theta, k, K):
    """Signal tree from stage k. If theta is constant over the remaining stages the posterior depends only
    on the number of 1-signals, so nodes are merged into a lattice (node s at level i = s ones); values are
    per-path unnormalised, which makes the lattice recursion identical to the tree recursion."""
    w = np.asarray(post, dtype=float)[None, :]
    th_rem = theta[:, k:K]
    lattice = th_rem.shape[1] > 0 and bool(np.all(th_rem == th_rem[:, :1]))   # exact equality (v1.0.2; was allclose)
    levels = [w]
    for j in range(k, K):
        th = theta[:, j]
        if lattice:
            # node s at the next level: per-path weight post*th^s*(1-th)^(i+1-s), reached from parent s by a
            # 0-signal or from parent s-1 by a 1-signal (identical weights because th is stage-constant)
            w = np.concatenate([w * (1.0 - th), w[-1:] * th], axis=0)
        else:
            w = np.concatenate([w * (1.0 - th), w * th], axis=0)
        levels.append(w)
    return levels, lattice


def backward(levels, stage_money, stage_time, lam, mu, terminal, lattice=False):
    """terminal(w) -> (V, M, Tm) arrays (N, G), unnormalised per path, already maximised with 0 (stop).
    stage_money/stage_time: scalars or sequences (one per remaining stage). Returns per-column root value,
    expected money, expected time and whether continuing is chosen at the root."""
    V, M, Tm = terminal(levels[-1])
    L = len(levels) - 1
    sm = np.broadcast_to(np.asarray(stage_money, float), (L,)) if L else []
    st = np.broadcast_to(np.asarray(stage_time, float), (L,)) if L else []
    cont_root = None
    for i in range(L - 1, -1, -1):
        w = levels[i]
        P = w.sum(axis=1)[:, None]
        n = w.shape[0]
        charge = lam * sm[i] + mu * st[i]
        if lattice:
            a, b = slice(0, n), slice(1, n + 1)
        else:
            a, b = slice(0, n), slice(n, 2 * n)
        cont = V[a] + V[b] - P * charge[None, :]
        go = cont > 0
        V = np.where(go, cont, 0.0)
        M = np.where(go, M[a] + M[b] + P * sm[i], 0.0)
        Tm = np.where(go, Tm[a] + Tm[b] + P * st[i], 0.0)
        cont_root = go
    root_go = cont_root[0] if cont_root is not None else np.zeros(len(lam), bool)
    return V[0], M[0], Tm[0], root_go


def verifier_strategies(vers, human_left=10**9, free_human=True):
    """Single verifications and ordered pairs (second only after a first pass)."""
    idx = [i for i, v in enumerate(vers) if (not v["human"]) or human_left > 0]
    strat = [(i,) for i in idx]
    for i in idx:
        for j in idx:
            if i != j and not (vers[i]["human"] and vers[j]["human"] and human_left < 2):
                strat.append((i, j))
    return strat


def joint_pass(vers, seq):
    """P(all pass | type) for a verification sequence under the model of world_model.md Section 4."""
    pv = pn = 1.0
    pc_m = 1.0
    pc_h = 1.0
    prem_fam = {}
    pp_h = 1.0
    for i in seq:
        v = vers[i]
        pv *= 1.0 - v["beta"]
        pn *= v["alpha_nc"]
        if v["human"]:
            pc_h *= v["alpha_cm"]
            pp_h *= v["alpha_prem"]
        else:
            pc_m = min(pc_m, v["alpha_cm"])
            prem_fam[v["family"]] = min(prem_fam.get(v["family"], 1.0), v["alpha_prem"])
    pp = pp_h
    for x in prem_fam.values():
        pp *= x
    return pv, pn, pc_m * pc_h, pp


def policy_terminal(vals, rho_p, rho_f, kappa, pen, vers, fault, lam, mu, human_left=10**9):
    """Terminal value for a policy's own model: best verification strategy (none/single/pair), accept on all-pass."""
    strat = verifier_strategies(vers, human_left)
    pre = []
    for seq in strat:
        pv, pn, pc, pp = joint_pass(vers, seq)
        first = vers[seq[0]]
        p1v, p1n, p1c, p1p = joint_pass(vers, seq[:1])
        c1 = (first["cost"]) / (1 - fault)
        t1 = (first["dur"]) / (1 - fault)
        c2 = t2 = 0.0
        if len(seq) == 2:
            c2 = vers[seq[1]]["cost"] / (1 - fault)
            t2 = vers[seq[1]]["dur"] / (1 - fault)
        pre.append((pv, pn, pc, pp, p1v, p1n, p1c, p1p, c1, t1, c2, t2))
    rv, rnc, rcm, rpr = rho_p * rho_f, (1 - rho_f) * (1 - kappa), (1 - rho_f) * kappa, rho_f * (1 - rho_p)

    def terminal(w):
        P = w.sum(axis=1)[:, None]
        Ev = (w @ vals)[:, None]
        bestV = np.zeros((w.shape[0], len(lam)))
        bestM = np.zeros_like(bestV)
        bestT = np.zeros_like(bestV)
        for (pv, pn, pc, pp, p1v, p1n, p1c, p1p, c1, t1, c2, t2) in pre:
            p_first = rv * p1v + rnc * p1n + rcm * p1c + rpr * p1p
            gain = Ev * rv * pv - pen * P * (rnc * pn + rcm * pc + rpr * pp)
            money = P * (c1 + p_first * c2)
            time = P * (t1 + p_first * t2)
            val = gain - lam[None, :] * money - mu[None, :] * time
            better = val > bestV
            bestV = np.where(better, val, bestV)
            bestM = np.where(better, money, bestM)
            bestT = np.where(better, time, bestT)
        return bestV, bestM, bestT
    return terminal


def ub_terminal(vals, rho_f, vers, fault, lam, mu):
    """Evaluator bound terminal: validity type revealed at completion (information relaxation); a valid
    result is verified with the cheapest-expected-charge verifier until it passes; invalid results are
    never accepted. Value counted per route (over-counting relaxation)."""
    ch = np.full(len(lam), np.inf)
    cm = np.zeros(len(lam))
    ct = np.zeros(len(lam))
    for v in vers:
        k = 1.0 / ((1 - fault) * (1 - v["beta"]))
        c = (lam * v["cost"] + mu * v["dur"]) * k
        better = c < ch
        ch = np.where(better, c, ch)
        cm = np.where(better, v["cost"] * k, cm)
        ct = np.where(better, v["dur"] * k, ct)

    def terminal(w):
        P = w.sum(axis=1)[:, None]
        Ev = (w @ vals)[:, None]
        val = rho_f * (Ev - P * ch[None, :])
        go = val > 0
        return (np.where(go, val, 0.0), np.where(go, rho_f * P * cm[None, :], 0.0),
                np.where(go, rho_f * P * ct[None, :], 0.0))
    return terminal
