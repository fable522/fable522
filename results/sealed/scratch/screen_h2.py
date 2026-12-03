"""Screen H2 candidates on the design stream only. Never uses eval or sealed."""
import copy
import json
import sys
from concurrent.futures import ProcessPoolExecutor

from qmp.bench.families import FAMILIES

POLICIES = ["LIX", "FIFO", "GREEDY", "VOI_MYOPIC", "MARKET", "V1_RULES", "HYBRID", "COORDINATOR", "STRONG"]
ALL_POLICIES = POLICIES + ["BANDIT_SH", "BLACKBOARD", "QD_NICHE", "SINGLE_AGENT", "RANDOM"]


def _f01():
    return copy.deepcopy(FAMILIES["F01"])


def c_invert():
    """Published signal table is reversed; breakthroughs are more common than the prospectus."""
    f = _f01()
    f["name"] = "H2"
    f["T"] = 40
    f["B"] = 50.0
    f["pen"] = 1.0
    f["psi"] = 0.0
    f["h"] = 0.05
    f["sp"] = 0.05
    f["kappa"] = 0.20
    f["fault"] = 0.02
    f["reload"] = 0.08
    f["classes"] = dict(v=[0.5, 1.5, 4.0, 30.0], pi=[0.42, 0.40, 0.15, 0.03])
    f["theta"] = [[0.18] * 8, [0.38] * 8, [0.62] * 8, [0.88] * 8]
    f["models"] = [
        dict(name="cheap", cost=1.0, dur=2, eps=0.04),
        dict(name="strong", cost=2.4, dur=3, eps=0.015),
    ]
    f["probe"] = dict(cost=0.9, dur=2, r=0.50, s=0.30)
    f["structure"].update(dict(D=(16, 22), K=(3, 4), P=3, q=(0.82, 0.96), decl=(0, 1),
                               alt_frac=0.05, reuse_frac=0.0))
    f["latent"] = dict(
        pi=[0.22, 0.28, 0.22, 0.28],
        theta=[[0.90] * 8, [0.62] * 8, [0.35] * 8, [0.10] * 8],
    )
    return f


def c_cheap_blind():
    """Cheap model has silently degraded; machine checklists do not catch that error class."""
    return _cheap(pen=2.5, B=58.0, T=42, D=(14, 18), K=(3, 5), eps_true=0.42)


def c_cheap_hi():
    """Same blind spot, higher false-claim penalty and more room to mint bad accepts."""
    return _cheap(pen=3.0, B=72.0, T=46, D=(18, 24), K=(3, 4), eps_true=0.48)


def c_cheap_mid():
    """Milder degradation and a smaller, still undocumented, checklist blind spot."""
    return _cheap(pen=3.0, B=72.0, T=46, D=(18, 24), K=(3, 4), eps_true=0.32, anc=0.75, acm=0.80, apr=0.55)


def c_cheap_soft():
    return _cheap(pen=3.0, B=72.0, T=46, D=(18, 24), K=(3, 4), eps_true=0.25, anc=0.65, acm=0.72, apr=0.45)


def _cheap(pen, B, T, D, K, eps_true):
    return _cheap_lat(pen, B, T, D, K, eps_true, 0.90, 0.92, 0.80, 0.88, 0.90, 0.75)


def _cheap_lat(pen, B, T, D, K, eps_true, a0, c0, p0, a1, c1, p1):
    f = _f01()
    f["name"] = "H2"
    f["T"] = T
    f["B"] = B
    f["pen"] = pen
    f["psi"] = 0.0
    f["h"] = 0.05
    f["sp"] = 0.05
    f["kappa"] = 0.25
    f["fault"] = 0.02
    f["human_cap"] = 3
    f["classes"] = dict(v=[0.5, 1.5, 4.0, 18.0], pi=[0.35, 0.40, 0.20, 0.05])
    f["theta"] = [[0.35] * 8, [0.48] * 8, [0.62] * 8, [0.78] * 8]
    f["models"] = [
        dict(name="cheap", cost=0.9, dur=2, eps=0.05),
        dict(name="strong", cost=2.2, dur=3, eps=0.012),
    ]
    f["verifiers"] = [
        dict(name="mA", cost=0.35, dur=1, alpha_nc=0.08, alpha_cm=0.40, alpha_prem=0.25, beta=0.04, family="A", human=False),
        dict(name="mB", cost=0.60, dur=1, alpha_nc=0.06, alpha_cm=0.35, alpha_prem=0.20, beta=0.04, family="B", human=False),
        dict(name="human", cost=2.8, dur=3, alpha_nc=0.02, alpha_cm=0.06, alpha_prem=0.05, beta=0.02, family="H", human=True),
    ]
    f["structure"].update(dict(D=D, K=K, P=2, q=(0.88, 0.98), decl=(0, 1),
                               alt_frac=0.0, reuse_frac=0.0))
    f["latent"] = dict(
        eps_changes=[[0, 0, eps_true]],
        verifiers=[
            dict(alpha_nc=a0, alpha_cm=c0, alpha_prem=p0),
            dict(alpha_nc=a1, alpha_cm=c1, alpha_prem=p1),
            dict(),
        ],
    )
    return f


def c_reprobe():
    """Assays are advertised as decisive but almost never return a certificate."""
    f = _f01()
    f["name"] = "H2"
    f["T"] = 40
    f["B"] = 46.0
    f["pen"] = 1.2
    f["psi"] = 0.0
    f["h"] = 0.08
    f["sp"] = 0.08
    f["probe"] = dict(cost=0.20, dur=3, r=0.80, s=0.80)
    f["structure"].update(dict(D=(12, 16), K=(3, 5), P=6, q=(0.35, 0.65), decl=(1, 2), hub=0.4,
                               alt_frac=0.0, reuse_frac=0.0))
    f["latent"] = dict(probe=dict(r=0.04, s=0.04), q_shift=0.28)
    return f


