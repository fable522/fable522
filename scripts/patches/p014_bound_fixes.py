p='qmp/bench/armdp.py'
s=open(p).read()
a='''    lattice = th_rem.shape[1] > 0 and np.allclose(th_rem, th_rem[:, :1])'''
b='''    lattice = th_rem.shape[1] > 0 and bool(np.all(th_rem == th_rem[:, :1]))   # exact equality (v1.0.2; was allclose)'''
assert a in s; s=s.replace(a,b); open(p,'w').write(s)
p='qmp/bench/bounds.py'
s=open(p).read()
a='''    vmin_dur = min(v["dur"] for v in lat["verifiers"])
    out = []'''
b='''    vmin_dur = min(v["dur"] for v in _bound_verifiers(fam, w))
    out = []'''
assert a in s; s=s.replace(a,b)
a='''def _eval(arm_list'''
b='''def _bound_verifiers(fam, w):
    """Outcome probabilities from the latent card; charges and durations as low as either card allows (admission
    uses the public card, so the relaxation must not use a larger latent cost/duration) — v1.0.2 fix."""
    out = []
    for pub, lat in zip(fam["verifiers"], w.lat["verifiers"]):
        out.append(dict(lat, cost=min(pub["cost"], lat["cost"]), dur=min(pub["dur"], lat["dur"])))
    return out


def _eval(arm_list'''
assert a in s; s=s.replace(a,b)
a='''    vals = np.array(fam["classes"]["v"], float)
    vers = w.lat["verifiers"]
    B, cap = fam["B"], fam["W"] * fam["T"]'''
b='''    vals = np.array(fam["classes"]["v"], float)
    vers = _bound_verifiers(fam, w)
    B, cap = fam["B"], fam["W"] * fam["T"]'''
assert a in s; s=s.replace(a,b)
open(p,'w').write(s)
p='qmp/bench/tiny.py'
s=open(p).read()
s=s.replace('from .bounds import arms_from_world, LAMG, MUG, _eval','from .bounds import arms_from_world, LAMG, MUG, _eval, _bound_verifiers')
s=s.replace('L = _eval(arm_list, theta, vals, w.lat["verifiers"], fam["fault"]','L = _eval(arm_list, theta, vals, _bound_verifiers(fam, w), fam["fault"]')
open(p,'w').write(s)
print('ok')
