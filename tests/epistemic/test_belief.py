"""Belief updating: sequential == batch, double counting, dependence, certified calibration labels."""
from __future__ import annotations

import itertools
import math

import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

from qmp.epistemic.belief import (Belief, Method, Obs, estimate_reliability, logit, sequential_posterior,
                                  sigmoid, simulate_dependence, simulate_self_labelling)


def latent_filter(prior, methods, stream):
    """Independent reference sharing no code with Belief: an exact sequential filter over
    (H, latent mode of each common-mode group: 'indep' or 'common with shared verdict u');
    beta-binomial groups use the Polya-urn predictive (a + k) / (a + b + m) given H."""
    keys = sorted(k for k, m in methods.items() if m.model == "common_mode")
    states = {}
    for h in (True, False):
        for modes in itertools.product(("indep", 0, 1), repeat=len(keys)):
            w = prior if h else 1 - prior
            for key, z in zip(keys, modes):
                m = methods[key]
                p = m.sens if h else m.fpr
                w *= (1 - m.rho) if z == "indep" else m.rho * (p if z == 1 else 1 - p)
            states[(h, modes)] = w
    urn = {(h, k): [0, 0] for h in (True, False) for k in methods}  # accepts, total seen
    for o in stream:
        for (h, modes), w in states.items():
            if o.method is None:
                lik = o.lik_true if h else o.lik_false
            else:
                m = methods[o.method]
                p = m.sens if h else m.fpr
                if m.model == "beta_binomial" and m.rho > 0:
                    a, b = p * (1 / m.rho - 1), (1 - p) * (1 / m.rho - 1)
                    acc, seen = urn[(h, o.method)]
                    p1 = (a + acc) / (a + b + seen)
                    lik = p1 if o.verdict else 1 - p1
                elif m.model == "beta_binomial":
                    lik = p if o.verdict else 1 - p
                else:
                    z = modes[keys.index(o.method)]
                    lik = (p if o.verdict else 1 - p) if z == "indep" else float(int(o.verdict) == z)
            states[(h, modes)] = w * lik
        if o.method is not None:
            for h in (True, False):
                urn[(h, o.method)][0] += o.verdict
                urn[(h, o.method)][1] += 1
        tot = sum(states.values())
        states = {k: w / tot for k, w in states.items()}
    return sum(w for (h, _), w in states.items() if h)


prob = st.floats(0.05, 0.95)


@st.composite
def streams(draw):
    methods = {f"m{i}": Method(f"m{i}", draw(prob), draw(prob), draw(st.sampled_from([0.0, 0.3, 0.7, 0.95])),
                               draw(st.sampled_from(["common_mode", "beta_binomial"])))
               for i in range(draw(st.integers(1, 3)))}
    obs = []
    for i in range(draw(st.integers(0, 12))):
        if draw(st.booleans()):
            obs.append(Obs(f"o{i}", draw(st.sampled_from(sorted(methods))), draw(st.booleans())))
        else:
            obs.append(Obs(f"o{i}", lik_true=draw(st.floats(0.05, 1.0)), lik_false=draw(st.floats(0.05, 1.0))))
    return draw(prob), methods, obs


@settings(max_examples=300, deadline=None)
@given(streams(), st.randoms(use_true_random=False))
def test_sequential_equals_batch_equals_latent_filter(s, rnd):
    prior, methods, obs = s
    batch = Belief(prior, methods, tuple(obs)).posterior()
    assert math.isclose(sequential_posterior(prior, methods, obs), batch, rel_tol=1e-9, abs_tol=1e-12)
    assert math.isclose(latent_filter(prior, methods, obs), batch, rel_tol=1e-9, abs_tol=1e-12)
    shuffled = list(obs)
    rnd.shuffle(shuffled)
    assert math.isclose(Belief(prior, methods, tuple(shuffled)).posterior(), batch, rel_tol=1e-9, abs_tol=1e-12)


METHODS = {"llm": Method("llm", 0.85, 0.15, 0.5), "checker": Method("checker", 0.95, 0.02, 0.0)}
STREAM = [Obs("o1", "llm", True), Obs("o2", "checker", True), Obs("o3", "llm", True),
          Obs("o4", lik_true=0.6, lik_false=0.3), Obs("o5", "llm", False)]


