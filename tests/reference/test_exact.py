from fractions import Fraction
import json
from math import fsum, sqrt

import numpy as np
import pytest

from qmp.reference.exact import PROBE, VERIFY, WORK, ExactSolver
from qmp.reference.run_all import RESULTS
from qmp.reference.tiny_gen import FIXTURES, worlds


IDS = tuple(sorted(path.stem for path in FIXTURES.glob("tw-*.json")))
TOL = 1e-12


def fixture(world_id):
    return json.loads((FIXTURES / f"{world_id}.json").read_text())


@pytest.fixture(scope="module")
def published():
    return json.loads(RESULTS.read_text())


def test_fixtures_reproduce(published):
    generated = {world["id"]: world for world in worlds()}
    assert len(generated) >= 60
    assert set(published) == set(IDS) == set(generated)
    for world_id in IDS:
        assert fixture(world_id) == generated[world_id]


@pytest.mark.parametrize("world_id", IDS)
def test_exact_results_and_relabelling(world_id, published):
    world = fixture(world_id)
    solver = ExactSolver(world)
    opt, states = solver.optimal()
    fifo = solver.reference()
    probe_first = solver.reference(probe_first=True)
    assert opt + TOL >= max(fifo, probe_first)
    entry = published[world_id]
    assert [opt, fifo, probe_first] == pytest.approx(
        [entry["OPT"], entry["REF_FIFO"], entry["REF_PROBEFIRST"]], abs=TOL, rel=0
    )
    assert states == entry["belief_states"]

    for direction in world["directions"]:
        direction["id"] = 50 - direction["id"]
    world["directions"].reverse()
    assert ExactSolver(world).optimal()[0] == pytest.approx(opt, abs=TOL, rel=0)


def direction(i=0, *, stages=1, claim=0, premises=()):
    return {"id": i, "K": stages, "claim": claim, "S": list(premises)}


def model(**overrides):
    return {"name": "m", "cost": 1, "dur": 1, "eps": 0.0, **overrides}


def verifier(**overrides):
    return {
        "name": "v", "cost": 1, "dur": 1, "alpha_nc": 0.0, "alpha_cm": 0.0,
        "alpha_prem": 0.0, "beta": 0.0, "family": "A", "human": False, **overrides,
    }


def tiny(**overrides):
    return {
        "id": "hand", "W": 1, "V": 1, "T": 2, "B": 10, "pen": 1.0, "dup": 0.2,
        "reload": 0.0, "kappa": 0.0,
        "classes": {"v": [2.0, 2.0], "pi": [0.5, 0.5]}, "theta": [[0, 0, 0], [0, 0, 0]],
        "models": [model()],
        "verifiers": [verifier()],
        "probe": {"cost": 1, "dur": 1, "r": 0.0, "s": 0.0},
        "premises": [], "directions": [direction()], **overrides,
    }


def _compare(world, opt, fifo, probe_first=None):
    solver = ExactSolver(world)
    got = (solver.optimal()[0], solver.reference(), solver.reference(probe_first=True))
    expected = (opt, fifo, fifo if probe_first is None else probe_first)
    assert got == pytest.approx(expected, abs=TOL, rel=0)
    return max(abs(a - b) for a, b in zip(got, expected))


@pytest.mark.parametrize(("budget", "deadline", "penalty", "execute"), [
    (0.3, 2, 1, True), (0.3, 2, 30, True), (0.29, 2, 1, False), (0.3, 1, 1, False),
])
def test_one_direction_closed_form(budget, deadline, penalty, execute):
    # Valid-pass mass = .75*.8; flawed-pass mass = .25*(.4*.5+.6*.1).
    # Accept on pass iff the joint reward minus joint penalty is positive.
    world = tiny(
        B=budget, T=deadline, pen=penalty, kappa=0.4,
        models=[model(cost=0.1, eps=0.25)],
        verifiers=[verifier(cost=0.2, alpha_nc=0.1, alpha_cm=0.5, beta=0.2)],
    )
    fifo = 2 * 0.75 * 0.8 - penalty * 0.25 * (0.4 * 0.5 + 0.6 * 0.1) if execute else 0
    _compare(world, max(0, fifo), fifo)