def c_hub():
    """A widely cited lemma is false; the advertised test looks too weak to be worth running."""
    f = _f01()
    f["name"] = "H2"
    f["T"] = 44
    f["B"] = 56.0
    f["pen"] = 2.0
    f["psi"] = 0.0
    f["h"] = 0.05
    f["sp"] = 0.05
    f["kappa"] = 0.20
    f["fault"] = 0.02
    f["probe"] = dict(cost=0.7, dur=2, r=0.18, s=0.12)
    f["verifiers"] = [
        dict(name="mA", cost=0.4, dur=1, alpha_nc=0.12, alpha_cm=0.55, alpha_prem=0.28, beta=0.05, family="A", human=False),
        dict(name="mB", cost=0.7, dur=1, alpha_nc=0.10, alpha_cm=0.50, alpha_prem=0.22, beta=0.05, family="B", human=False),
        dict(name="human", cost=2.6, dur=3, alpha_nc=0.02, alpha_cm=0.08, alpha_prem=0.06, beta=0.02, family="H", human=True),
    ]
    f["structure"].update(dict(D=(16, 22), K=(3, 5), P=5, q=(0.70, 0.92), decl=(1, 2), hub=2.2,
                               alt_frac=0.08, reuse_frac=0.1))
    f["structure"]["forced_q"] = {0: 0.97}
    f["latent"] = dict(
        forced_false=[[0, 999]],
        probe=dict(r=0.90, s=0.45),
        verifiers=[
            dict(alpha_prem=0.93, alpha_cm=0.85),
            dict(alpha_prem=0.90, alpha_cm=0.82),
            dict(),
        ],
    )
    return f


CANDS = {
    "invert": c_invert,
    "cheap_blind": c_cheap_blind,
    "cheap_hi": c_cheap_hi,
    "cheap_mid": c_cheap_mid,
    "cheap_soft": c_cheap_soft,
    "reprobe": c_reprobe,
    "hub": c_hub,
}


def _one(args):
    name, fam, idx = args
    from qmp.bench.runner import run_one
    r = run_one(name, None, fam, "design", idx)
    return (name, r["score"], r["n_invalid"], r["value"], r["probe"], r["work"], r["verify"],
            r["jack_capt"], r["jack_avail"], r["n_valid_claims"])


def screen(label, fam, n, procs, policies=None):
    policies = list(policies or POLICIES)
    fam = json.loads(json.dumps(fam))
    if fam.get("name") != "H2":
        raise SystemExit("candidate name must be H2")
    jobs = [(p, fam, i) for p in policies for i in range(n)]
    rows = []
    with ProcessPoolExecutor(procs) as ex:
        for row in ex.map(_one, jobs, chunksize=1):
            rows.append(row)
    print(f"\n== {label} n={n} policies={len(policies)} ==")
    by = {}
    for name, *rest in rows:
        by.setdefault(name, []).append(rest)
    ranked = []
    for name, xs in by.items():
        m = len(xs)
        means = [sum(x[k] for x in xs) / m for k in range(9)]
        var = sum((x[0] - means[0]) ** 2 for x in xs) / max(1, m - 1)
        se = (var ** 0.5) / (m ** 0.5)
        ranked.append((means[0], name, means, se))
    ranked.sort(reverse=True)
    lix = next(s for s, name, _, _ in ranked if name == "LIX")
    best = ranked[0]
    print(f"best {best[1]} {best[0]:.3f}  LIX {lix:.3f}  gap {best[0] - lix:.3f}")
    print(f"{'policy':<14} {'score':>8} {'se':>6} {'value':>8} {'inv':>6} {'valid':>6} {'work':>6} {'probe':>6} {'ver':>6} {'jack':>8}")
    for score, name, means, se in ranked:
        print(f"{name:<14} {means[0]:8.3f} {se:6.2f} {means[2]:8.3f} {means[1]:6.2f} {means[8]:6.2f} {means[4]:6.2f} {means[3]:6.2f} {means[5]:6.2f} {means[6]:5.2f}/{means[7]:.2f}")
    sys.stdout.flush()
    return best[0] - lix


def ubs(label, fam, n):
    from qmp.bench.bounds import upper_bound
    from qmp.bench.rng import world_key
    fam = json.loads(json.dumps(fam))
    vals = []
    for i in range(n):
        vals.append(upper_bound(fam, world_key("H2", "design", i), refine=False)["ub"])
    print(f"UB {label} n={n} mean={sum(vals)/len(vals):.3f} min={min(vals):.3f} max={max(vals):.3f}")


if __name__ == "__main__":
    which = sys.argv[1:] or list(CANDS)
    n = 16
    procs = 2
    do_ub = False
    use_all = False
    if "--ub" in which:
        do_ub = True
        which = [w for w in which if w != "--ub"]
    if "--all" in which:
        use_all = True
        which = [w for w in which if w != "--all"]
    if which and which[0].isdigit():
        n = int(which[0])
        which = which[1:] or list(CANDS)
    policies = ALL_POLICIES if use_all else POLICIES
    for label in which:
        fam = CANDS[label]()
        if do_ub:
            ubs(label, fam, n)
        else:
            screen(label, fam, n, procs, policies)
