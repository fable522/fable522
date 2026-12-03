"""World generation: public structure + evaluator-owned latent state, from (family, world key)."""
from dataclasses import dataclass, field

from .rng import u, cat


@dataclass
class Direction:
    id: int
    K: int
    claim: int
    S: tuple            # declared premises (public)
    subtask: object     # shared first-stage subtask id or None (public)
    visible: bool
    parent: int = -1


@dataclass
class World:
    fam: dict
    key: bytes
    dirs: list
    q: list                 # public premise priors
    # ---- latent (never sent to a policy) ----
    z: list = field(default_factory=list)
    cls: dict = field(default_factory=dict)        # claim -> class
    S_true: dict = field(default_factory=dict)     # direction -> tuple
    child_of: dict = field(default_factory=dict)   # parent id -> child id
    forced: list = field(default_factory=list)     # [(p, t_reveal)]
    lat: dict = field(default_factory=dict)        # resolved latent parameters

    def public_dir(self, d):
        x = self.dirs[d]
        return dict(id=x.id, K=x.K, claim=x.claim, S=list(x.S), subtask=x.subtask, parent=x.parent)


def _resolve_latent(fam):
    L = fam.get("latent", {}) or {}
    lat = dict(
        pi=L.get("pi", fam["classes"]["pi"]),
        pi_child=L.get("pi_child", fam.get("pi_child") or fam["classes"]["pi"]),
        theta=L.get("theta", fam["theta"]),
        kappa=L.get("kappa", fam["kappa"]),
        h=L.get("h", fam["h"]), sp=L.get("sp", fam["sp"]),
        q_shift=L.get("q_shift", 0.0),
        eps_scale=L.get("eps_scale", 1.0),
        eps_changes=sorted(L.get("eps_changes", [])),
        probe=dict(fam["probe"], **L.get("probe", {})),
        verifiers=[dict(v, **(L.get("verifiers", [{}] * len(fam["verifiers"]))[i] if i < len(L.get("verifiers", [])) else {}))
                   for i, v in enumerate(fam["verifiers"])],
        corr_premises=L.get("corr_premises", 0.0),
    )
    return lat


def make_world(fam: dict, key: bytes) -> World:
    if "fixed" in fam:
        return _fixed_world(fam, key)
    st = fam["structure"]
    lat = _resolve_latent(fam)
    Dlo, Dhi = st["D"]
    D = Dlo + int(u(key, "D") * (Dhi - Dlo + 1))
    P = st.get("P", 0)
    qlo, qhi = st.get("q", (0.5, 0.95))
    forced_q = st.get("forced_q", {})
    q = [forced_q.get(p, qlo + u(key, "q", p) * (qhi - qlo)) for p in range(P)]
    hub = st.get("hub", 1.0)
    wts = [(p + 1) ** (-hub) for p in range(P)]
    Klo, Khi = st["K"]
    dlo, dhi = st.get("decl", (0, 0))
    dirs, claim_of = [], []
    n_claims = 0
    for d in range(D):
        K = Klo + int(u(key, "K", d) * (Khi - Klo + 1))
        nd = min(P, dlo + int(u(key, "nd", d) * (dhi - dlo + 1)))
        avail = list(range(P))
        S = []
        for i in range(nd):
            ws = [wts[p] for p in avail]
            tot = sum(ws)
            p = avail[cat(u(key, "dp", d, i), [w / tot for w in ws])]
            S.append(p)
            avail.remove(p)
        if d > 0 and u(key, "alt", d) < st.get("alt_frac", 0.0):
            claim = claim_of[int(u(key, "altw", d) * d)]
        else:
            claim = n_claims
            n_claims += 1
        claim_of.append(claim)
        sub = int(u(key, "sub", d) * st.get("n_subtasks", 1)) if u(key, "reuse", d) < st.get("reuse_frac", 0.0) else None
        dirs.append(Direction(d, K, claim, tuple(sorted(S)), sub, True))
    w = World(fam, key, dirs, q, lat=lat)
    # ---- latent ----
    qs = [min(1.0, max(0.0, qq + lat["q_shift"])) for qq in q]
    forced = list((fam.get("latent", {}) or {}).get("forced_false", []))
    forced_ps = {p for p, _ in forced}
    rho_c = lat["corr_premises"]  # optional common factor across premises (sealed regimes)
    common = u(key, "zc")
    w.z = []
    for p in range(P):
        if p in forced_ps:
            w.z.append(0)
            continue
        x = common if (rho_c > 0 and u(key, "zcsel", p) < rho_c) else u(key, "z", p)
        w.z.append(1 if x < qs[p] else 0)
    w.forced = forced
    for k in range(n_claims):
        w.cls[k] = cat(u(key, "class", k), lat["pi"])
    for d in range(D):
        decl = dirs[d].S
        St = [p for p in decl if u(key, "sp", d, p) >= lat["sp"]]
        rest = [p for p in range(P) if p not in decl]
        if rest and u(key, "hid", d) < lat["h"]:
            St.append(rest[int(u(key, "hidp", d) * len(rest))])
        w.S_true[d] = tuple(sorted(St))
    # latent children (one level), revealed when the parent completes
    for d in range(D):
        if u(key, "child", d) < fam.get("psi", 0.0):
            cid = len(w.dirs)
            K = Klo + int(u(key, "childK", d) * (Khi - Klo + 1))
            claim = n_claims
            n_claims += 1
            w.cls[claim] = cat(u(key, "class", claim), lat["pi_child"])
            w.dirs.append(Direction(cid, K, claim, dirs[d].S, None, False, parent=d))
            w.S_true[cid] = w.S_true[d]
            w.child_of[d] = cid
    return w


def prem_ok(w: World, d: int) -> bool:
    return all(w.z[p] for p in w.S_true[d])


def eps_true(w: World, m: int, t: float) -> float:
    e = w.fam["models"][m]["eps"]
    for t0, mm, ee in w.lat["eps_changes"]:
        if mm == m and t >= t0:
            e = ee
    return min(1.0, e * w.lat["eps_scale"])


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
