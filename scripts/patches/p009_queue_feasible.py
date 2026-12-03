p='qmp/bench/lix.py'
s=open(p).read()
a='''            if r["stage"] == 0 and self.p["commit"]:
                if exp_cost > uncommitted + 1e-9 or vdur > vcap_left:
                    continue                       # starting it now risks stranding work or unverifiable results
                uncommitted -= exp_cost
                vcap_left -= vdur'''
b='''            if r["stage"] == 0 and self.p["commit"]:
                queue = n_wait + n_open_cont + n_started
                finish = s.t + r["K"] * s.models[m]["dur"] + (queue / s.V + 1) * vdur
                if exp_cost > uncommitted + 1e-9 or vdur > vcap_left or finish > s.T:
                    continue                       # starting it now risks stranding work or unverifiable results
                uncommitted -= exp_cost
                vcap_left -= vdur
                n_started += 1'''
assert a in s; s=s.replace(a,b)
a='''        for g, d, m, main, exp_cost in work:'''
b='''        n_started = 0
        for g, d, m, main, exp_cost in work:'''
assert a in s; s=s.replace(a,b)
open(p,'w').write(s); print('ok')
