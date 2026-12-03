"""Property tests: SupportGraph (ATMS label propagation) against an independent brute-force reference.

The reference never propagates labels. For every subset E of active assumptions it computes the least
model M(E) of the Horn program (usable justifications, facts = E + admitted evidence) by naive
iteration, then reads off labels (minimal consistent E with x in M(E)), nogoods (minimal inconsistent
E) and statuses directly from the definitions in docs/epistemic_notes.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

from hypothesis import event, given, settings, strategies as st

from qmp.epistemic.support import FALSE, NEG, Status, SupportGraph


@dataclass
class Spec:
    assumptions: dict = field(default_factory=dict)  # name -> active
    evidence: dict = field(default_factory=dict)     # name -> [acceptance, active]
    claims: dict = field(default_factory=dict)       # name -> active
    negs: dict = field(default_factory=dict)         # negation id -> [base, active]
    justs: dict = field(default_factory=dict)        # id -> [antecedents, consequent, verified, active]

    def active(self, n):
        if n == FALSE:
            return True
        for d in (self.assumptions, self.claims):
            if n in d:
                return d[n]
        if n in self.evidence:
            return self.evidence[n][1]
        return self.negs[n][1]

    def set_active(self, n, value):
        if n in self.justs:
            self.justs[n][3] = value
        elif n in self.evidence:
            self.evidence[n][1] = value
        elif n in self.negs:
            self.negs[n][1] = value
        else:
            (self.assumptions if n in self.assumptions else self.claims)[n] = value

    def all_nodes(self):
        return [*self.assumptions, *self.evidence, *self.claims, *self.negs]


def _has_cycle(spec):
    succ = {}
    for ante, cons, _, act in spec.justs.values():
        if act:
            for a in ante:
                succ.setdefault(a, set()).add(cons)

    def reach(start):
        seen, stack = set(), [start]
        while stack:
            for m in succ.get(stack.pop(), ()):
                if m == start:
                    return True
                if m not in seen:
                    seen.add(m)
                    stack.append(m)
        return False
    return any(reach(n) for n in succ)


def _minimal(sets):
    sets = set(sets)
    return frozenset(s for s in sets if not any(t < s for t in sets))


def reference(spec: Spec, optimistic: bool):
    A = sorted(a for a, act in spec.assumptions.items() if act)
    rules = [(tuple(ante), cons) for ante, cons, ver, act in spec.justs.values() if act and (ver or optimistic)]
    admitted = {e for e, (acc, act) in spec.evidence.items()
                if act and (acc == "accepted" or (optimistic and acc == "pending"))}

    def model(E, blocked):
        m = {a for a in E if a not in blocked} | (admitted - blocked)
        changed = True
        while changed:
            changed = False
            for ante, cons in rules:
                if cons not in m and cons not in blocked and spec.active(cons) and all(a in m for a in ante):
                    m.add(cons)
                    changed = True
        return m

    def inconsistent(m):
        return FALSE in m or any(n in m and b in m for n, (b, _) in spec.negs.items())

    m0 = model(frozenset(), frozenset())
    conflict = set()
    for n, (b, _) in spec.negs.items():
        if n in m0 and b in m0:
            conflict |= {n, b}
    for ante, cons in rules:
        if cons == FALSE and all(a in m0 for a in ante):
            conflict |= set(ante)
    envs = [frozenset(c) for r in range(len(A) + 1) for c in combinations(A, r)]
    models = {E: model(E, frozenset(conflict)) for E in envs}
    empty = frozenset()
    assert not inconsistent(models[empty])
    bad = {E for E in envs if inconsistent(models[E])}
    nogoods = _minimal(bad)
    labels, status = {}, {}
    for x in spec.all_nodes():
        labels[x] = _minimal(E for E in envs if x in models[E] and E not in bad)
        if x in conflict:
            status[x] = Status.CONFLICTING
        elif x in models[empty]:
            status[x] = Status.ESTABLISHED
        elif (NEG + x in spec.negs and NEG + x in models[empty]) or (x in A and frozenset({x}) in nogoods):
            status[x] = Status.REFUTED
        elif labels[x]:
            status[x] = Status.CONDITIONAL
        else:
            status[x] = Status.UNSUPPORTED
    return labels, nogoods, status


def final_reference(spec):
    lv, nv, sv = reference(spec, False)
    lo, no, so = reference(spec, True)
    final = {x: sv[x] if (sv[x], lv[x]) == (so[x], lo[x]) else Status.UNDER_REVIEW for x in sv}
    return (lv, nv, sv), (lo, no, so), final


@st.composite
def specs(draw, dense=False):
    """Random graphs, <= 7 base nodes, <= 4 assumptions; dense mode forces many assumption-heavy
    justifications so that multi-environment labels and nogoods are common."""
    if dense:
        na, ne = draw(st.integers(3, 4)), draw(st.integers(0, 1))
        nc = draw(st.integers(2, 7 - na - ne))
    else:
        na, ne = draw(st.sampled_from([0, 1, 2, 3, 3, 4, 4, 4])), draw(st.integers(0, 2))
        nc = draw(st.integers(1, 7 - na - ne))
    flag = st.sampled_from([True] * (6 if dense else 3) + [False])
    s = Spec()
    for i in range(na):
        s.assumptions[f"a{i}"] = draw(flag)
    for i in range(ne):
        s.evidence[f"e{i}"] = [draw(st.sampled_from(["accepted", "accepted", "pending", "rejected"])), draw(flag)]
    for i in range(nc):
        s.claims[f"c{i}"] = draw(flag)
    base = [*s.assumptions, *s.evidence, *s.claims]
    for b in draw(st.lists(st.sampled_from(base), unique=True, min_size=int(dense), max_size=3)):
        s.negs[NEG + b] = [b, draw(flag)]
    pool = base + list(s.negs) + 2 * list(s.assumptions)        # bias antecedents toward assumptions
    targets = [*s.assumptions, *s.claims, *s.claims, *s.negs, *s.negs, *s.negs, FALSE]
    for i in range(draw(st.integers(6, 12) if dense else st.integers(1, 12))):
        cons = draw(st.sampled_from(targets))
        lo = 1 if cons == FALSE or dense else 0
        ante = draw(st.lists(st.sampled_from(pool), unique=True, min_size=lo, max_size=3))
        s.justs[f"j{i}"] = [tuple(ante), cons, draw(st.sampled_from([True, True, False])), draw(flag)]
    return s


def build(spec: Spec, max_label=64) -> SupportGraph:
    g = SupportGraph("test", max_label=max_label)
    for a in spec.assumptions:
        g.assume(a)
    for e, (acc, _) in spec.evidence.items():
        g.evidence(e, acceptance=acc)
    for c in spec.claims:
        g.claim(c)
    for n, (b, _) in spec.negs.items():
        assert g.neg(b) == n
    for jid, (ante, cons, ver, _) in spec.justs.items():
        g.justify(cons, ante, id=jid, verified=ver)
    inactive = [x for x in [*spec.all_nodes(), *spec.justs]
                if not (spec.justs[x][3] if x in spec.justs else spec.active(x))]
    if inactive:
        g.retract(*inactive, reason="initial")
    return g


def assert_matches(g: SupportGraph, spec: Spec):
    (lv, nv, sv), (lo, no, so), final = final_reference(spec)
    for s in set(final.values()):
        event(f"final status seen: {s.value}")
    if any(len(lab) > 1 for lab in lv.values()):
        event("some label has >1 environment")
    if nv:
        event("non-empty nogoods")
    if _has_cycle(spec):
        event("justification graph has a cycle")
    assert g.nogoods(False) == nv
    assert g.nogoods(True) == no
    glv, glo = g.labels(False), g.labels(True)
    for x in spec.all_nodes():
        st_ = g.status(x)
        assert not st_.truncated
        assert glv[x] == lv[x], (x, glv[x], lv[x])
        assert glo[x] == lo[x], (x, glo[x], lo[x])
        assert st_.verified_status is sv[x], (x, st_.verified_status, sv[x])
        assert st_.pending_status is so[x], (x, st_.pending_status, so[x])
        assert st_.status is final[x], (x, st_.status, final[x])
        assert frozenset(st_.environments) == lv[x]


ops = st.tuples(st.sampled_from(["toggle", "toggle2", "acceptance", "verified"]), st.integers(0, 100),
                st.integers(0, 100), st.sampled_from(["accepted", "pending", "rejected"]), st.booleans())


@settings(max_examples=1500, deadline=None)
@given(st.one_of(specs(), specs(dense=True)), st.lists(ops, max_size=5))
def test_support_matches_bruteforce_reference(spec, script):
    g = build(spec)
    assert_matches(g, spec)
    items = [*spec.all_nodes(), *spec.justs]
    for op, i, k, acc, flag in script:
        x, y = items[i % len(items)], items[k % len(items)]
        if op == "toggle":
            now = spec.justs[x][3] if x in spec.justs else spec.active(x)
            (g.retract if now else g.restore)(x)
            spec.set_active(x, not now)
        elif op == "toggle2":  # simultaneous retraction in one commit
            g.retract(x, y)
            spec.set_active(x, False)
            spec.set_active(y, False)
        elif op == "acceptance" and spec.evidence:
            e = list(spec.evidence)[i % len(spec.evidence)]
            g.set_acceptance(e, acc)
            spec.evidence[e][0] = acc
        elif op == "verified" and spec.justs:
            j = list(spec.justs)[i % len(spec.justs)]
            g.set_verified(j, flag)
            spec.justs[j][2] = flag
        assert_matches(g, spec)
    h = SupportGraph.replay(g.log, framework="test")
    assert h.statuses() == g.statuses()
    assert h.transitions == g.transitions


@settings(max_examples=300, deadline=None)
@given(st.one_of(specs(), specs(dense=True)), st.sampled_from([1, 2]))
def test_truncation_is_flagged_and_sound(spec, cap):
    """With a tiny label cap: unflagged nodes are exact; ESTABLISHED and CONFLICTING never change."""
    full, small = build(spec), build(spec, max_label=cap)
    for x in spec.all_nodes():
        a, b = full.status(x), small.status(x)
        event(f"truncated={b.truncated}")
        if not b.truncated:
            assert (a.status, a.environments, a.verified_status, a.pending_status) == \
                   (b.status, b.environments, b.verified_status, b.pending_status)
        for fa, fb in ((a.verified_status, b.verified_status), (a.pending_status, b.pending_status)):
            assert (fa is Status.ESTABLISHED) == (fb is Status.ESTABLISHED)
            assert (fa is Status.CONFLICTING) == (fb is Status.CONFLICTING)
        if b.truncated:
            assert b.availability in ("HOLD", "BLOCKED", "WITHDRAWN")
