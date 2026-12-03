"""Premise belief updating: stable prior, explicit likelihoods, dependent evidence, certified labels.

Hypothesis H = "premise is true". Evidence is either
  * a verdict from a verification *method* (common source / model / method family). Verdicts in one
    method group share an explicit dependence model, computed exactly in closed form:
    - common_mode: with probability rho the whole group shares one verdict draw, otherwise verdicts
      are conditionally independent; P(accept|H)=sens, P(accept|not H)=fpr in both modes, so the
      pairwise verdict correlation given H is exactly rho;
    - beta_binomial: a per-item acceptance probability ~ Beta with mean sens (resp. fpr) and
      intra-class correlation rho; verdicts are independent given it; or
  * a standalone item with explicit likelihoods (lik_true, lik_false), independent of all else given H.

The posterior is always recomputed from the stable prior and the joint likelihood of the incorporated
evidence set; an item id can be incorporated at most once (the V3-01 double-count bug class re-adds the
history to a posterior). `posterior_ess` is a labelled APPROXIMATION (Kish effective sample size), not a
correlated likelihood. Run `python -m qmp.epistemic.belief` for the calibration simulations.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Iterable, Mapping

import numpy as np
from scipy.special import betaln

CERTIFICATE_SOURCES = frozenset({"formal_proof", "checked_counterexample"})


def logit(p: float) -> float:
    return math.log(p) - math.log1p(-p)


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x)) if isinstance(x, np.ndarray) else 1.0 / (1.0 + math.exp(-x))


@dataclass(frozen=True)
class Method:
    key: str
    sens: float       # P(accept | H)
    fpr: float        # P(accept | not H)
    rho: float = 0.0  # within-group verdict correlation given H; < 1
    model: str = "common_mode"  # or "beta_binomial": per-item acceptance prob ~ Beta(mean p, ICC rho)

    def __post_init__(self):
        if not (0 < self.sens < 1 and 0 < self.fpr < 1 and 0 <= self.rho < 1):
            raise ValueError(f"invalid method parameters {self}")
        if self.model not in ("common_mode", "beta_binomial"):
            raise ValueError(f"unknown dependence model {self.model!r}")

    def log_lik(self, k, n, truth: bool):
        """Exact log P(a specific verdict sequence with k accepts out of n | H=truth). Vectorised in k."""
        p = self.sens if truth else self.fpr
        k = np.asarray(k, dtype=float)
        if self.model == "beta_binomial" and self.rho > 0:
            c = 1 / self.rho - 1
            out = betaln(p * c + k, (1 - p) * c + n - k) - betaln(p * c, (1 - p) * c)
            return out if np.ndim(out) else float(out)
        terms = [math.log1p(-self.rho) + k * math.log(p) + (n - k) * math.log1p(-p)]
        if self.rho > 0 and n > 0:
            terms.append(np.where(k == n, math.log(self.rho) + math.log(p), -np.inf))
            terms.append(np.where(k == 0, math.log(self.rho) + math.log1p(-p), -np.inf))
        out = np.logaddexp.reduce(np.stack(terms), axis=0)
        return np.where(n == 0, 0.0, out) if np.ndim(out) else float(0.0 if n == 0 else out)

    def log_lr(self, k, n):
        return self.log_lik(k, n, True) - self.log_lik(k, n, False)

    def log_lr_ess(self, k, n):
        """APPROXIMATION: n_eff = n / (1 + (n-1) rho) independent-equivalent verdicts (Kish design
        effect for equicorrelated items); log LR = (n_eff / n) * sum of per-verdict log LRs."""
        if n == 0:
            return 0.0 * np.asarray(k, dtype=float)
        la, lr = math.log(self.sens / self.fpr), math.log((1 - self.sens) / (1 - self.fpr))
        return (1.0 / (1 + (n - 1) * self.rho)) * (np.asarray(k, dtype=float) * la + (n - np.asarray(k)) * lr)


@dataclass(frozen=True)
class Obs:
    id: str
    method: str | None = None       # verdict evidence: method key + verdict
    verdict: bool | None = None
    lik_true: float | None = None   # standalone evidence: explicit P(e|H), P(e|not H)
    lik_false: float | None = None

    def __post_init__(self):
        verdict_kind = self.method is not None and self.verdict is not None
        explicit = self.lik_true is not None and self.lik_false is not None
        if verdict_kind == explicit:
            raise ValueError(f"observation {self.id!r} must be exactly one of verdict / explicit likelihood")
        if explicit and not (self.lik_true > 0 and self.lik_false > 0):
            raise ValueError("likelihoods must be positive")


@dataclass(frozen=True)
class Belief:
    """Immutable belief state: stable prior + the set of incorporated evidence."""
    prior: float
    methods: Mapping[str, Method]
    observations: tuple[Obs, ...] = ()
    _ids: frozenset[str] = field(default=frozenset(), repr=False, compare=False)

    def __post_init__(self):
        if not 0 < self.prior < 1:
            raise ValueError("prior must be in (0, 1)")
        object.__setattr__(self, "methods", MappingProxyType(dict(self.methods)))
        object.__setattr__(self, "_ids", frozenset(o.id for o in self.observations))
        if len(self._ids) != len(self.observations):
            raise ValueError("duplicate observation ids")
        for o in self.observations:
            if o.method is not None and o.method not in self.methods:
                raise ValueError(f"unknown method {o.method!r}")

    def add(self, *obs: Obs) -> Belief:
        """Incorporate NEW evidence. Re-adding an incorporated id is an error, never a second update."""
        dup = [o.id for o in obs if o.id in self._ids]
        if dup:
            raise ValueError(f"evidence already incorporated: {dup}")
        return Belief(self.prior, self.methods, self.observations + tuple(obs))

    def sync(self, history: Iterable[Obs]) -> Belief:
        """Idempotent: given the full evidence history, incorporate only the items not yet seen."""
        known = {o.id: o for o in self.observations}
        fresh = []
        for o in history:
            if o.id in known:
                if known[o.id] != o:
                    raise ValueError(f"evidence {o.id!r} changed after incorporation; retract and re-add")
            else:
                fresh.append(o)
                known[o.id] = o
        return self.add(*fresh) if fresh else self

    def _counts(self) -> dict[str, tuple[int, int]]:
        c: dict[str, list[int]] = {}
        for o in self.observations:
            if o.method is not None:
                kn = c.setdefault(o.method, [0, 0])
                kn[0] += bool(o.verdict)
                kn[1] += 1
        return {m: (k, n) for m, (k, n) in c.items()}

    def log_lr(self) -> float:
        """Exact joint log likelihood ratio of all incorporated evidence."""
        s = sum(math.log(o.lik_true / o.lik_false) for o in self.observations if o.method is None)
        return s + sum(float(self.methods[m].log_lr(k, n)) for m, (k, n) in self._counts().items())

    def log_lr_ess(self) -> float:
        s = sum(math.log(o.lik_true / o.lik_false) for o in self.observations if o.method is None)
        return s + sum(float(self.methods[m].log_lr_ess(k, n)) for m, (k, n) in self._counts().items())

    def posterior(self) -> float:
        return sigmoid(logit(self.prior) + self.log_lr())

    def posterior_ess(self) -> float:
        """APPROXIMATION (effective sample size); see Method.log_lr_ess."""
        return sigmoid(logit(self.prior) + self.log_lr_ess())

    def conditional_log_lr(self, o: Obs) -> float:
        """log P(o | past, H) / P(o | past, not H): the coherent sequential likelihood of one new item."""
        return self.add(o).log_lr() - self.log_lr()


def sequential_posterior(prior: float, methods: Mapping[str, Method], stream: Iterable[Obs]) -> float:
    """Update a running posterior one item at a time with conditional likelihoods (equals batch)."""
    p, b = prior, Belief(prior, methods)
    for o in stream:
        p = sigmoid(logit(p) + b.conditional_log_lr(o))
        b = b.add(o)
    return p


# ---------------------------------------------------------------- calibration and reliability
def brier(p, y) -> float:
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def log_score(p, y) -> float:
    p = np.clip(np.asarray(p, dtype=float), 1e-15, 1 - 1e-15)
    y = np.asarray(y)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log1p(-p)))


def reliability(p, y, bins: int = 10) -> tuple[float, list[tuple[float, float, int, float, float]]]:
    """Expected calibration error and reliability-diagram rows (lo, hi, count, mean_p, freq_true)."""
    p, y = np.asarray(p, dtype=float), np.asarray(y, dtype=float)
    idx = np.minimum((p * bins).astype(int), bins - 1)
    rows, ece = [], 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            rows.append((b / bins, (b + 1) / bins, int(m.sum()), float(p[m].mean()), float(y[m].mean())))
            ece += m.sum() / len(p) * abs(p[m].mean() - y[m].mean())
    return float(ece), rows


def _fit_rates(verdicts: np.ndarray, labels: np.ndarray) -> tuple[float, float, float]:
    """Beta(1,1)-smoothed sens, fpr and base rate from (items x verifiers) verdicts and labels.
    Unguarded: does not check where labels came from (used to show the self-labelling failure)."""
    v, y = np.asarray(verdicts, dtype=float), np.asarray(labels, dtype=bool)
    n_ver = v.shape[1]
    sens = (v[y].sum() + 1) / (y.sum() * n_ver + 2)
    fpr = (v[~y].sum() + 1) / ((~y).sum() * n_ver + 2)
    return float(sens), float(fpr), float((y.sum() + 1) / (len(y) + 2))


def estimate_reliability(verdicts, labels, label_sources) -> tuple[float, float, float]:
    """Verifier reliability from independently certified labels only (formal proof / checked
    counterexample). Controller-assigned statuses are rejected: they are not ground truth."""
    bad = sorted({s for s in label_sources if s not in CERTIFICATE_SOURCES})
    if bad:
        raise ValueError(f"calibration labels must come from independent certificates, got {bad}")
    return _fit_rates(verdicts, labels)


# ---------------------------------------------------------------- simulations
def draw_verdicts(rng, truth, n_verifiers, sens, fpr, rho, kind="common_mode"):
    """Verdict matrix (items x verifiers). 'common_mode' is the model above; 'beta_binomial' draws a
    per-item acceptance probability ~ Beta with the same mean and intra-class correlation rho
    (a structurally different dependence, used to test misspecification)."""
    p = np.where(truth, sens, fpr)
    n = len(truth)
    if kind == "common_mode":
        shared = rng.random(n) < p
        indep = rng.random((n, n_verifiers)) < p[:, None]
        return np.where((rng.random(n) < rho)[:, None], shared[:, None], indep)
    if rho > 0:
        p = rng.beta(p * (1 / rho - 1), (1 - p) * (1 / rho - 1))
    return rng.random((n, n_verifiers)) < p[:, None]


def _metrics(p, y) -> dict:
    sure = (p > 0.99) | (p < 0.01)
    ece, _ = reliability(p, y)
    wrong = (p > 0.5) != y.astype(bool)
    return {"brier": brier(p, y), "log": log_score(p, y), "ece": ece, "near_certain": float(sure.mean()),
            "near_certain_err": float(wrong[sure].mean()) if sure.any() else float("nan")}


def simulate_dependence(kind="common_mode", rho_true=0.5, n_verifiers=5, n_items=200_000, prior=0.5,
                        sens=0.85, fpr=0.15, seed=0, diagram=False) -> dict[str, dict]:
    """Calibration of the exact common-mode likelihood, the ESS approximation and naive independent
    multiplication when the data come from `kind` with correlation rho_true."""
    rng = np.random.default_rng(seed)
    y = rng.random(n_items) < prior
    k = draw_verdicts(rng, y, n_verifiers, sens, fpr, rho_true, kind).sum(1)
    est = {"naive_independent": ("exact", 0.0, "common_mode"), "ess_approx": ("ess", rho_true, "common_mode"),
           "exact_cm": ("exact", rho_true, "common_mode"), "exact_cm_half_rho": ("exact", rho_true / 2, "common_mode"),
           "exact_bb": ("exact", rho_true, "beta_binomial")}
    out = {}
    for name, (how, r, model) in est.items():
        m = Method("m", sens, fpr, r, model)
        llr = m.log_lr(k, n_verifiers) if how == "exact" else m.log_lr_ess(k, n_verifiers)
        out[name] = _metrics(sigmoid(logit(prior) + llr), y)
        if diagram:
            out[name]["reliability"] = reliability(sigmoid(logit(prior) + llr), y)[1]
    return out


def agreeing_table(ns=(1, 2, 3, 5, 10, 20), prior=0.5, sens=0.85, fpr=0.15, rho=0.5, n_sim=400_000, seed=1):
    """P(H | n of n verifiers accept) under each estimator, with the frequency observed when data are
    generated by the common-mode model with this rho."""
    rng = np.random.default_rng(seed)
    rows = []
    for n in ns:
        y = rng.random(n_sim) < prior
        allyes = draw_verdicts(rng, y, n, sens, fpr, rho).all(1)
        m0, m = Method("m", sens, fpr, 0.0), Method("m", sens, fpr, rho)
        rows.append({"n": n, "independent": float(sigmoid(logit(prior) + m0.log_lr(n, n))),
                     "ess_approx": float(sigmoid(logit(prior) + m.log_lr_ess(n, n))),
                     "exact_cm": float(sigmoid(logit(prior) + m.log_lr(n, n))),
                     "empirical": float(y[allyes].mean()), "n_agreeing_runs": int(allyes.sum())})
    return rows


def simulate_self_labelling(rounds=15, batch=2000, prior=0.4, sens=0.9, fpr=0.35, rho=0.5, n_verifiers=3,
                            cert_frac=0.1, init=(0.8, 0.2, 0.5), seed=2) -> dict[str, list[dict]]:
    """A controller calibrates its (biased, correlated) verifier family on its own assigned statuses
    (certificates where available, else its own posterior > 0.5), versus an estimator that uses only
    the independently certified subset, versus an oracle with the true parameters. All arms use the
    exact common-mode likelihood with the true rho, isolating the effect of the label source.
    Metrics are prequential: each round is scored before that round's labels are used."""
    rng = np.random.default_rng(seed)
    arms = {"controller_self_labels": init, "certificate_only": init, "oracle": (sens, fpr, prior)}
    data = {a: ([], []) for a in arms}
    hist: dict[str, list[dict]] = {a: [] for a in arms}
    for r in range(rounds):
        y = rng.random(batch) < prior
        v = draw_verdicts(rng, y, n_verifiers, sens, fpr, rho)
        cert = rng.random(batch) < cert_frac
        for arm, (s, f, pi) in arms.items():
            p = sigmoid(logit(pi) + Method("m", s, f, rho).log_lr(v.sum(1), n_verifiers))
            row = {"round": r + 1, "sens_hat": s, "fpr_hat": f, "prior_hat": pi, **_metrics(p, y),
                   "mean_conf_accepted": float(p[p > 0.5].mean()), "freq_true_accepted": float(y[p > 0.5].mean())}
            if arm == "controller_self_labels":
                own = np.where(cert, y, p > 0.5)  # the statuses the controller itself assigned
                row["self_assessed_brier"] = brier(p, own)
                data[arm][0].append(v)
                data[arm][1].append(own)
                arms[arm] = _fit_rates(np.concatenate(data[arm][0]), np.concatenate(data[arm][1]))
            elif arm == "certificate_only":
                data[arm][0].append(v[cert])
                data[arm][1].append(y[cert])
                yy = np.concatenate(data[arm][1])
                src = np.where(yy, "formal_proof", "checked_counterexample")
                arms[arm] = estimate_reliability(np.concatenate(data[arm][0]), yy, src)
            hist[arm].append(row)
    return hist


