"""Named regression tests for K6 support semantics (mandate I06, I07, I11)."""
from __future__ import annotations

import pytest

from qmp.epistemic.support import Acceptance, Edge, Status, SupportGraph

E, C, U, R, X, UR = (Status.ESTABLISHED, Status.CONDITIONAL, Status.UNSUPPORTED, Status.REFUTED,
                     Status.CONFLICTING, Status.UNDER_REVIEW)


def envs(g, n):
    return {frozenset(e) for e in g.status(n).environments}


def test_or_route_survives_refutation_of_one_antecedent():
    g = SupportGraph("ZFC")
    for a in "ABD":
        g.assume(a)
    g.claim("C")
    g.justify("C", ["A", "B"])
    g.justify("C", ["D"])
    assert g.status("C").status is C and envs(g, "C") == {frozenset("AB"), frozenset("D")}
    g.evidence("cex", "checked counterexample to A")
    g.refute("A", ["cex"], method="checked_counterexample", certificate="cex.json")
    assert g.status("A").status is R
    assert g.status("C").status is C and envs(g, "C") == {frozenset("D")}
    # with D itself established, C stays ESTABLISHED although the (A AND B) route is dead
    g.evidence("proofD")
    g.justify("D", ["proofD"])
    assert g.status("C").status is E and g.status("C").framework == "ZFC"


def test_conditional_theorem_survives_refutation_of_its_hypothesis():
    g = SupportGraph("Lean4/mathlib")
    g.assume("A")
    g.claim("A=>C")
    g.claim("C")
    g.evidence("lean_proof", "kernel-checked proof of A => C")
    g.justify("A=>C", ["lean_proof"], method="lean4", certificate="sha256:abc")
    g.justify("C", ["A", "A=>C"], method="modus_ponens")
    assert g.status("A=>C").status is E
    assert g.status("C").status is C and envs(g, "C") == {frozenset("A")}
    g.evidence("cex")
    g.refute("A", ["cex"])
    assert g.status("A").status is R
    assert g.status("A=>C").status is E          # the theorem is its own claim
    assert g.status("C").status is U             # not-A and (A => C) do not make C false
    assert g.status("C").status is not R


def test_cyclic_self_support_is_rejected_and_does_not_linger():
    g = SupportGraph()
    g.claim("X")
    g.claim("Y")
    g.justify("X", ["Y"])
    g.justify("Y", ["X"])
    assert g.status("X").status is U and g.status("Y").status is U
    g.evidence("e")
    g.justify("Y", ["e"], id="grounded")
    assert g.status("X").status is E and g.status("Y").status is E
    g.retract("grounded")       # the cycle must not keep itself alive (classic JTMS failure)
    assert g.status("X").status is U and g.status("Y").status is U
    g.assume("A")
    g.justify("X", ["A"])
    assert envs(g, "Y") == {frozenset("A")}  # cycle passes on only grounded environments


def test_descendants_become_unsupported_not_refuted():
    g = SupportGraph()
    g.assume("A")
    prev = "A"
    for n in "BCD":
        g.claim(n)
        g.justify(n, [prev])
        prev = n
    g.evidence("cex")
    g.refute("A", ["cex"])
    assert g.status("A").status is R
    for n in "BCD":
        s = g.status(n)
        assert s.status is U and s.availability == "BLOCKED"
    assert not any(n.startswith("not:") and n != "not:A" for n in g.nodes)


def test_restoration_after_retraction_reconsiders_refuted_premise():
    g = SupportGraph()
    g.assume("A")
    g.claim("C")
    g.justify("C", ["A"])
    g.evidence("cex", "counterexample to A")
    g.refute("A", ["cex"])
    assert (g.status("A").status, g.status("C").status) == (R, U)
    g.retract("cex", reason="counterexample checker bug found")
    assert (g.status("A").status, g.status("C").status) == (C, C)
    assert g.status("cex").artifact_status == "WITHDRAWN" and g.status("cex").evidence_status == "RETRACTED"
    assert "cex" in g.nodes and any(ev["op"] == "node" and ev["id"] == "cex" for ev in g.log)
    hist = [(n, old, new) for _, n, old, new in g.transitions if n == "A"]
    assert (R, C) in [(o, n) for _, o, n in hist]
    g.restore("cex", reason="bug report was wrong")
    assert (g.status("A").status, g.status("C").status) == (R, U)
    assert (Edge.RETRACTS in {e for _, _, e in g.edges()})


def test_simultaneous_retractions_are_one_commit():
    g = SupportGraph()
    g.claim("C")
    g.evidence("e1")
    g.evidence("e2")
    g.justify("C", ["e1"])
    g.justify("C", ["e2"])
    g.retract("e1")
    assert g.status("C").status is E
    g.restore("e1")
    n_before = len(g.transitions)
    g.retract("e1", "e2", reason="shared faulty source")
    assert g.status("C").status is U
    new = g.transitions[n_before:]
    assert len({c for c, *_ in new}) == 1 and ("C", E, U) in [(n, o, s) for _, n, o, s in new]
    with g.batch():
        g.restore("e2")
        g.retract("e2")
    assert g.status("C").status is U and len(g.transitions) == n_before + len(new)  # no flicker recorded
    with pytest.raises(ValueError):
        g.retract("e1", "nonexistent")   # validated before any mutation
    assert g.status("C").status is U and not g.nodes["e1"].active


