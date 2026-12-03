from math import fsum, isclose
from collections import defaultdict
from pathlib import Path
import json
import sys

root = Path("results/eval")
families = {}
for path in sorted(root.glob("F0*.jsonl")):
    lines = path.read_text().splitlines()
    if len(lines) != 5400:
        print(f"skipping {path.stem}: {len(lines)} lines")
        continue
    family = path.stem
    bounds = json.loads((root / f"ub_{family}.json").read_text())
    score = defaultdict(dict)
    for line in lines:
        row = json.loads(line)
        assert row["family"] == family and row["stream"] == "eval"
        p, i = row["policy"], row["index"]
        assert i not in score[p]
        score[p][i] = row["score"]
    assert len(bounds) == 300 and len(score) == 18
    assert all(set(s) == set(range(300)) for s in score.values())
    total_ub = fsum(b["ub"] for b in bounds)
    ratios = {p: fsum(values.values()) / total_ub for p, values in score.items()}
    families[family] = ratios
    best = max((p for p in ratios if not p.startswith("LIX")), key=ratios.get)
    print(f"{family} mean_ub={total_ub/300:.8f} LIX={ratios['LIX']:.8f} "
          f"b*={best} ({ratios[best]:.8f}) delta={ratios['LIX']-ratios[best]:+.8f}")
print("policy", *families, sep="\t")
for p in sorted(next(iter(families.values()))):
    print(p, *(f"{d[p]:.6f}" for d in families.values()), sep="\t")

if len(sys.argv) > 1:
    analysis = json.loads(Path(sys.argv[1]).read_text())
    errors = [abs(reference - analysis["cr"][f][p])
              for f in analysis["families"] for p, reference in families[f].items()]
    assert all(isclose(x, 0, abs_tol=1e-14) for x in errors)
    print("compared", len(errors), "ratios; max abs error", max(errors))

tiny = json.loads(Path("results/validation/tiny_exact_ref.json").read_text())
print("tiny rows", len(tiny), "min UB minus OPT", min(x["UB"] - x["OPT"] for x in tiny.values()))
for p in ("REF_FIFO", "REF_PROBEFIRST"):
    print(p, "max abs reference error", max(abs(x[p] - x["ref"][p]) for x in tiny.values()),
          "max value minus OPT", max(x[p] - x["OPT"] for x in tiny.values()))
