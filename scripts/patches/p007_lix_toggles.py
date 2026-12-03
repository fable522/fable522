p='qmp/bench/lix.py'
s=open(p).read()
a='''lookahead=2, commit=True)'''
b='''lookahead=2, commit=True, fill=True, defer=True)'''
assert a in s; s=s.replace(a,b)
a='''            elif self._ver_value(d, list(r["ver"]), self.p["lookahead"], 0.0, 0.0, rho_p)[1] is None:'''
b='''            elif (not self.p["defer"]) or self._ver_value(d, list(r["ver"]), self.p["lookahead"], 0.0, 0.0, rho_p)[1] is None:'''
assert a in s; s=s.replace(a,b)
a='''            elif g > 0:                            # marginal arm'''
b='''            elif g > 0 and self.p["fill"]:         # marginal arm'''
assert a in s; s=s.replace(a,b)
open(p,'w').write(s); print('ok')