def test_conflict_detected_and_blocks_acceptance_without_explosion():
    g = SupportGraph()
    for n in ("X", "Y", "Z"):
        g.claim(n)
    for e in ("e1", "e2", "e3"):
        g.evidence(e)
    g.justify("X", ["e1"])
    g.justify("Y", ["X"])
    g.justify("Z", ["e3"])
    g.accept("X", principal="reviewer-1")
    assert g.status("X").authorization == "ACCEPTED"
    g.refute("X", ["e2"])
    for n in ("X", "not:X"):
        assert g.status(n).status is X and g.status(n).availability == "BLOCKED"
    assert g.status("Y").status is U            # nothing is derived from a quarantined conflict
    assert g.status("Z").status is E            # no ex-falso explosion
    assert g.status("X").authorization == "ACCEPTED_LAPSED"
    with pytest.raises(PermissionError):
        g.accept("X", principal="reviewer-2")
    g.claim("W")
    g.assume("A")
    g.justify("W", ["A", "X"])
    assert g.status("W").status is U
    g.retract("e2", reason="refutation withdrawn")
    assert g.status("X").status is E and g.status("Y").status is E and envs(g, "W") == {frozenset("A")}
    g.accept("X", principal="reviewer-2")


def test_contradiction_nogood_between_assumptions():
    g = SupportGraph()
    g.assume("A")
    g.assume("B")
    g.claim("C")
    g.justify("C", ["A"])
    g.justify("C", ["B"])
    g.contradiction("A", "B")
    assert g.nogoods() == {frozenset("AB")}
    assert g.status("A").status is C and g.status("B").status is C   # jointly, not singly, refuted


def test_exposure_is_not_support_and_only_flags_review():
    g = SupportGraph()
    g.evidence("S", "a paper")
    g.evidence("proofY", "independent checked proof")
    g.claim("X")
    g.claim("Y")
    g.justify("X", ["S"])                 # X declares support from S
    g.justify("Y", ["proofY"])            # Y's author merely read S
    g.expose("Y", "S")
    assert g.status("Y").review_flags == ()
    assert ("Y", "S", Edge.EXPOSED_TO) in g.edges()
    g.retract("S", reason="paper withdrawn")
    assert g.status("X").status is U
    y = g.status("Y")
    assert y.status is E and y.review_flags == ("exposed_to:S",) and y.availability == "HOLD"
    with pytest.raises(PermissionError):
        g.accept("Y", "reviewer")
    g.clear_review("Y", "S", reviewer="auditor")
    assert g.status("Y").availability == "USABLE"
    g.accept("Y", "reviewer")


def test_pending_refutation_puts_claim_under_review():
    g = SupportGraph()
    g.claim("X")
    g.evidence("e")
    g.justify("X", ["e"])
    g.evidence("cand", acceptance=Acceptance.PENDING)
    j = g.refute("X", ["cand"], verified=False)
    s = g.status("X")
    assert (s.status, s.verified_status, s.pending_status, s.availability) == (UR, E, X, "HOLD")
    g.set_acceptance("cand", "accepted")
    assert g.status("X").status is UR
    g.set_verified(j, True, certificate="cert-1")
    assert g.status("X").status is X
    g.set_acceptance("cand", "rejected")
    assert g.status("X").status is E


def test_unverified_route_and_inadmissible_method():
    g = SupportGraph("ZFC", admissible_methods={"lean4", "human_refereed"})
    g.claim("T")
    g.evidence("num", "numerical check to 1e6")
    g.justify("T", ["num"], method="numerical")
    s = g.status("T")
    assert s.status is U and s.evidence_status == "NO_ROUTE"   # numerics never establish in ZFC
    j = g.justify("T", ["num"], method="lean4", verified=False)
    assert g.status("T").status is UR and g.status("T").evidence_status == "UNVERIFIED_ROUTE_ONLY"
    g.set_verified(j)
    assert g.status("T").status is E


def test_tests_confer_no_support():
    g = SupportGraph()
    g.assume("A")
    before = g.status("A")
    g.record_test("A", tester="fuzzer", outcome="survived 10^6 random cases")
    assert g.status("A") == before and ("fuzzer", "A", Edge.TESTS) in g.edges()


def test_supersession_and_history_are_append_only():
    g = SupportGraph()
    g.evidence("e")
    g.claim("C_v1")
    g.claim("C_v2")
    g.justify("C_v1", ["e"])
    g.justify("C_v2", ["e"])
    g.supersede("C_v1", "C_v2")
    s = g.status("C_v1")
    assert s.status is E and s.artifact_status == "SUPERSEDED" and s.availability == "SUPERSEDED"
    n = len(g.log)
    g.retract("e")
    assert g.log[:n] == SupportGraph.replay(g.log[:n]).log      # earlier records untouched
    assert g.status("C_v2").status is U


def test_truncation_is_reported():
    g = SupportGraph(max_label=2)
    g.claim("C")
    for i in range(4):
        g.assume(f"a{i}")
        g.justify("C", [f"a{i}"])
    g.claim("D")
    g.justify("D", ["C"])
    for n in ("C", "D"):
        s = g.status(n)
        assert s.truncated and s.availability == "HOLD" and len(s.environments) == 2
    assert not g.status("a0").truncated


def test_edges_are_typed():
    g = SupportGraph()
    g.assume("A")
    g.evidence("L")
    g.claim("C")
    g.justify("C", ["A", "L"], id="j1")
    g.justify("C", ["L"], id="j2")
    es = set(g.edges())
    assert {("A", "j1", Edge.ASSUMES), ("L", "j1", Edge.USES), ("j1", "C", Edge.ESTABLISHES),
            ("j2", "C", Edge.ALTERNATIVE)} <= es