def _main() -> None:  # pragma: no cover - prints the numbers quoted in docs/epistemic_notes.md
    def fmt(d):
        return " ".join(f"{k}={v:.4f}" if isinstance(v, float) else f"{k}={v}" for k, v in d.items())
    print("## P(H | n of n agree), prior 0.5, sens 0.85, fpr 0.15, rho 0.5")
    for row in agreeing_table():
        print(fmt(row))
    for kind in ("common_mode", "beta_binomial"):
        for rho in (0.0, 0.3, 0.6, 0.9):
            print(f"## dependence={kind} rho_true={rho} n_verifiers=5 items=200000")
            for name, m in simulate_dependence(kind, rho).items():
                print(f"  {name:20s} {fmt(m)}")
    print("## reliability diagram, common_mode rho_true=0.6: (bin, count, mean_p, freq_true)")
    for name, m in simulate_dependence("common_mode", 0.6, diagram=True).items():
        if name in ("naive_independent", "exact_cm"):
            print(f"  {name}: " + "; ".join(f"[{lo:.1f},{hi:.1f}) n={c} p={mp:.3f} f={fr:.3f}"
                                           for lo, hi, c, mp, fr in m["reliability"]))
    print("## self-labelling (prior 0.4, sens 0.9, fpr 0.35, rho 0.5, 3 verifiers, 10% certified)")
    for arm, rows in simulate_self_labelling().items():
        for row in (rows[0], rows[4], rows[-1]):
            print(f"  {arm:24s} {fmt(row)}")


if __name__ == "__main__":  # pragma: no cover
    _main()
