"""Generate the reproducible Section 9 tiny-world fixtures."""

import json
import random
from pathlib import Path


SEED = 932814
COUNT = 64
FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "reference" / "tiny_worlds"


def worlds(seed=SEED, count=COUNT):
    rng = random.Random(seed)
    verifier_profiles = (
        (("A", False),),
        (("A", False), ("A", False)),
        (("A", False), ("B", False)),
        (("A", False), ("A", True)),
        (("H", True),),
    )
    for n in range(count):
        class_count = rng.choice((2, 3))
        cuts = [0, *sorted(rng.sample(range(2, 19), class_count - 1)), 20]
        premises = [{"id": i, "q": rng.randint(30, 95) / 100} for i in range(rng.randrange(3))]
        directions = []
        claim_count = 0
        for i in range(rng.randint(1, 3)):
            if claim_count and rng.random() < 0.45:
                claim = rng.randrange(claim_count)
            else:
                claim = claim_count
                claim_count += 1
            directions.append({
                "id": i, "K": rng.choices((1, 2, 3), (5, 4, 1))[0], "claim": claim,
                "S": [p["id"] for p in premises if rng.random() < 0.55],
            })

        models = [{
            "name": "quick", "cost": rng.choice((0.75, 1.0, 1.25)), "dur": 1,
            "eps": rng.choice((0.10, 0.20, 0.35, 0.50)),
        }]
        if rng.random() < 0.55:
            models.append({
                "name": "careful", "cost": rng.choice((1.25, 1.75, 2.0)), "dur": rng.choice((1, 2)),
                "eps": rng.choice((0.02, 0.05, 0.10)),
            })

        verifiers = []
        for i, (family, human) in enumerate(verifier_profiles[n % len(verifier_profiles)]):
            verifiers.append({
                "name": f"v{i}", "cost": rng.choice((0.5, 0.75, 1.0, 1.25)), "dur": rng.choice((1, 1, 2)),
                "alpha_nc": rng.choice((0.02, 0.10, 0.25, 0.40)),
                "alpha_cm": rng.choice((0.02, 0.10, 0.25)) if human else rng.choice((0.30, 0.55, 0.80, 0.95)),
                "alpha_prem": rng.choice((0.05, 0.20, 0.45, 0.65)),
                "beta": rng.choice((0.02, 0.10, 0.20, 0.35)), "family": family, "human": human,
            })

        deadline = rng.randint(4, 7)
        if len(directions) == 3:
            deadline = min(deadline, 6)
        budget = rng.choice((2.5, 3.25, 4.5, 5.75, 7.0, 11.0))
        max_stages = max(d["K"] for d in directions)
        yield {
            "id": f"tw-{n + 1:04d}", "W": 1, "V": 1, "T": deadline, "B": budget,
            "pen": rng.choice((0.5, 1.0, 3.0)), "dup": 0.2, "reload": rng.choice((0.0, 0.0, 0.25, 0.75)),
            "kappa": rng.choice((0.15, 0.35, 0.60, 0.80)),
            "classes": {
                "v": [rng.choice((0.25, 0.50)), rng.choice((1.0, 1.5, 2.5)), rng.choice((3.0, 5.0, 8.0))][:class_count],
                "pi": [(hi - lo) / 20 for lo, hi in zip(cuts, cuts[1:])],
            },
            "theta": [list(row) for row in zip(*(
                [rng.choice((0.15, 0.30, 0.45)), rng.choice((0.35, 0.50, 0.65)), rng.choice((0.65, 0.80, 0.95))][:class_count]
                for _ in range(max_stages)
            ))],
            "models": models,
            "probe": {"cost": rng.choice((0.5, 0.75, 1.0)), "dur": 1,
                      "r": rng.choice((0.40, 0.65, 0.85)), "s": rng.choice((0.25, 0.50, 0.80))},
            "verifiers": verifiers, "premises": premises, "directions": directions,
        }


def write_worlds(output=FIXTURES):
    output.mkdir(parents=True, exist_ok=True)
    for world in worlds():
        (output / f'{world["id"]}.json').write_text(json.dumps(world, indent=2) + "\n")


if __name__ == "__main__":
    write_worlds()
