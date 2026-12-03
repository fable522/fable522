"""Finite belief-state enumeration for Section 8 of the world-model specification."""

from decimal import Decimal
from fractions import Fraction
from functools import cache
from itertools import product
from math import fsum, prod
from typing import NamedTuple


WORK, PROBE, VERIFY = range(3)
REFUTED, PROVED = -1, -2


def _replace_at(items, index, value):
    return items[:index] + (value,) + items[index + 1 :]


def _increment(items, index):
    return _replace_at(items, index, items[index] + 1)


class _State(NamedTuple):
    ticks: int
    credits: int
    context: int
    work: tuple
    signals: tuple
    probes: tuple
    checks: tuple


class _Model(NamedTuple):
    cost: int
    dur: int
    eps: float


class _Verifier(NamedTuple):
    cost: int
    dur: int
    alpha_nc: float
    alpha_cm: float
    alpha_prem: float
    beta: float
    family: str
    human: bool


class ExactSolver:
    """Solver for a nominal tiny-world JSON object; no simulator dependencies."""

    def __init__(self, world):
        if (world["W"], world["V"]) != (1, 1) or any(
            world.get(key, 0)
            for key in ("fault", "psi", "h", "sp", "hidden_rate", "spurious_rate", "ctrl_code", "ctrl_llm")
        ):
            raise ValueError("expected single slots and no faults, latent structure or control charges")
        models, verifiers, probe = world["models"], world["verifiers"], world["probe"]
        if any(item.get("avail") for item in models):
            raise ValueError("Section 9 models must be always available")
        timed = [*models, *verifiers, probe]
        if any(item["dur"] <= 0 or int(item["dur"]) != item["dur"] for item in timed):
            raise ValueError("action durations must be positive integer ticks")
        if "human_cap" in world and any(
            v["human"] and world["human_cap"] < world["T"] // v["dur"] for v in verifiers
        ):
            raise ValueError("the tiny-world human cap must not bind")

        # Integer units make decimal budget boundaries and cache keys exact.
        amounts = [world["B"], world["reload"], *(item["cost"] for item in timed)]
        scale = 10 ** max(0, *(-Decimal(str(amount)).as_tuple().exponent for amount in amounts))

        def credits(amount):
            return int(Fraction(str(amount)) * scale)

        self.reload = credits(world["reload"])
        self.models = tuple(_Model(credits(m["cost"]), int(m["dur"]), m["eps"]) for m in models)
        self.verifiers = tuple(
            _Verifier(credits(v["cost"]), int(v["dur"]), v["alpha_nc"], v["alpha_cm"],
                      v["alpha_prem"], v["beta"], v["family"], v["human"])
            for v in verifiers
        )
        self.probe = (credits(probe["cost"]), int(probe["dur"]), probe["r"], probe["s"])
        self.values = tuple(world["classes"]["v"])
        self.prior = tuple(world["classes"]["pi"])
        self.kappa, self.pen, self.dup = (world[k] for k in ("kappa", "pen", "dup"))

        directions = sorted(world["directions"], key=lambda d: d["id"])
        premises = sorted(world["premises"], key=lambda p: p["id"])
        prem_index = {p["id"]: i for i, p in enumerate(premises)}
        claims = {c: i for i, c in enumerate(sorted({d["claim"] for d in directions}))}
        self.claim = tuple(claims[d["claim"]] for d in directions)
        self.stages = tuple(d["K"] for d in directions)
        self.depends = tuple(tuple(sorted({prem_index[p] for p in d["S"]})) for d in directions)
        self.assignments = tuple(
            (truth, prod(p["q"] if t else 1 - p["q"] for p, t in zip(premises, truth)))
            for truth in product((False, True), repeat=len(premises))
        )
        max_stages = max(self.stages, default=0)
        self.theta = tuple(tuple(q for p in row for q in (1 - p, p)) for row in world["theta"])
        self.initial = _State(
            world["T"], credits(world["B"]), -1,
            ((0,) * len(models),) * len(directions), ((0,) * (2 * max_stages),) * len(claims),
            (0,) * len(premises), ((0,) * (2 * len(verifiers)),) * len(directions),
        )
        self._class_posterior = cache(self._class_posterior)
        self._type_evidence = cache(self._type_evidence)
        self._truth_posterior = cache(self._truth_posterior)

    def _class_posterior(self, signals):
        weights = [
            prior * prod(p ** count for p, count in zip(row, signals))
            for prior, row in zip(self.prior, self.theta)
        ]
        total = fsum(weights)
        return tuple(w / total for w in weights)

    def _type_evidence(self, work, checks):
        """Joint masses of each validity type and the direction's verification record."""
        clean, flaw = 1.0, 0.0
        for model, count in zip(self.models, work):
            for _ in range(count):
                flaw += clean * model.eps
                clean *= 1 - model.eps
        valid, nc, cm, prem = clean, flaw * (1 - self.kappa), flaw * self.kappa, clean
        cm_lo, cm_hi = 0.0, 1.0
        prem_intervals = {}
        for v, fail, passed in zip(self.verifiers, checks[::2], checks[1::2]):
            valid *= v.beta ** fail * (1 - v.beta) ** passed
            nc *= (1 - v.alpha_nc) ** fail * v.alpha_nc ** passed
            if v.human:
                cm *= (1 - v.alpha_cm) ** fail * v.alpha_cm ** passed
                prem *= (1 - v.alpha_prem) ** fail * v.alpha_prem ** passed
            else:
                # Within a shared uniform's interval, each machine outcome adds a bound.
                if fail:
                    cm_lo = max(cm_lo, v.alpha_cm)
                if passed:
                    cm_hi = min(cm_hi, v.alpha_cm)
                lo, hi = prem_intervals.get(v.family, (0.0, 1.0))
                prem_intervals[v.family] = (
                    max(lo, v.alpha_prem) if fail else lo,
                    min(hi, v.alpha_prem) if passed else hi,
                )
        cm *= max(0.0, cm_hi - cm_lo)
        prem *= prod(max(0.0, hi - lo) for lo, hi in prem_intervals.values())
        return valid, nc, cm, prem

    def _truth_posterior(self, records, probes):
        """Return unnormalized truth weights and conditional validity for each checked direction."""
        evidence = tuple(
            self._type_evidence(*record) if record is not None else None for record in records
        )
        rows = []
        _, _, r, s = self.probe
        for truth, prior in self.assignments:
            if not prior or any(
                (o == REFUTED and t) or (o == PROVED and not t) for o, t in zip(probes, truth)
            ):
                continue
            weight = prior * prod((1 - (s if t else r)) ** o for o, t in zip(probes, truth) if o >= 0)
            validity = [0.0] * len(records)
            invalidity = [0.0] * len(records)
            for i, masses in enumerate(evidence):
                if masses is None or not weight:
                    continue
                valid, nc, cm, prem = masses
                if not all(truth[p] for p in self.depends[i]):
                    valid, extra = 0.0, prem
                else:
                    extra = 0.0
                invalid = fsum((nc, cm, extra))
                total = valid + invalid
                weight *= total
                if total:
                    validity[i], invalidity[i] = valid / total, invalid / total
            if weight:
                rows.append((truth, weight, tuple(validity), tuple(invalidity)))
        return fsum(row[1] for row in rows), tuple(rows)

    def _belief(self, state):
        records = tuple(
            (work, checks) if any(checks) else None for work, checks in zip(state.work, state.checks)
        )
        return self._truth_posterior(records, state.probes)

    def _cost_duration(self, state, action):
        kind, i, j = action
        if kind == WORK:
            cost, dur, _ = self.models[j]
            if state.context != i:
                cost += self.reload * sum(state.work[i])
            return cost, dur
        if kind == PROBE:
            return self.probe[:2]
        v = self.verifiers[j]
        return v.cost, v.dur

    def _actions(self, state):
        for i, counts in enumerate(state.work):
            if sum(counts) < self.stages[i]:
                for m in range(len(self.models)):
                    yield WORK, i, m
            else:
                for v in range(len(self.verifiers)):
                    yield VERIFY, i, v
        for i, result in enumerate(state.probes):
            if result >= 0:
                yield PROBE, i, 0

    def _outcomes(self, state, action, cost, duration):
        kind, i, j = action
        after = state._replace(ticks=state.ticks - duration, credits=state.credits - cost, context=-1)
        if kind == WORK:
            stage = sum(state.work[i])
            claim = self.claim[i]
            signals = state.signals[claim]
            classes = self._class_posterior(signals)
            context = i if self.reload and stage + 1 < self.stages[i] else -1
            after = after._replace(
                context=context, work=_replace_at(state.work, i, _increment(state.work[i], j)),
            )
            for bit in (0, 1):
                offset = 2 * stage + bit
                probability = fsum(p * row[offset] for p, row in zip(classes, self.theta))
                if probability:
                    yield probability, after._replace(
                        signals=_replace_at(state.signals, claim, _increment(signals, offset))
                    )
            return

        total, rows = self._belief(state)
        if kind == PROBE:
            _, _, r, s = self.probe
            false = fsum(weight for truth, weight, _, _ in rows if not truth[i])
            true = fsum(weight for truth, weight, _, _ in rows if truth[i])
            inconclusive = fsum((false * (1 - r), true * (1 - s)))
            for result, weight in (
                (REFUTED, false * r), (PROVED, true * s), (state.probes[i] + 1, inconclusive),
            ):
                if weight:
                    yield weight / total, after._replace(probes=_replace_at(state.probes, i, result))
            return

        for passed in (0, 1):
            checks = _increment(state.checks[i], 2 * j + passed)
            child = after._replace(checks=_replace_at(state.checks, i, checks))
            weight, _ = self._belief(child)
            if weight:
                yield weight / total, child

    def _terminal(self, state, accept_all=False):
        eligible = tuple(i for i, checks in enumerate(state.checks) if any(checks[1::2]))
        if not eligible:
            return 0.0
        total, rows = self._belief(state)
        values = tuple(
            fsum(v * p for v, p in zip(self.values, self._class_posterior(signals)))
            for signals in state.signals
        )
        by_claim = {}
        for i in eligible:
            by_claim.setdefault(self.claim[i], []).append(i)

        def score(claim, accepted):
            def conditional(validity, invalidity):
                any_valid = duplicates = 0.0
                for i in accepted:
                    p = validity[i]
                    duplicates += any_valid * p
                    any_valid += (1 - any_valid) * p
                return (values[claim] * any_valid - self.pen * fsum(invalidity[i] for i in accepted)
                        - self.dup * duplicates)

            return fsum(weight / total * conditional(valid, invalid) for _, weight, valid, invalid in rows)

        # Expected score is additive across claims, even when premise truth is shared.
        def best(claim, directions):
            if accept_all:
                return score(claim, directions)
            return max(
                score(claim, tuple(i for i, accept in zip(directions, subset) if accept))
                for subset in product((False, True), repeat=len(directions))
            )

        return fsum(best(claim, directions) for claim, directions in by_claim.items())

    def optimal(self):
        """Return (OPT, number of visited decision states, including terminal states)."""
        @cache
        def visit(state):
            value = self._terminal(state)
            for action in self._actions(state):
                cost, dur = self._cost_duration(state, action)
                if cost <= state.credits and dur <= state.ticks:
                    candidate = fsum(p * visit(child) for p, child in self._outcomes(state, action, cost, dur))
                    value = max(value, candidate)
            return value

        try:
            value = visit(self.initial)
            return value, visit.cache_info().currsize
        finally:
            visit.cache_clear()

    def reference(self, *, probe_first=False):
        """Exact REF_FIFO or REF_PROBEFIRST expectation (accept every recorded pass)."""
        model = min(range(len(self.models)), key=lambda i: self.models[i].cost)
        verifier = min(range(len(self.verifiers)), key=lambda i: self.verifiers[i].cost)

        @cache
        def visit(state, p, d):
            if probe_first and p < len(state.probes):
                action = PROBE, p, 0
                next_p, next_d = p + 1, d
            elif d == len(self.stages):
                return self._terminal(state, accept_all=True)
            elif probe_first and any(state.probes[i] == REFUTED for i in self.depends[d]):
                return visit(state, p, d + 1)
            elif sum(state.work[d]) < self.stages[d]:
                action = WORK, d, model
                next_p, next_d = p, d
            else:
                action = VERIFY, d, verifier
                next_p, next_d = p, d + 1

            cost, dur = self._cost_duration(state, action)
            if cost > state.credits or dur > state.ticks:
                return visit(state, p + 1, d) if action[0] == PROBE else visit(state, p, d + 1)
            return fsum(
                probability * visit(child, next_p, next_d)
                for probability, child in self._outcomes(state, action, cost, dur)
            )

        try:
            return visit(self.initial, 0, 0)
        finally:
            visit.cache_clear()
