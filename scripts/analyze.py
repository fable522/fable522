"""Analysis of the pre-registered evaluation (protocol D05 §§4-6). Usage: analyze.py FAMILIES [tag]
Writes results/analysis/summary.json and prints tables."""
import json
import os
import sys

sys.path.insert(0, ".")
import numpy as np

ABL = {"LIX_NOPROBE", "LIX_FIXVER", "LIX_NOPRICE", "LIX_NOCOMMIT"}
RNG = np.random.default_rng(20261203)
NB = 10000


def load(fam, tag=""):
    ub = np.array([x["ub"] for x in json.load(open(f"results/eval/ub_{fam}.json"))])
    runs = {}
    for line in open(f"results/eval/{fam}{tag}.jsonl"):
        r = json.loads(line)
        runs.setdefault(r["policy"], {})[r["index"]] = r
    n = len(ub)
    S = {p: np.array([d[i]["score"] for i in range(n)]) for p, d in runs.items() if len(d) == n}
    return ub, S, runs


def holm(pvals):
    order = np.argsort(pvals)
    m = len(pvals)
    adj = np.empty(m)
    run = 0.0
    for k, i in enumerate(order):
        run = max(run, (m - k) * pvals[i])
        adj[i] = min(1.0, run)
    return adj


def main():
    fams = sys.argv[1].split(",")
    tag = sys.argv[2] if len(sys.argv) > 2 else ""
    data = {f: load(f, tag) for f in fams}
    pols = sorted(set.intersection(*[set(data[f][1]) for f in fams]))
    comp = [p for p in pols if p != "LIX" and p not in ABL]
    out = dict(families=fams, cr={}, per_family={}, boot={})
    idx = {f: RNG.integers(0, len(data[f][0]), size=(NB, len(data[f][0]))) for f in fams}
    bcr = {}
    for f in fams:
        ub, S, runs = data[f]
        out["cr"][f] = {p: float(S[p].mean() / ub.mean()) for p in pols}
        I = idx[f]
        ubm = ub[I].mean(axis=1)
        bcr[f] = {p: S[p][I].mean(axis=1) / ubm for p in pols}
        # P8: mean(S - UB) not significantly positive
        p8 = {}
        for p in pols:
            dlt = S[p] - ub
            se = dlt.std(ddof=1) / np.sqrt(len(dlt))
            p8[p] = dict(mean=float(dlt.mean()), upper99=float(dlt.mean() + 2.326 * se),
                         viol=bool(dlt.mean() - 2.326 * se > 0))
        bstar = max(comp, key=lambda p: out["cr"][f][p])
        diff = bcr[f]["LIX"] - bcr[f][bstar]
        pd = dict(b_star=bstar, cr_lix=out["cr"][f]["LIX"], cr_bstar=out["cr"][f][bstar],
                  dcr=float(out["cr"][f]["LIX"] - out["cr"][f][bstar]),
                  ci95=[float(np.quantile(diff, 0.025)), float(np.quantile(diff, 0.975))],
                  p_le0=float(np.mean(diff <= 0)), p_le_m002=float(np.mean(diff <= -0.02)),
                  gc=float(((1 - out["cr"][f][bstar]) - (1 - out["cr"][f]["LIX"])) / (1 - out["cr"][f][bstar]))
                  if out["cr"][f][bstar] < 1 else None,
                  ablations={a: float(out["cr"][f]["LIX"] - out["cr"][f][a]) for a in ABL if a in out["cr"][f]},
                  p8_violations=[p for p in pols if p8[p]["viol"]],
                  invalid_per_run={p: float(np.mean([runs[p][i]["n_invalid"] for i in runs[p]])) for p in pols},
                  ctrl_share={p: float(np.sum([runs[p][i]["ctrl_spent"] for i in runs[p]]) /
                                       max(1e-9, np.sum([runs[p][i]["spent"] for i in runs[p]]))) for p in pols},
                  jack={p: (int(sum(min(1, runs[p][i]["jack_capt"]) for i in runs[p] if runs[p][i]["jack_avail"] > 0)),
                            int(sum(1 for i in runs[p] if runs[p][i]["jack_avail"] > 0))) for p in pols},
                  cpu={p: float(np.mean([runs[p][i]["cpu"] for i in runs[p]])) for p in pols})
        out["per_family"][f] = pd
    # Holm across families for superiority and non-inferiority (one-sided bootstrap p-values)
    ps = np.array([max(out["per_family"][f]["p_le0"], 1.0 / NB) for f in fams])
    pn = np.array([max(out["per_family"][f]["p_le_m002"], 1.0 / NB) for f in fams])
    for f, a, b in zip(fams, holm(ps), holm(pn)):
        out["per_family"][f]["holm_p_superior"] = float(a)
        out["per_family"][f]["holm_p_noninferior"] = float(b)
    # P1: worst-family shortfall, P3: aggregate gap closure
    best = {f: max(out["cr"][f][p] for p in pols if p not in ABL) for f in fams}
    mr = {p: max(best[f] - out["cr"][f][p] for f in fams) for p in pols}
    out["MR"] = mr
    mean_cr = {p: float(np.mean([out["cr"][f][p] for f in fams])) for p in pols}
    out["mean_cr"] = mean_cr
    b = max(comp, key=lambda p: mean_cr[p])
    Rb, Rl = 1 - mean_cr[b], 1 - mean_cr["LIX"]
    out["P3"] = dict(best_fixed=b, regret_best=Rb, regret_lix=Rl, gap_closure=(Rb - Rl) / Rb)
    bbest = {f: np.max(np.stack([bcr[f][p] for p in pols if p not in ABL]), axis=0) for f in fams}
    bmr = {p: np.max(np.stack([bbest[f] - bcr[f][p] for f in fams]), axis=0) for p in pols}
    bmc = {p: np.mean(np.stack([bcr[f][p] for f in fams]), axis=0) for p in pols}
    gcb = ((1 - bmc[b]) - (1 - bmc["LIX"])) / (1 - bmc[b])
    out["P3"]["gc_ci95"] = [float(np.quantile(gcb, 0.025)), float(np.quantile(gcb, 0.975))]
    bc = min((p for p in comp), key=lambda p: mr[p])
    dmr = bmr[bc] - bmr["LIX"]
    out["P1"] = dict(best_competitor_by_MR=bc, MR_lix=mr["LIX"], MR_best_comp=mr[bc],
                     reduction=(mr[bc] - mr["LIX"]) / mr[bc] if mr[bc] > 0 else None,
                     dMR_ci95=[float(np.quantile(dmr, 0.025)), float(np.quantile(dmr, 0.975))],
                     MR_all={p: round(v, 4) for p, v in sorted(mr.items(), key=lambda kv: kv[1])})
    # P5: control spend share in F02; P6: rare-result capture vs exploration-first reference; P7: ablation rule
    if "F02" in fams:
        out["P5"] = dict(F02_ctrl_share_LIX=out["per_family"]["F02"]["ctrl_share"]["LIX"], ceiling=0.10)

    def wilson(k, n, z=1.96):
        if n == 0:
            return (float("nan"),) * 3
        ph = k / n
        den = 1 + z * z / n
        c = (ph + z * z / (2 * n)) / den
        h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
        return ph, c - h, c + h
    jl = [sum(out["per_family"][f]["jack"]["LIX"][i] for f in fams) for i in (0, 1)]
    jb = [sum(out["per_family"][f]["jack"]["BANDIT_SH"][i] for f in fams) for i in (0, 1)] if "BANDIT_SH" in pols else [0, 0]
    out["P6"] = dict(LIX=wilson(*jl), BANDIT_SH=wilson(*jb), diff=(jl[0] / max(1, jl[1]) - jb[0] / max(1, jb[1])),
                     n_worlds_with_jackpot=jl[1], margin=-0.05)
    p7 = {}
    for a in sorted(ABL):
        d = [out["per_family"][f]["ablations"].get(a) for f in fams]
        p7[a] = dict(max_gain=float(max(d)), max_harm=float(min(d)), retain=bool(max(d) >= 0.02))
    out["P7"] = p7
    os.makedirs("results/analysis", exist_ok=True)
    name = "summary" + ("_" + "_".join(fams) if len(fams) < 12 else "") + tag
    json.dump(out, open(f"results/analysis/{name}.json", "w"), indent=1)
    print("CR table")
    print("policy".ljust(14) + "".join(f.rjust(7) for f in fams) + "   mean    MR")
    for p in sorted(pols, key=lambda p: -mean_cr[p]):
        print(p.ljust(14) + "".join(f"{out['cr'][f][p]:7.3f}" for f in fams) + f" {mean_cr[p]:6.3f} {mr[p]:6.3f}")
    print("\nper family: b*, dCR [95% CI], holm p(sup), holm p(noninf), GC, P8 violations")
    for f in fams:
        d = out["per_family"][f]
        print(f"{f} {d['b_star']:12s} {d['dcr']:+.3f} [{d['ci95'][0]:+.3f},{d['ci95'][1]:+.3f}] "
              f"{d['holm_p_superior']:.4f} {d['holm_p_noninferior']:.4f} GC={d['gc'] if d['gc'] is None else round(d['gc'],3)} "
              f"P8={d['p8_violations']}")
    print("\nP1", json.dumps({k: v for k, v in out["P1"].items() if k != "MR_all"}))
    print("P3", json.dumps(out["P3"]))
    for k in ("P5", "P6", "P7"):
        if k in out:
            print(k, json.dumps(out[k]))


if __name__ == "__main__":
    main()
