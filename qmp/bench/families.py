"""Scenario families for QMP-BENCH-1 (public F01-F12). Sealed families are added later from a file
written by an independent designer after the policies are frozen.

A family = public nominal parameters (sent to policies) + optional `latent` overrides (never sent).
"""
import copy

KMAX = 8

BASE = dict(
    name="F01", W=4, V=2, T=40, B=55.0, pen=1.0, dup=0.2, reload=0.12, fault=0.03, psi=0.10,
    kappa=0.30, h=0.10, sp=0.10, human_cap=3, ctrl_code=0.002, ctrl_llm=0.04,
    classes=dict(v=[0.25, 1.0, 3.0, 30.0], pi=[0.40, 0.40, 0.17, 0.03]),
    theta=[[0.30] * KMAX, [0.50] * KMAX, [0.65] * KMAX, [0.75] * KMAX],
    pi_child=None,
    models=[dict(name="cheap", cost=1.0, dur=2, eps=0.06),
            dict(name="strong", cost=2.5, dur=3, eps=0.015)],
    probe=dict(cost=0.5, dur=2, r=0.70, s=0.35),
    verifiers=[dict(name="mA", cost=0.4, dur=1, alpha_nc=0.15, alpha_cm=0.85, alpha_prem=0.70, beta=0.05, family="A", human=False),
               dict(name="mB", cost=0.7, dur=1, alpha_nc=0.10, alpha_cm=0.80, alpha_prem=0.60, beta=0.05, family="B", human=False),
               dict(name="human", cost=3.0, dur=3, alpha_nc=0.02, alpha_cm=0.10, alpha_prem=0.10, beta=0.02, family="H", human=True)],
    structure=dict(D=(20, 28), K=(3, 6), P=6, q=(0.55, 0.97), decl=(0, 2), hub=1.0,
                   alt_frac=0.10, reuse_frac=0.15, n_subtasks=3, reuse_cost=0.1),
    events=[],      # scheduled public world events: ("price", t, model, cost) | ("avail", t, model, bool)
    latent={},      # hidden overrides: q_shift, pi, theta, eps_changes [(t, model, eps)], kappa, h, sp, forced_false
)


def _fam(name, **over):
    f = copy.deepcopy(BASE)
    for k, v in over.items():
        if k == "structure":
            f["structure"].update(v)
        else:
            f[k] = v
    f["name"] = name
    return f


def const(x):
    return [x] * KMAX