def test_per_stage_signal_and_flaw():
    # Two stages leave .25 clean. Stage 2 reveals high value with probability .5.
    # Accept only high: .5*(.25*4-.75); FIFO accepts both classes.
    _compare(
        tiny(T=3, directions=[direction(stages=2)], classes={"v": [0, 4], "pi": [0.5, 0.5]},
             theta=[[0, 0], [0, 1]], models=[model(eps=0.5)], verifiers=[verifier(alpha_nc=1.0)]),
        0.125, -0.25,
    )


def test_mixed_models_and_fifo_cost_tie():
    # Two slow stages miss the deadline. Mixing slow and fast is .5 clean vs .25
    # for the first (cheapest-tied) model twice. Only clean results pass.
    _compare(
        tiny(T=4, directions=[direction(stages=2)], models=[model(eps=0.5), model(dur=2)]),
        1.0, 0.5,
    )


def test_shared_class_signals():
    # With two signals from the same claim, P(high|00, mix, 11) is .1, .5, .9;
    # the respective masses are .3125, .375, .3125. There is time for one check.
    # Expected score with both signals is .375*(.5*2-.5)+.3125*(.5*3.6-.5).
    _compare(
        tiny(T=3, directions=[direction(), direction(1)], classes={"v": [0, 4], "pi": [0.5, 0.5]},
             theta=[[0.25], [0.75]], models=[model(eps=0.5)], verifiers=[verifier(alpha_nc=1.0)]),
        0.59375, 0.5,
    )


@pytest.mark.parametrize(("human", "opt"), [(False, 0.875), (True, 0.75)])
def test_repeated_common_mode_verification(human, opt):
    # First pass yields .25*(3-1). A fail-then-pass adds .125*3 for machines
    # (no common-mode false pass after failing) vs .125*(3-1) for humans.
    _compare(
        tiny(T=3, classes={"v": [3, 3], "pi": [0.5, 0.5]}, kappa=1.0, models=[model(eps=0.5)],
             verifiers=[verifier(alpha_cm=0.5, beta=0.5, human=human)]),
        opt, 0.5,
    )


def test_pass_remains_eligible_after_fail_and_fifo_verifier_tie():
    # First-listed verifier always passes; the other passes iff flawed.
    # With both checks, accept after a pass AND a diagnostic fail: .5*2.
    # FIFO chooses the first verifier by index and accepts invalid half the time.
    _compare(
        tiny(T=3, kappa=1.0, pen=3, models=[model(eps=0.5)],
             verifiers=[verifier(alpha_cm=1.0), verifier(alpha_cm=1.0, beta=1.0)]),
        1.0, -0.5,
    )


@pytest.mark.parametrize("cause", ("common", "prem_same", "prem_other", "prem_human", "noncommon"))
def test_machine_threshold_posteriors(cause):
    # A false premise also applies in the flawed cases: flaws take precedence.
    eps = float(cause in ("common", "noncommon"))
    other_family = cause in ("common", "prem_other")
    solver = ExactSolver(tiny(
        T=5, premises=[{"id": 0, "q": 0}], directions=[direction(premises=[0])],
        kappa=float(cause == "common"), models=[model(eps=eps)],
        verifiers=[
            verifier(alpha_nc=0.25, alpha_cm=0.25, alpha_prem=0.25),
            verifier(alpha_nc=0.75, alpha_cm=0.75, alpha_prem=0.75,
                     family="B" if other_family else "A", human=cause == "prem_human"),
        ],
    ))

    def outcomes(state, action):
        return list(solver._outcomes(state, action, *solver._cost_duration(state, action)))

    _, done = outcomes(solver.initial, (WORK, 0, 0))[0]
    (p_fail, fail), (p_pass, passed) = outcomes(done, (VERIFY, 0, 0))
    assert (p_fail, p_pass) == pytest.approx((0.75, 0.25), abs=TOL, rel=0)

    def pass_probability(state, method):
        return fsum(p for p, child in outcomes(state, (VERIFY, 0, method))
                    if child.checks[0][2 * method + 1] > state.checks[0][2 * method + 1])

    shared = cause in ("common", "prem_same")
    assert pass_probability(passed, 1) == pytest.approx(1.0 if shared else 0.75, abs=TOL, rel=0)
    assert pass_probability(fail, 1) == pytest.approx(2 / 3 if shared else 0.75, abs=TOL, rel=0)
    _, fail_then_pass = outcomes(fail, (VERIFY, 0, 1))[-1]
    assert pass_probability(fail_then_pass, 0) == pytest.approx(
        0.25 if cause == "noncommon" else 0.0, abs=TOL, rel=0
    )
    assert pass_probability(fail_then_pass, 1) == pytest.approx(
        0.75 if cause in ("prem_human", "noncommon") else 1.0, abs=TOL, rel=0
    )


