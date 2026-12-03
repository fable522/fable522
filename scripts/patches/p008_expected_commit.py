p='qmp/bench/lix.py'
s=open(p).read()
a='''            if r["stage"] > 0 and V[0] > 1e-12 and go[0] and m >= 0:
                committed += (r["K"] - r["stage"]) * s.prices[m] + vmin'''
b='''            if r["stage"] > 0 and V[0] > 1e-12 and go[0] and m >= 0:
                committed += float(M[0])               # expected remaining spend under the arm's own priced policy
                n_open_cont += 1'''
assert a in s; s=s.replace(a,b)
a='''        work, committed = [], 0.0'''
b='''        work, committed, n_open_cont = [], 0.0, 0
        n_wait = sum(1 for d in active if s.dirs[d]["ready"] and not s.dirs[d]["accepted"])'''
assert a in s; s=s.replace(a,b)
a='''            if V[0] > 1e-12 and go[0] and m >= 0:
                work.append((g, d, m, True))'''
b='''            if V[0] > 1e-12 and go[0] and m >= 0:
                work.append((g, d, m, True, float(M[0])))'''
assert a in s; s=s.replace(a,b)
a='''                V0, _, _, go0, mod0 = self.arm(d, a_ * rl, a_ * rm, qm, ("fair", rl, rm, g))
                if V0[0] > 1e-12 and go0[0] and mod0[0] >= 0:
                    work.append((g, d, int(mod0[0]), False))'''
b='''                V0, M0, _, go0, mod0 = self.arm(d, a_ * rl, a_ * rm, qm, ("fair", rl, rm, g))
                if V0[0] > 1e-12 and go0[0] and mod0[0] >= 0:
                    work.append((g, d, int(mod0[0]), False, float(M0[0])))'''
assert a in s; s=s.replace(a,b)
a='''        uncommitted = s.budget_left - committed
        for g, d, m, main in work:'''
b='''        uncommitted = s.budget_left - committed
        vdur = min(v["dur"] for v in s.vers)
        vcap_left = s.V * max(0, s.T - s.t) - (n_wait + n_open_cont) * vdur   # verifier capacity not yet spoken for
        for g, d, m, main, exp_cost in work:'''
assert a in s; s=s.replace(a,b)
a='''            if r["stage"] == 0 and self.p["commit"]:
                full = r["K"] * s.prices[m] + vmin
                if full > uncommitted + 1e-9:
                    continue                       # starting it now risks stranding sunk work
                uncommitted -= full'''
b='''            if r["stage"] == 0 and self.p["commit"]:
                if exp_cost > uncommitted + 1e-9 or vdur > vcap_left:
                    continue                       # starting it now risks stranding work or unverifiable results
                uncommitted -= exp_cost
                vcap_left -= vdur'''
assert a in s; s=s.replace(a,b)
open(p,'w').write(s); print('ok')
