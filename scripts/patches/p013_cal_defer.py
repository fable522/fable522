p='qmp/bench/lix_cal.py'
s=open(p).read()
a='''    defaults = dict(LIX.defaults, audits=2, eps_sd=1.0, a_sd=1.5)'''
b='''    defaults = dict(LIX.defaults, audits=3, eps_sd=2.0, a_sd=2.5, defer_accept=True)'''
assert a in s; s=s.replace(a,b)
a='''    def act(self, obs):
        self.calibrate()
        acts = super().act(obs)
        s = self.s
        if self.n_audit >= self.p["audits"] or not self.gold or s.human_left <= 0:
            return acts'''
b='''    def final(self, obs):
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
            return [a for a in acts if not (self.p["defer_accept"] and a[0] == "accept")]'''
assert a in s; s=s.replace(a,b)
a='''            else:
                out.append(a)
        return out'''
b='''            elif not (self.p["defer_accept"] and a[0] == "accept"):
                out.append(a)
        return out'''
assert a in s; s=s.replace(a,b)
open(p,'w').write(s); print('ok')