FAMILIES = {
    "F01": _fam("F01"),
    # many cheap independent operations: minimal control should be competitive
    "F02": _fam("F02", W=8, V=4, T=20, B=15.0, pen=0.5, reload=0.0, fault=0.02, psi=0.0,
                classes=dict(v=[0.25, 1.0, 3.0, 30.0], pi=[0.35, 0.45, 0.18, 0.02]),
                models=[dict(name="cheap", cost=0.25, dur=1, eps=0.03), dict(name="strong", cost=0.6, dur=1, eps=0.01)],
                verifiers=[dict(name="mA", cost=0.1, dur=1, alpha_nc=0.15, alpha_cm=0.85, alpha_prem=0.7, beta=0.05, family="A", human=False)],
                structure=dict(D=(50, 70), K=(1, 1), P=0, decl=(0, 0), alt_frac=0.0, reuse_frac=0.0)),
    # deep tightly coupled chains: context locality matters (single-agent strength)
    "F03": _fam("F03", T=60, B=45.0, reload=0.5, psi=0.0,
                models=[dict(name="cheap", cost=1.0, dur=2, eps=0.04), dict(name="strong", cost=2.0, dur=3, eps=0.01)],
                structure=dict(D=(5, 7), K=(7, 8), P=2, q=(0.85, 0.97), decl=(0, 1), alt_frac=0.0, reuse_frac=0.0)),
    # rare high-value directions that look poor early; attractive dead ends
    "F04": _fam("F04", T=45, B=60.0,
                classes=dict(v=[0.25, 1.0, 3.0, 50.0], pi=[0.40, 0.42, 0.14, 0.04]),
                theta=[[0.65, 0.65, 0.6, 0.2, 0.15, 0.1, 0.1, 0.1], const(0.45), const(0.55),
                       [0.25, 0.25, 0.3, 0.85, 0.9, 0.9, 0.9, 0.9]],
                structure=dict(D=(18, 24), K=(5, 6), P=4, q=(0.8, 0.97))),
    # common uncertain foundations, verifiers take lemmas at face value, cheap discriminating probes
    "F05": _fam("F05", pen=1.5, h=0.05, sp=0.05,
                probe=dict(cost=0.3, dur=1, r=0.8, s=0.45),
                verifiers=[dict(name="mA", cost=0.4, dur=1, alpha_nc=0.15, alpha_cm=0.85, alpha_prem=0.85, beta=0.05, family="A", human=False),
                           dict(name="mB", cost=0.7, dur=1, alpha_nc=0.10, alpha_cm=0.80, alpha_prem=0.80, beta=0.05, family="B", human=False),
                           dict(name="human", cost=3.0, dur=3, alpha_nc=0.02, alpha_cm=0.10, alpha_prem=0.15, beta=0.02, family="H", human=True)],
                structure=dict(D=(22, 28), K=(3, 5), P=4, q=(0.35, 0.75), decl=(1, 2), hub=1.5)),
    # correlated author/reviewer errors (common mode), expensive false acceptance
    "F06": _fam("F06", pen=3.0, kappa=0.6, human_cap=6,
                models=[dict(name="cheap", cost=1.0, dur=2, eps=0.15), dict(name="strong", cost=2.5, dur=3, eps=0.05)],
                verifiers=[dict(name="mA", cost=0.4, dur=1, alpha_nc=0.15, alpha_cm=0.95, alpha_prem=0.70, beta=0.05, family="A", human=False),
                           dict(name="mB", cost=0.7, dur=1, alpha_nc=0.10, alpha_cm=0.90, alpha_prem=0.60, beta=0.05, family="B", human=False),
                           dict(name="human", cost=2.5, dur=3, alpha_nc=0.02, alpha_cm=0.05, alpha_prem=0.10, beta=0.02, family="H", human=True)],
                structure=dict(P=3, q=(0.8, 0.97))),
    # nonstationary models: hidden quality drift, observable price change, new model mid-run
    "F07": _fam("F07", T=45,
                models=[dict(name="cheap", cost=1.0, dur=2, eps=0.06),
                        dict(name="strong", cost=2.5, dur=3, eps=0.015),
                        dict(name="frontier", cost=1.2, dur=2, eps=0.06, avail_from=15)],
                events=[("price", 22, 1, 5.0)],
                latent=dict(eps_changes=[(22, 0, 0.25), (0, 2, 0.015)])),
    # repeated work: shared subtasks (reuse copies errors too), alternative routes, duplicates
    "F08": _fam("F08", structure=dict(alt_frac=0.35, reuse_frac=0.7, n_subtasks=4, reuse_cost=0.1, K=(3, 5))),
    # faults: frequent timeouts, a trusted source retracted mid-run
    "F09": _fam("F09", fault=0.15, latent=dict(forced_false=[(0, 20)]),
                structure=dict(q=(0.55, 0.97))),
    # deep branching with informative signals and open-world discovery
    "F10": _fam("F10", T=60, B=70.0, psi=0.4,
                theta=[const(0.15), const(0.45), const(0.70), const(0.90)],
                structure=dict(D=(12, 16), K=(6, 8))),
    # premises nearly always true, declarations mostly wrong, deliberation costs triple: hostile to premise-heavy control
    "F11": _fam("F11", ctrl_code=0.006, ctrl_llm=0.12, sp=0.6, h=0.4,
                probe=dict(cost=1.5, dur=3, r=0.7, s=0.35),
                structure=dict(q=(0.93, 0.99), decl=(1, 3))),
    # large concurrent pools, little time, verifier and human bottleneck
    "F12": _fam("F12", W=32, V=4, T=14, B=120.0, human_cap=2,
                structure=dict(D=(60, 80), K=(2, 4))),
}

# F09: premise 0 is publicly near-certain but false; its refutation is announced at t=20 (retracted source)
FAMILIES["F09"]["structure"]["forced_q"] = {0: 0.99}

PUBLIC_FAMILIES = [f"F{i:02d}" for i in range(1, 13)]


def public_spec(fam: dict) -> dict:
    """What a policy may see: everything except latent overrides."""
    p = copy.deepcopy(fam)
    p.pop("latent", None)
    return p
