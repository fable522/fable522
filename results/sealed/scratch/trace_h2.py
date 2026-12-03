"""One design-stream world: which models LIX and STRONG actually use."""
import json
import collections

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qmp.bench.runner import run_one
from screen_h2 import c_cheap_hi


def main():
    fam = json.loads(json.dumps(c_cheap_hi()))
    for name in ("LIX", "STRONG"):
        r = run_one(name, None, fam, "design", 0, trace=True)
        models = collections.Counter()
        vers = collections.Counter()
        accepts = 0
        for obs, acts in r["trace"]:
            for a in acts:
                if a[0] == "work":
                    models[a[2]] += 1
                elif a[0] == "verify":
                    vers[a[2]] += 1
                elif a[0] == "accept":
                    accepts += 1
        print(name, "score", round(r["score"], 3), "invalid", r["n_invalid"],
              "valid", r["n_valid_claims"], "value", round(r["value"], 3),
              "work_models", dict(models), "verify", dict(vers),
              "accept_acts", accepts, "end", r["end_reason"])


if __name__ == "__main__":
    main()
