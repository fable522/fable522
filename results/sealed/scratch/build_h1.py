"""Build sealed family H1 from the F01 template. No policy and no simulator."""
import copy
import json
from pathlib import Path

from qmp.bench.families import FAMILIES

# Stage-increasing calibration: early signals are weak, later stages separate classes.
# Distinct from F01 (flat), F04 (jackpot looks poor early), and F10 (flat, class-separated).
THETA = [
    [0.42, 0.40, 0.36, 0.33, 0.30, 0.28, 0.28, 0.28],
    [0.44, 0.46, 0.49, 0.52, 0.54, 0.56, 0.57, 0.57],
    [0.36, 0.44, 0.54, 0.62, 0.68, 0.72, 0.75, 0.76],
    [0.32, 0.42, 0.56, 0.68, 0.78, 0.84, 0.88, 0.90],
]
# Hidden sheet: same shape, less diagnostic than the published calibration.
THETA_TRUE = [
    [0.48, 0.46, 0.44, 0.42, 0.40, 0.39, 0.39, 0.39],
    [0.47, 0.48, 0.50, 0.51, 0.52, 0.53, 0.53, 0.53],
    [0.42, 0.46, 0.52, 0.56, 0.59, 0.61, 0.62, 0.63],
    [0.40, 0.46, 0.54, 0.60, 0.66, 0.70, 0.73, 0.75],
]


def build():
    f = copy.deepcopy(FAMILIES["F01"])
    f["name"] = "H1"
    # Mid-size consortium: enough slots and horizon to finish several medium chains.
    f["W"] = 5
    f["V"] = 2
    f["T"] = 48
    f["B"] = 64.0
    f["pen"] = 1.4
    f["dup"] = 0.25
    f["reload"] = 0.18
    f["fault"] = 0.04
    f["psi"] = 0.18
    f["kappa"] = 0.22
    f["h"] = 0.12
    f["sp"] = 0.18
    f["human_cap"] = 4
    f["classes"] = dict(v=[0.5, 1.5, 4.0, 12.0], pi=[0.30, 0.40, 0.22, 0.08])
    f["theta"] = THETA
    f["pi_child"] = None
    f["models"] = [
        dict(name="scout", cost=0.8, dur=2, eps=0.07),
        dict(name="standard", cost=1.6, dur=2, eps=0.03),
        dict(name="careful", cost=3.0, dur=4, eps=0.012),
    ]
    f["probe"] = dict(cost=0.6, dur=2, r=0.65, s=0.40)
    f["verifiers"] = [
        dict(name="mA", cost=0.45, dur=1, alpha_nc=0.14, alpha_cm=0.78, alpha_prem=0.55,
             beta=0.05, family="A", human=False),
        dict(name="mB", cost=0.85, dur=1, alpha_nc=0.08, alpha_cm=0.62, alpha_prem=0.32,
             beta=0.04, family="B", human=False),
        dict(name="human", cost=2.2, dur=2, alpha_nc=0.03, alpha_cm=0.08, alpha_prem=0.08,
             beta=0.02, family="H", human=True),
    ]
    f["structure"].update(dict(
        D=(16, 22), K=(4, 6), P=7, q=(0.62, 0.88), decl=(1, 2), hub=0.55,
        alt_frac=0.22, reuse_frac=0.30, n_subtasks=4, reuse_cost=0.15,
    ))
    # Observable subsidy for the careful model late in the programme. Not a hidden drift.
    f["events"] = [("price", 24, 2, 2.0)]
    f["latent"] = dict(
        q_shift=-0.08,
        pi=[0.38, 0.38, 0.18, 0.06],
        pi_child=[0.25, 0.35, 0.28, 0.12],
        theta=THETA_TRUE,
        kappa=0.32,
        h=0.20,
        sp=0.28,
        eps_scale=1.25,
        probe=dict(r=0.55, s=0.30),
        verifiers=[
            dict(alpha_cm=0.88, alpha_prem=0.66),
            dict(alpha_cm=0.74, alpha_prem=0.45),
            dict(),
        ],
        corr_premises=0.40,
    )
    return f


def main():
    fam = build()
    base_keys = set(FAMILIES["F01"])
    missing = base_keys - set(fam)
    if missing:
        raise SystemExit(f"missing keys: {missing}")
    if abs(sum(fam["classes"]["pi"]) - 1) > 1e-9:
        raise SystemExit("public pi")
    if abs(sum(fam["latent"]["pi"]) - 1) > 1e-9 or abs(sum(fam["latent"]["pi_child"]) - 1) > 1e-9:
        raise SystemExit("latent pi")
    out = Path("results/sealed/H1.json")
    out.write_text(json.dumps(fam, indent=2) + "\n")
    loaded = json.loads(out.read_text())
    if loaded["name"] != "H1" or "latent" not in loaded:
        raise SystemExit("roundtrip failed")
    print("wrote", out, "keys", sorted(loaded))


if __name__ == "__main__":
    main()
