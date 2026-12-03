p='qmp/bench/policy_base.py'
s=open(p).read()
a='''    def final(self, obs):     # default: no end-of-run action (Bayesian policies override)
        return []'''
b='''    def final(self, obs):
        """End of run: apply the policy's own acceptance/retraction rules to results that arrived at the horizon."""
        return [a for a in self.act(obs) if a[0] in ("accept", "retract")]'''
assert a in s; s=s.replace(a,b); open(p,'w').write(s)
p='qmp/bench/world.py'
s=open(p).read()
a='''def make_world(fam: dict, key: bytes) -> World:
    st = fam["structure"]'''
b='''def make_world(fam: dict, key: bytes) -> World:
    if "fixed" in fam:
        return _fixed_world(fam, key)
    st = fam["structure"]'''
assert a in s; s=s.replace(a,b)
s += '''

def _fixed_world(fam, key):
    """Explicit structure (tiny validation worlds): declared = true premises, no children."""
    fx = fam["fixed"]
    lat = _resolve_latent(fam)
    dirs = [Direction(x["id"], x["K"], x["claim"], tuple(sorted(x["S"])), None, True) for x in fx["directions"]]
    q = [p["q"] for p in fx["premises"]]
    w = World(fam, key, dirs, q, lat=lat)
    w.z = [1 if u(key, "z", p) < q[p] else 0 for p in range(len(q))]
    for k in sorted({x.claim for x in dirs}):
        w.cls[k] = cat(u(key, "class", k), lat["pi"])
    for x in dirs:
        w.S_true[x.id] = x.S
    return w
'''
open(p,'w').write(s)
p='qmp/bench/bounds.py'
s=open(p).read()
a='''def arms(fam, key):
    w = make_world(fam, key)
    lat = w.lat'''
b='''def arms(fam, key):
    w = make_world(fam, key)
    arm_list, theta = arms_from_world(fam, w, key)
    return w, arm_list, theta


def arms_from_world(fam, w, key):
    lat = w.lat'''
assert a in s; s=s.replace(a,b)
a='''        out.append((post, K, money, time, rho_f))
    return w, out, theta'''
b='''        out.append((post, K, money, time, rho_f))
    return out, theta'''
assert a in s; s=s.replace(a,b)
open(p,'w').write(s)
print('ok')