def naive_update(posterior, methods, history):
    """The V3-01 bug class: a caller passes a posterior and the update re-adds the whole history."""
    return sigmoid(logit(posterior) + Belief(0.5, methods, tuple(history)).log_lr())


def streaming_matches_batch(start, update, read):
    state, history = start, []
    for o in STREAM:
        history.append(o)
        state = update(state, list(history))  # caller always passes the full history
    got, want = read(state), Belief(0.3, METHODS, tuple(STREAM)).posterior()
    assert math.isclose(got, want, rel_tol=1e-9), (got, want)


def test_double_count_regression_fixed_api():
    streaming_matches_batch(Belief(0.3, METHODS), lambda b, h: b.sync(h), lambda b: b.posterior())
    b = Belief(0.3, METHODS).add(*STREAM)
    with pytest.raises(ValueError, match="already incorporated"):
        b.add(STREAM[0])
    assert b.sync(STREAM) is b
    with pytest.raises(ValueError, match="changed"):
        b.sync([Obs("o1", "llm", False)])


def test_double_count_regression_naive_version_fails():
    with pytest.raises(AssertionError):
        streaming_matches_batch(0.3, lambda p, h: naive_update(p, METHODS, h), lambda p: p)


def test_agreeing_correlated_verifiers_do_not_reach_near_certainty():
    dep, ind = Method("v", 0.85, 0.15, 0.5), Method("v", 0.85, 0.15, 0.0)
    for n in (1, 2, 5, 10, 50, 200):
        exact = sigmoid(float(dep.log_lr(n, n)))
        assert exact < 0.97, (n, exact)
    assert sigmoid(float(dep.log_lr(200, 200))) == pytest.approx(0.85, abs=1e-6)  # limit sens/fpr
    assert sigmoid(float(ind.log_lr(10, 10))) > 0.99999
    # the ESS approximation reduces to independence at rho=0 and to one verdict as rho -> 1
    assert float(ind.log_lr_ess(7, 10)) == pytest.approx(float(ind.log_lr(7, 10)))
    assert float(Method("v", 0.85, 0.15, 0.999999).log_lr_ess(10, 10)) == pytest.approx(math.log(0.85 / 0.15), rel=1e-4)


def test_correlated_evidence_calibration_simulation():
    r = simulate_dependence("common_mode", rho_true=0.6, n_items=60_000, seed=11)
    assert r["exact_cm"]["ece"] < 0.01
    assert r["naive_independent"]["ece"] > 0.05
    assert r["naive_independent"]["near_certain_err"] > 0.05      # "99% sure" but wrong far more often
    assert r["exact_cm"]["brier"] < r["naive_independent"]["brier"]
    assert r["exact_cm"]["log"] < r["naive_independent"]["log"]
    assert r["exact_bb"]["ece"] > 5 * r["exact_cm"]["ece"]          # right rho, wrong structure
    # Structural misspecification the other way: data are beta-binomial. The common-mode model treats
    # a mixed verdict pattern as proof of independence and becomes confidently wrong.
    b = simulate_dependence("beta_binomial", rho_true=0.6, n_items=60_000, seed=12)
    assert b["exact_bb"]["ece"] < 0.01
    assert b["naive_independent"]["ece"] > b["exact_cm"]["ece"] > 3 * b["exact_bb"]["ece"]
    assert b["exact_cm"]["near_certain_err"] > 0.1


def test_calibration_labels_must_be_certificates():
    v, y = np.ones((2, 3), bool), np.array([True, False])
    estimate_reliability(v, y, ["formal_proof", "checked_counterexample"])
    with pytest.raises(ValueError, match="independent certificates"):
        estimate_reliability(v, y, ["formal_proof", "controller_status"])


def test_self_labelling_controller_becomes_overconfident():
    h = simulate_self_labelling(rounds=8, batch=2000, seed=5)
    ctrl, cert, oracle = h["controller_self_labels"][-1], h["certificate_only"][-1], h["oracle"][-1]
    assert ctrl["fpr_hat"] < 0.2 < 0.35 - 0.07 < cert["fpr_hat"] < 0.35 + 0.07
    assert ctrl["ece"] > 2 * cert["ece"] and ctrl["ece"] > 0.08
    assert ctrl["mean_conf_accepted"] - ctrl["freq_true_accepted"] > 0.1
    assert ctrl["self_assessed_brier"] < ctrl["brier"]        # looks good against its own labels
    assert abs(cert["brier"] - oracle["brier"]) < 0.02
