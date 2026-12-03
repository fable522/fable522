p='qmp/bench/policy_base.py'
s=open(p).read()
a='''            elif k == "rejected":
                a = e[1]
                if a[0] == "work":'''
b='''            elif k == "rejected":
                a = e[1]
                if len(a) > 1 and a[0] in ("work", "verify", "accept") and a[1] not in self.dirs:
                    continue                      # rejection of an invalid id: nothing to undo (v1.0.1 fix)
                if a[0] == "probe" and a[1] not in self.prem:
                    continue
                if a[0] == "work":'''
assert a in s; s=s.replace(a,b)
a='''    def issued(self, a):
        k = a[0]'''
b='''    def issued(self, a):
        k = a[0]
        if k in ("work", "verify", "accept", "retract") and a[1] not in self.dirs:
            return
        if k == "probe" and a[1] not in self.prem:
            return'''
assert a in s; s=s.replace(a,b)
open(p,'w').write(s); print('ok')
