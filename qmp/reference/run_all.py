"""Run exact validation on every tiny-world fixture."""

import json
from time import perf_counter

from .exact import ExactSolver
from .tiny_gen import FIXTURES


RESULTS = FIXTURES.parent / "exact_results.json"


def run_all(fixtures=FIXTURES, results=RESULTS):
    table = {}
    for path in sorted(fixtures.glob("tw-*.json")):
        world = json.loads(path.read_text())
        start = perf_counter()
        solver = ExactSolver(world)
        opt, states = solver.optimal()
        fifo = solver.reference()
        probe_first = solver.reference(probe_first=True)
        table[world["id"]] = {
            "OPT": opt, "REF_FIFO": fifo, "REF_PROBEFIRST": probe_first,
            "solve_time_s": perf_counter() - start, "belief_states": states,
        }
    if not table:
        raise ValueError("no tiny-world fixtures found; run qmp.reference.tiny_gen first")
    results.write_text(json.dumps(table, indent=2, allow_nan=False) + "\n")
    return table


if __name__ == "__main__":
    print(f"Solved {len(run_all())} worlds; wrote {RESULTS.name}")