def test_shared_premise_and_duplicate_score():
    # Both routes are valid together. One gives .6*3-.4; two give
    # .6*(3-.2)-.4*2, even if a noninformative probe is taken first.
    _compare(
        tiny(T=5, classes={"v": [3, 3], "pi": [0.5, 0.5]}, premises=[{"id": 0, "q": 0.6}],
             directions=[direction(premises=[0]), direction(1, premises=[0])],
             verifiers=[verifier(alpha_prem=1.0)]),
        1.4, 0.88,
    )


def test_alternative_routes_both_worth_accepting():
    # Independent half-clean routes: any valid with probability .75, expected
    # invalid count 1, duplicate probability .25. This beats accepting one.
    _compare(
        tiny(T=4, classes={"v": [4, 4], "pi": [0.5, 0.5]}, pen=0.5,
             directions=[direction(), direction(1)], models=[model(eps=0.5)],
             verifiers=[verifier(alpha_nc=1.0)]),
        2.45, 2.45,
    )


def test_verification_updates_other_routes_via_shared_premise():
    # After one pass: P(true|pass)=.5/(.5+.125)=.8. The other direction's
    # uniform is independent, so its next pass has probability .8+.2*.25.
    # A fail proves the premise is false in this world, leaving .25.
    solver = ExactSolver(tiny(
        T=4, premises=[{"id": 0, "q": 0.5}], directions=[direction(premises=[0]), direction(1, premises=[0])],
        verifiers=[verifier(alpha_prem=0.25)],
    ))

    def outcomes(state, action):
        return list(solver._outcomes(state, action, *solver._cost_duration(state, action)))

    _, first = outcomes(solver.initial, (WORK, 0, 0))[0]
    _, both = outcomes(first, (WORK, 1, 0))[0]
    (_, fail), (_, passed) = outcomes(both, (VERIFY, 0, 0))
    assert outcomes(passed, (VERIFY, 1, 0))[-1][0] == pytest.approx(0.85, abs=TOL, rel=0)
    assert outcomes(fail, (VERIFY, 1, 0))[-1][0] == pytest.approx(0.25, abs=TOL, rel=0)


@pytest.mark.parametrize(("deadline", "opt"), [(3, 0.375), (4, 0.46875)])
def test_probes_and_asymmetric_inconclusives(deadline, opt):
    # The always-pass route has value +1 if true, -1 if false. Take it unless
    # refuted; after one or two inconclusives the posterior favours true.
    # Each probe eliminates 3/4 of the remaining false mass: .5-.5*(1/4)^n.
    _compare(
        tiny(T=deadline, classes={"v": [1, 1], "pi": [0.5, 0.5]}, premises=[{"id": 0, "q": 0.5}],
             directions=[direction(premises=[0])], verifiers=[verifier(alpha_prem=1.0)],
             probe={"cost": 1, "dur": 1, "r": 0.75, "s": 0.25}),
        opt, 0, 0.375,
    )


