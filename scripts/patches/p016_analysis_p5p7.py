p='scripts/analyze.py'
s=open(p).read()
a='''    os.makedirs("results/analysis", exist_ok=True)'''
b='''    # P5: control spend share in F02; P6: rare-result capture vs exploration-first reference; P7: ablation rule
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
    os.makedirs("results/analysis", exist_ok=True)'''
assert a in s; s=s.replace(a,b)
a='''    print("P3", json.dumps(out["P3"]))'''
b='''    print("P3", json.dumps(out["P3"]))
    for k in ("P5", "P6", "P7"):
        if k in out:
            print(k, json.dumps(out[k]))'''
assert a in s; s=s.replace(a,b)
open(p,'w').write(s); print('ok')