def test_context_reload_and_certificate_admission():
    solver = ExactSolver(tiny(
        T=8, B=30, reload=2, models=[model(), model(cost=2)],
        directions=[direction(stages=3), direction(1)], premises=[{"id": 0, "q": 1}],
        probe={"cost": 1, "dur": 1, "r": 1, "s": 1},
    ))

    def step(state, action):
        [(probability, child)] = solver._outcomes(state, action, *solver._cost_duration(state, action))
        assert probability == pytest.approx(1)
        return child

    first = step(solver.initial, (WORK, 0, 0))
    assert solver._cost_duration(first, (WORK, 0, 1)) == (2, 1)  # Same slot and direction despite model switch.
    proved = step(first, (PROBE, 0, 0))
    assert (PROBE, 0, 0) not in solver._actions(proved)
    assert solver._cost_duration(proved, (WORK, 0, 1)) == (4, 1)
    second = step(proved, (WORK, 0, 1))
    assert solver._cost_duration(second, (WORK, 0, 0)) == (1, 1)
    other = step(second, (WORK, 1, 0))
    assert solver._cost_duration(other, (WORK, 0, 0)) == (5, 1)

    earlier = step(solver.initial, (WORK, 1, 0))
    active = step(earlier, (WORK, 0, 0))
    assert solver._cost_duration(active, (WORK, 0, 0)) == (1, 1)
    checked = step(active, (VERIFY, 1, 0))
    assert solver._cost_duration(checked, (WORK, 0, 0)) == (3, 1)


def simulate_fifo(world, rng, samples):
    """Independent forward trials; REF_FIFO ignores signals and checks each route once."""
    model = min(world["models"], key=lambda m: m["cost"])
    verifier = min(world["verifiers"], key=lambda v: v["cost"])
    remaining = Fraction(str(world["B"]))
    clock = 0
    truths = {p["id"]: rng.random(samples) < p["q"] for p in world["premises"]}
    claims = sorted({d["claim"] for d in world["directions"]})
    values = dict(zip(claims, rng.choice(world["classes"]["v"], p=world["classes"]["pi"],
                                        size=(len(claims), samples))))
    count = {claim: np.zeros(samples, dtype=int) for claim in claims}
    invalid = np.zeros(samples, dtype=int)

    def consume(item):
        nonlocal remaining, clock
        price = Fraction(str(item["cost"]))
        if clock + item["dur"] > world["T"] or price > remaining:
            return False
        remaining -= price
        clock += item["dur"]
        return True

    for d in sorted(world["directions"], key=lambda d: d["id"]):
        flawed = np.zeros(samples, dtype=bool)
        for _ in range(d["K"]):
            # FIFO's works on any single direction are consecutive, so no reload.
            if not consume(model):
                break
            flawed |= rng.random(samples) < model["eps"]
        else:
            if not consume(verifier):
                continue
            premise_ok = np.ones(samples, dtype=bool)
            for p in d["S"]:
                premise_ok &= truths[p]
            valid = premise_ok & ~flawed
            cm = rng.random(samples) < world["kappa"]
            threshold = np.where(flawed, np.where(cm, verifier["alpha_cm"], verifier["alpha_nc"]),
                                 np.where(premise_ok, 1 - verifier["beta"], verifier["alpha_prem"]))
            # There is only one check per direction, so each latent uniform is used at most once.
            accepted = rng.random(samples) < threshold
            count[d["claim"]] += accepted & valid
            invalid += accepted & ~valid

    score = -world["pen"] * invalid
    for claim, n_valid in count.items():
        score += (n_valid > 0) * values[claim] - world["dup"] * np.maximum(0, n_valid - 1)
    return score


def test_independent_monte_carlo(published):
    rng = np.random.default_rng(122639)
    n = 65_536
    comparisons = []
    for world_id in IDS:
        draws = simulate_fifo(fixture(world_id), rng, n)
        error = abs(float(draws.mean()) - published[world_id]["REF_FIFO"])
        stderr = float(draws.std(ddof=1)) / sqrt(n)
        comparisons.append((world_id, error, stderr))
    max_error = max(comparisons, key=lambda row: row[1])
    max_z = max((error / se, world_id) for world_id, error, se in comparisons if se)
    print(f"MC: max abs error {max_error[1]:.8g} ({max_error[0]}); max z {max_z[0]:.4f} ({max_z[1]})")
    assert all(error <= 3 * se + TOL for _, error, se in comparisons), [
        row for row in comparisons if row[1] > 3 * row[2] + TOL
    ]
