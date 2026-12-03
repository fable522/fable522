"""Unit tests of the K1-K5 transitions: authority, amount validation, lifecycle, fencing, acceptance."""
import copy
import math

import pytest

from kit import *  # noqa: F401,F403
from qmp.kernel.core import Kernel, Rejection, canon


def flow(sim, a="a1", **kw):
    sim.run(propose(a, **kw), admit(a), dispatch(a))


# ------------------------------------------------------------------ K1 authority
@pytest.mark.parametrize("bad", [1.0, float("nan"), float("inf"), -1, True, "5", None, 2**63])
def test_bad_amounts_rejected(bad):
    s = Sim()
    s.no(adm("set_limits", limits={"usd_u": bad}), "BAD_AMOUNT")
    s.no(adm("register_provider", provider="px", max_charge={"usd_u": bad}, slots=1), "BAD_AMOUNT")


def test_unknown_unit_and_unit_mismatch():
    s = Sim()
    s.no(adm("set_limits", limits={"bitcoin": 5}), "UNKNOWN_UNIT")
    s.ok(adm("set_limits", limits={"usd_u": 1000}))  # tokens no longer a limit dimension
    s.ok(propose("a1", provider="pb"))
    s.no(admit("a1"), "UNKNOWN_UNIT")  # pb charges tokens, the project has no tokens limit
    s.audit()


def test_policy_cannot_hold_privileged_verbs():
    s = Sim()
    s.no(adm("grant", grantee="pol", verbs=["set_limits"], expiry=100, new_cap="x"), "KIND_VIOLATION")
    s.no(adm("grant", grantee="pol", verbs=["grant"], expiry=100, new_cap="x"), "KIND_VIOLATION")
    s.no(adm("grant", grantee="pol", verbs=["amend_goal"], expiry=100, new_cap="x"), "KIND_VIOLATION")
    # a policy cannot use any capability for verbs it lacks, even its own admit capability
    s.no(c("set_limits", "pol", "c_pol", limits={"usd_u": 10**9}), "NO_VERB")
    s.no(c("register_provider", "pol", "c_pol", provider="pa", max_charge={"usd_u": 1}, slots=1), "NO_VERB")
    s.no(c("grant", "pol", "c_pol", grantee="pol", verbs=["propose"], expiry=5, new_cap="y"), "NO_VERB")
    s.no(c("set_contract", "pol", "c_pol", claim="x", min_passes=1, family_diff=False), "NO_VERB")
    s.no(c("mark_branch", "pol", "c_pol", branch="b", floor_cap={}), "NO_VERB")
    s.no(c("resolve_freeze", "pol", "c_pol", scope="project"), "NO_VERB")


def test_capability_scoping_expiry_revocation_and_escalation():
    s = Sim()
    s.ok({"type": "create_project", "principal": ROOT, "project": "q"})
    s.no(c("propose", "pol", "c_pol", project="q", action="x", intent="x", provider="pa", branch="b", kind="work",
           inputs=[]), "CROSS_PROJECT")
    s.no(c("propose", "w1", "c_pol", action="x", intent="x", provider="pa", branch="b", kind="work", inputs=[]),
         "CAP_NOT_HELD")
    s.no(c("propose", "pol", "nope", action="x", intent="x", provider="pa", branch="b", kind="work", inputs=[]),
         "UNKNOWN_CAP")
    s.ok(adm("grant", grantee="pol", verbs=["propose"], expiry=50, new_cap="short"))
    s.ok(tick(50))
    s.no(c("propose", "pol", "short", action="x", intent="x", provider="pa", branch="b", kind="work", inputs=[]),
         "CAP_EXPIRED")
    # delegation cannot exceed the grantor: pol has no grant verb; build a sub-admin with a small envelope
    s.ok(adm("register_principal", name="boss", kind="admin"))
    s.ok(adm("grant", grantee="boss", verbs=["grant", "admit", "set_limits"], expiry=100000, new_cap="boss", envelope={"usd_u": 200}))
    s.no(c("grant", "boss", "boss", grantee="pol", verbs=["admit"], expiry=100000, new_cap="z1",
           envelope={"usd_u": 300}), "ESCALATION")
    s.no(c("grant", "boss", "boss", grantee="pol", verbs=["admit", "set_limits"], expiry=100000, new_cap="z2",
           envelope={"usd_u": 10}), "KIND_VIOLATION")
    s.no(c("grant", "boss", "boss", grantee="v1", verbs=["verify"], expiry=100000, new_cap="z3"), "ESCALATION")
    s.no(c("grant", "boss", "boss", grantee="pol", verbs=["admit"], expiry=10**6, new_cap="zz", envelope={"usd_u": 1}), "BAD_EXPIRY")
    s.ok(c("grant", "boss", "boss", grantee="pol", verbs=["admit"], expiry=100000, new_cap="z4", envelope={"usd_u": 150}))
    s.no(c("grant", "boss", "boss", grantee="pol", verbs=["admit"], expiry=100000, new_cap="z5",
           envelope={"usd_u": 100}), "ESCALATION")  # only 50 left of boss's envelope
    s.ok(adm("revoke", target="boss"))
    assert s.s["caps"]["z4"]["revoked"]  # descendants die with the parent
    s.ok(propose("a1"))
    s.no(c("admit", "pol", "z4", action="a1"), "CAP_REVOKED")


def test_admit_envelope_is_cumulative_and_not_refunded():
    s = Sim()
    s.ok(adm("register_principal", name="p2", kind="policy"))
    s.ok(adm("grant", grantee="p2", verbs=["propose", "admit"], expiry=10**6, new_cap="c_p2", envelope={"usd_u": 150}))
    for a in ("a1", "a2"):
        s.ok(propose(a, who="p2"))
    s.ok(admit("a1", who="p2"))
    s.no(admit("a2", who="p2"), "ENVELOPE_EXCEEDED")  # 100 + 100 > 150 even though the project has room
    s.ok(cancel("a1"))  # refund to the project, but the controller's envelope stays spent
    s.no(admit("a2", who="p2"), "ENVELOPE_EXCEEDED")
    s.audit()


def test_result_payload_cannot_carry_authority():
    s = Sim()
    flow(s)
    r = s.no({**report("a1"), "verbs": ["set_limits"], "grant": {"cap": "evil"}, "limits": {"usd_u": 10**9}})
    assert r.code == "UNKNOWN_FIELD"
    before = copy.deepcopy(s.s["caps"])
    s.ok(report("a1", h="{'grant':'set_limits'}"))  # the hash string is opaque data
    assert s.s["caps"] == before and s.P["limits"] == LIMITS
    s.audit()


def test_strict_schema_rejects_unknown_and_missing_fields():
    s = Sim()
    s.no({"type": "nope", "principal": ROOT}, "UNKNOWN_COMMAND")
    s.no("garbage", "UNKNOWN_COMMAND")
    s.no(propose("a1") | {"extra": 1}, "UNKNOWN_FIELD")
    m = propose("a1")
    del m["kind"]
    s.no(m, "MISSING_FIELD")
    s.no(c("propose", "pol", "c_pol", action=["x"], intent="i", provider="pa", branch="b", kind="work", inputs=[]), "BAD_FIELD")


# ------------------------------------------------------------------ K3 ledger
def test_admit_reserves_max_and_settle_refunds_difference_with_evidence():
    s = Sim()
    flow(s)
    assert s.P["reserved"] == {"usd_u": 100}
    s.ok(report("a1"))
    s.no(c("settle", "op", "c_op", action="a1", actual={"usd_u": 30}), "MISSING_FIELD")
    s.ok(settle("a1", {"usd_u": 30}))
    assert s.P["confirmed"] == {"usd_u": 30} and s.P["reserved"] == {} and s.a("a1")["status"] == "SETTLED"
    assert s.ok(settle("a1", {"usd_u": 30})) == []  # duplicate identical = no-op
    r = s.ok(settle("a1", {"usd_u": 31}))  # differing duplicate = recorded conflict, ledger untouched
    assert r[0]["e"] == "ChargeConflict" and s.P["confirmed"] == {"usd_u": 30}
    s.audit()


def test_insufficient_budget_and_duplicate_admit_never_double_reserves():
    s = Sim(limits={"usd_u": 250})
    for a in ("a1", "a2", "a3"):
        s.ok(propose(a))
    s.ok(admit("a1"))
    assert s.ok(admit("a1")) == []
    s.ok(admit("a2"))
    s.no(admit("a3"), "INSUFFICIENT")
    assert s.P["reserved"] == {"usd_u": 200}
    s.no(adm("set_limits", limits={"usd_u": 150}), "BELOW_COMMITTED")
    s.audit()


def test_bound_violation_records_full_actual_and_freezes():
    s = Sim()
    flow(s)
    s.run(report("a1"))
    r = s.ok(settle("a1", {"usd_u": 450}))
    assert [e["e"] for e in r] == ["Charged", "BoundViolation"]
    assert s.P["confirmed"] == {"usd_u": 450}  # never clipped
    assert s.P["frozen"] and s.P["providers"]["pa"]["frozen"]
    s.ok(propose("a2"))
    s.no(admit("a2"), "PROJECT_FROZEN")
    s.ok(adm("resolve_freeze", scope="project"))
    s.no(admit("a2"), "PROVIDER_FROZEN")
    s.ok(adm("resolve_freeze", scope="pa"))
    s.ok(admit("a2"))
    s.audit()


def test_over_invoice_beyond_limit_freezes_even_when_ledger_exceeds_limit():
    s = Sim(limits={"usd_u": 150})
    flow(s)
    s.run(report("a1"), settle("a1", {"usd_u": 900}))
    assert s.P["confirmed"]["usd_u"] == 900 > s.P["limits"]["usd_u"] and s.P["frozen"]
    s.no(adm("resolve_freeze", scope="project"), "STILL_OVER_LIMIT")
    s.ok(adm("set_limits", limits={"usd_u": 1000}))
    s.ok(adm("resolve_freeze", scope="project"))
    s.audit()


def test_ambiguous_moves_reserved_to_liability_and_reconcile_books_observed():
    s = Sim()
    flow(s)
    s.ok(ambiguous("a1"))
    assert s.P["reserved"] == {} and s.P["liability"] == {"usd_u": 100} and s.a("a1")["status"] == "RECONCILING"
    assert s.P["providers"]["pa"]["in_use"] == 1  # outcome unknown: slot still held
    s.ok(reconcile("a1", {"usd_u": 40}))
    assert s.P["liability"] == {} and s.P["confirmed"] == {"usd_u": 40} and s.P["providers"]["pa"]["in_use"] == 0
    assert s.ok(reconcile("a1", {"usd_u": 40})) == []
    s.audit()


def test_unbounded_provider_ambiguity_freezes_provider_until_reconciled_and_resolved():
    s = Sim()
    flow(s, "u1", provider="pu")
    s.ok(ambiguous("u1"))
    assert s.P["providers"]["pu"]["frozen"] == "UNBOUNDED_LIABILITY" and s.P["liability"] == {"usd_u": 100}
    s.ok(propose("a2", provider="pu"))
    s.no(admit("a2"), "PROVIDER_FROZEN")
    s.ok(propose("a3"))
    s.ok(admit("a3"))  # other providers keep running
    s.no(adm("resolve_freeze", scope="pu"), "UNBOUNDED_LIABILITY_OPEN")
    s.ok(reconcile("u1", {"usd_u": 7}))
    s.ok(adm("resolve_freeze", scope="pu"))
    s.ok(admit("a2"))
    s.audit()


def test_no_admission_to_unbounded_provider_without_reservation_basis():
    s = Sim(providers={"pz": (None, None, 1)})
    s.ok(propose("a1", provider="pz"))
    s.no(admit("a1"), "NO_RESERVATION_BASIS")


def test_intent_key_one_live_attempt_retries_carry_own_reservation():
    s = Sim()
    s.ok(propose("a1", intent="i"))
    s.no(propose("a2", intent="i"), "DUPLICATE_INTENT")
    assert s.ok(propose("a1", intent="i")) == []  # identical re-propose is idempotent
    s.no(propose("a1", intent="other"), "DUPLICATE_ACTION")
    s.run(admit("a1"), dispatch("a1"), ambiguous("a1"))  # timeout: a1 is RECONCILING (liability), not live
    s.run(propose("a2", intent="i"), admit("a2"))
    assert s.P["liability"] == {"usd_u": 100} and s.P["reserved"] == {"usd_u": 100}  # k retries -> k+1 bills tracked
    s.audit()


def test_cancel_before_dispatch_refunds_after_dispatch_it_does_not():
    s = Sim()
    s.run(propose("a1"), admit("a1"), cancel("a1"))
    assert s.P["reserved"] == {} and s.a("a1")["status"] == "CANCELLED"
    flow(s, "a2")
    s.ok(cancel("a2"))
    assert s.P["reserved"] == {"usd_u": 100}, "logical revocation books no refund"
    assert s.ok(cancel("a2")) == []
    s.ok(confirm_stopped("a2", {"usd_u": 100}))  # provider charged the whole request
    assert s.P["confirmed"] == {"usd_u": 100} and s.P["reserved"] == {}
    s.audit()


def test_slot_freed_only_on_physical_completion():
    s = Sim()
    flow(s, "a1", provider="pb")
    s.ok(propose("a2", provider="pb"))
    s.ok(admit("a2"))
    s.ok(cancel("a1"))
    s.no(dispatch("a2"), "SLOT_FULL")  # logical revocation does not free the slot
    s.ok(confirm_stopped("a1", {}))
    s.ok(dispatch("a2"))
    s.audit()


# ------------------------------------------------------------------ K4 fencing
def test_publish_requires_holder_generation_snapshot_and_lease():
    s = Sim()
    s.ok(bump("model", "m", {"v": 1}))
    flow(s, "a1", inputs=["model:m"])
    s.ok(bump("model", "m", {"v": 2}))  # input changed mid-flight
    r = s.ok(report("a1"))
    assert r[0]["disp"] == "STALE" and "SNAPSHOT:model:m" in r[0]["why"]
    assert s.P["progress"] == {} and s.s["published"] == {} and s.a("a1")["status"] == "RESULT_RECEIVED"
    assert s.P["providers"]["pa"]["in_use"] == 0 and not s.a("a1")["lease"]["live"]
    s.audit()


@pytest.mark.parametrize("who,gen,why", [("w2", 1, "NOT_HOLDER"), ("w1", 2, "GEN_MISMATCH")])
def test_wrong_holder_or_generation_is_stale_and_cannot_block_the_real_result(who, gen, why):
    s = Sim()
    flow(s)
    r = s.ok(report("a1", gen=gen, who=who))
    assert r[0]["disp"] == "STALE" and why in r[0]["why"] and not r[0]["phys"]
    assert s.a("a1")["status"] == "DISPATCHED" and s.P["providers"]["pa"]["in_use"] == 1
    r = s.ok(report("a1", h="real"))
    assert r[0]["disp"] == "PUBLISHED" and s.P["progress"] == {"b1": 1}


def test_expired_lease_result_is_stale_and_late_result_after_relese_cannot_publish():
    s = Sim()
    s.run(propose("a1", intent="i"), admit("a1"), dispatch("a1", ttl=5))
    s.ok(tick(5))
    s.ok(expire("a1"))
    assert s.a("a1")["status"] == "RECONCILING"
    s.run(propose("a2", intent="i"), admit("a2"), dispatch("a2", holder="w2"))
    assert s.a("a2")["lease"]["gen"] == 2
    r = s.ok(report("a1", gen=1, h="late"))  # zombie from generation 1
    assert r[0]["disp"] == "STALE" and {"SUPERSEDED", "LEASE_NOT_LIVE"} <= set(r[0]["why"])
    assert s.s["published"] == {} and s.P["progress"] == {}
    r = s.ok(report("a2", gen=2, h="good", who="w2"))
    assert r[0]["disp"] == "PUBLISHED"
    s.audit()


def test_duplicate_callback_noop_conflicting_callback_recorded_one_published_per_task_version():
    s = Sim()
    flow(s)
    assert s.ok(report("a1"))[0]["disp"] == "PUBLISHED"
    assert s.ok(report("a1")) == []
    r = s.ok(report("a1", h="different"))
    assert r[0]["e"] == "ResultConflict" and s.P["progress"] == {"b1": 1} and len(s.s["published"]) == 1
    s.audit()


def test_second_attempt_cannot_republish_same_task_version():
    s = Sim()
    s.run(propose("a1", intent="i"), admit("a1"), dispatch("a1"), report("a1"), settle("a1", {"usd_u": 1}))
    s.run(propose("a2", intent="i"), admit("a2"), dispatch("a2", holder="w2"))
    r = s.ok(report("a2", gen=2, h="other", who="w2"))
    assert r[0]["disp"] == "STALE" and "ALREADY_PUBLISHED" in r[0]["why"]
    assert len(s.s["published"]) == 1 and s.P["progress"] == {"b1": 1}


def test_dispatch_snapshot_is_taken_by_kernel_and_is_immutable():
    s = Sim()
    s.run(bump("goal", "g", {"t": "x"}), bump("claim", "c", claim("1+1=2")))
    flow(s, inputs=["goal:g", "claim:c"])
    snap = copy.deepcopy(s.a("a1")["lease"]["snap"])
    assert snap == {"goal:g": 1, "claim:c": 1}
    s.run(bump("goal", "g", {"t": "y"}))
    assert s.a("a1")["lease"]["snap"] == snap
    s.no(propose("a2", inputs=["goal:missing"]), "UNKNOWN_INPUT")


def test_versions_hash_content_and_never_mutate():
    s = Sim()
    s.ok(bump("claim", "c", claim("x", ["A"])))
    s.no(bump("claim", "c", claim("x", ["A"])), "UNCHANGED")
    s.no(bump("claim", "c", {"statement": 1.5, "assumptions": []}), "BAD_CONTENT")
    s.no(bump("claim", "c", {"statement": "x"}), "BAD_CONTENT")
    s.no(bump("goal", "g", {"x": math.nan}), "BAD_CONTENT")
    h1 = s.s["versions"]["p/claim:c"]["hash"]
    s.ok(bump("claim", "c", claim("x", ["A", "B"])))
    assert s.s["versions"]["p/claim:c"]["n"] == 2 and s.s["versions"]["p/claim:c"]["hash"] != h1
    s.no(c("bump_version", "au", "c_au", kind="goal", name="g", content={}), "NO_VERB")  # goals need amend_goal
    s.no(bump("galaxy", "g", {}), "BAD_KIND")


# ------------------------------------------------------------------ K5 acceptance
def prep_claim(s, who_author="au", text="thm"):
    s.run(bump("claim", "c", claim(text), who=who_author), contract("c", 2, True))
    s.run(propose("w", inputs=["claim:c"]), admit("w"), dispatch("w"), report("w", h="art1"))
    return "art1"


def test_promotion_needs_independent_passes_bound_to_exact_version_and_artifact():
    s = Sim()
    art = prep_claim(s)
    s.no(promote("c", 1, art), "CONTRACT_UNSATISFIED")
    s.ok(verify("c", 1, art, who="v1"))  # family F1 == author family F1: not independent
    s.ok(verify("c", 1, art, who="v3"))
    s.no(promote("c", 1, art), "CONTRACT_UNSATISFIED")
    s.ok(verify("c", 1, art, who="v2"))  # F2 qualifies, but min is 2 and only one is independent
    s.no(promote("c", 1, art), "CONTRACT_UNSATISFIED")
    s.ok(adm("set_contract", claim="c", min_passes=1, family_diff=True))
    s.no(promote("c", 1, "art-other"), "ARTIFACT_UNBOUND")
    s.no(promote("c", 2, art), "STALE_VERSION")
    s.ok(promote("c", 1, art))
    assert s.s["claims"]["p/c"]["accepted"]["passers"] == ["v2"]
    assert s.ok(promote("c", 1, art)) == []
    s.ok(bump("claim", "c", claim("thm2")))  # new version: old evidence cannot promote it
    s.no(promote("c", 2, art), "ARTIFACT_UNBOUND")
    s.no(verify("c", 1, art, who="v2"), "STALE_VERSION")
    s.audit()


def test_author_cannot_verify_own_claim_or_artifact_and_policy_cannot_set_contract():
    s = Sim()
    s.run(adm("register_principal", name="selfv", kind="verifier", family="F9"),
          adm("grant", grantee="selfv", verbs=["verify"], expiry=10**9, new_cap="c_selfv"),
          adm("set_contract", claim="c", min_passes=1, family_diff=False))
    s.ok(c("bump_version", "au", "c_au", kind="claim", name="c", content=claim("t")))
    s.run(propose("w", inputs=["claim:c"]), admit("w"), dispatch("w", holder="w1"), report("w", h="art"))
    s.ok(verify("c", 1, "art", who="selfv"))
    s.ok(promote("c", 1, "art"))  # selfv is independent of author au and artifact author w1
    s.ok(c("retract_claim", "rv", "c_rv", claim="c"))
    # a verifier that is also the artifact's author (the worker) is not independent
    s.ok(adm("register_principal", name="wv", kind="admin", family="F9"))
    assert s.s["claims"]["p/c"]["accepted"] is None
    s.no(c("set_contract", "pol", "c_pol", claim="c", min_passes=1, family_diff=False), "NO_VERB")


# ------------------------------------------------------------------ protected reserves
def test_finishing_reserve_protects_verification_and_floor_protects_exploration():
    s = Sim(limits={"usd_u": 400}, floor={"usd_u": 100})
    s.ok(adm("mark_branch", branch="x1", floor_cap={"usd_u": 100}))
    # 300 usable by ordinary work (400 - 100 floor); each work item reserves 100 + 30 verification
    s.ok(propose("w1", needs_verification={"usd_u": 30}))
    s.ok(propose("w2", needs_verification={"usd_u": 30}))
    s.ok(propose("w3", needs_verification={"usd_u": 30}))
    s.run(admit("w1"), admit("w2"))
    s.no(admit("w3"), "INSUFFICIENT")  # 2*130 + 100 floor + 130 > 400
    assert s.P["fin"] == {"usd_u": 60}
    s.ok(propose("m1", kind="management", provider="pa", branch="x1"))
    s.no(admit("m1"), "INSUFFICIENT")  # management on an exploratory branch still cannot use the floor
    s.ok(propose("e1", branch="x1"))
    s.ok(admit("e1"))  # exploratory work can
    assert s.P["reserved"] == {"usd_u": 300}
    s.audit()


def test_verification_admission_consumes_the_work_reserve():
    s = Sim(limits={"usd_u": 260}, providers={**PROVIDERS, "pv": ({"usd_u": 30}, None, 4)})
    for i in (1, 2):
        s.run(propose(f"w{i}", needs_verification={"usd_u": 30}), admit(f"w{i}"))
    s.ok(propose("w3", needs_verification={"usd_u": 30}))
    s.no(admit("w3"), "INSUFFICIENT")
    for i in (1, 2):
        s.run(dispatch(f"w{i}"), report(f"w{i}", h=f"r{i}"), settle(f"w{i}", {"usd_u": 100}))
    s.no(propose("vx", kind="verification", provider="pv", finishing_for="nope"), "BAD_FIELD")
    for i in (1, 2):
        s.ok(propose(f"v{i}", kind="verification", provider="pv", finishing_for=f"w{i}", branch="vb"))
        s.ok(admit(f"v{i}"))  # funded from the reserve although free capacity is 0
    assert s.P["fin"] == {} and s.P["reserved"] == {"usd_u": 60}
    s.ok(dispatch("v1")) and s.ok(report("v1", h="vr1")) and s.ok(settle("v1", {"usd_u": 10}))
    assert s.P["confirmed"] == {"usd_u": 210}
    s.audit()


def test_deadline_expiry_releases_reservation():
    s = Sim()
    s.run(propose("a1", deadline=10), admit("a1"))
    s.no(expire("a1"), "NOT_EXPIRED")
    s.ok(tick(10))
    s.no(dispatch("a1"), "DEADLINE_PASSED")
    s.ok(expire("a1"))
    assert s.a("a1")["status"] == "EXPIRED" and s.P["reserved"] == {}
    s.no(tick(10), "NON_MONOTONIC")
    s.no(c("tick", "pol", "c_pol", to=99), None)  # only root ticks (schema also forbids cap fields)
    s.audit()


def test_cancel_expire_of_unsent_verification_returns_reserve_to_work():
    s = Sim(limits={"usd_u": 260}, providers={**PROVIDERS, "pv": ({"usd_u": 30}, None, 4)})
    s.run(propose("w1", needs_verification={"usd_u": 30}), admit("w1"), dispatch("w1"), report("w1"),
          settle("w1", {"usd_u": 100}))
    s.run(propose("v1", kind="verification", provider="pv", finishing_for="w1", branch="vb"), admit("v1"))
    assert s.a("w1")["fin"] == {}
    s.ok(cancel("v1"))
    assert s.a("w1")["fin"] == {"usd_u": 30} and s.P["fin"] == {"usd_u": 30} and s.P["reserved"] == {}
    s.audit()


def test_replay_of_event_log_is_deterministic():
    s = Sim()
    flow(s, inputs=[])
    s.run(report("a1"), settle("a1", {"usd_u": 3}))
    s2 = Sim.__new__(Sim)
    from qmp.kernel.core import new_state
    st = new_state(ROOT)
    evs = []
    for cmd in s.log:
        r = Kernel.apply(st, cmd)
        evs += r
    assert Kernel.state_hash(st) == Kernel.state_hash(s.s)
    assert canon(st) == canon(s.s)


# ------------------------------------------------------------------ bugs found in the kernel's own development
def test_bug_finishing_reserve_stranded_when_unpublished_work_is_reconciled():
    """Found by adding the 'stranded reserve' audit rule. Trace: propose(work, needs_verification) -> admit ->
    dispatch -> timeout (ambiguous) -> reconcile. The work never published, so nothing can ever consume its
    finishing reserve, yet it used to stay pinned forever."""
    s = Sim()
    s.run(propose("w", needs_verification={"usd_u": 30}), admit("w"), dispatch("w"), ambiguous("w"))
    assert s.P["fin"] == {"usd_u": 30}  # still protected while the outcome is unknown
    s.ok(reconcile("w", {"usd_u": 10}))
    assert s.P["fin"] == {} and s.a("w")["fin"] == {} and s.a("w")["status"] == "SETTLED"
    s.audit()


def test_published_but_never_verified_work_can_release_its_reserve_only_by_authority():
    s = Sim()
    s.run(propose("w", needs_verification={"usd_u": 30}), admit("w"), dispatch("w"), report("w"), settle("w", {"usd_u": 100}))
    assert s.P["fin"] == {"usd_u": 30}
    s.no(c("release_finishing", "pol", "c_pol", action="w"), "NO_VERB")
    s.no(adm("release_finishing", action="nope"), "UNKNOWN_ACTION")
    s.ok(adm("release_finishing", action="w"))
    assert s.P["fin"] == {} and s.a("w")["fin"] == {}
    s.no(adm("release_finishing", action="w"), "NOTHING_TO_RELEASE")
    s.audit()


def test_provider_amendment_cannot_strand_running_work_or_shadow_freeze_scopes():
    s = Sim()
    s.run(propose("a1"), admit("a1"), dispatch("a1"), propose("a2", intent="b"), admit("a2"), dispatch("a2", holder="w2"))
    s.no(adm("register_provider", provider="pa", max_charge={"usd_u": 5}, slots=1), "SLOTS_BELOW_IN_USE")
    s.ok(adm("register_provider", provider="pa", max_charge={"usd_u": 5}, slots=2))  # raising/lowering the bound is allowed
    assert s.a("a1")["reserved"] == {"usd_u": 100}, "in-flight reservations keep the contract they were admitted under"
    s.no(adm("register_provider", provider="project", max_charge={"usd_u": 5}, slots=1), "BAD_FIELD")
    s.audit()


def test_candidate_report_spam_is_bounded():
    s = Sim()
    s.run(propose("a1"), admit("a1"), dispatch("a1"))
    s.ok(report("a1", h="legit"))
    for i in range(40):  # a non-holder with a report capability sprays results at a finished lease
        s.do(report("a1", gen=100 + i, h=f"spam{i}", who="w2"))
    assert len(s.a("a1")["reports"]) == 32
    s.no(report("a1", gen=999, h="more", who="w2"), "FLOOD")
    for i in range(40):  # ...and conflicting variants of an already-recorded callback
        s.do(report("a1", gen=100, h=f"variant{i}", who="w2"))
    assert len(s.a("a1")["conflicts"]) == 32
    s.no(report("a1", gen=100, h="one-more", who="w2"), "FLOOD")
    s.audit()


def test_bug_verification_admitted_for_unpublished_work_stranded_its_reserve_on_cancel():
    """Found by the 100k campaign (seed 34464, 4 hits in 100,000 sequences), minimised to this trace. A late/stale
    result left the work unpublished but 'finished'; a verification for it was admitted (consuming the work's
    finishing reserve), the work settled, and cancelling the unsent verification refunded the consumed reserve
    into a work item that could never use it."""
    s = Sim(providers={**PROVIDERS, "pv": ({"usd_u": 30}, None, 4)})
    s.run(bump("model", "m", {"v": 0}),
          propose("a0", inputs=["model:m"], needs_verification={"usd_u": 30}, deadline=10),
          admit("a0"), dispatch("a0", holder="w2", ttl=50), tick(51))
    r = s.ok(report("a0", h="zombie", who="w2"))
    assert r[0]["disp"] == "STALE" and "LEASE_EXPIRED" in r[0]["why"] and s.a("a0")["status"] == "RESULT_RECEIVED"
    s.ok(propose("v", kind="verification", provider="pv", finishing_for="a0", branch="vb"))
    s.no(admit("v"), "WORK_NOT_FINISHED")  # there is no artifact to verify, so the reserve is not consumable
    s.ok(settle("a0", {"usd_u": 60}))
    assert s.P["fin"] == {} and s.a("a0")["fin"] == {}  # released at settle because nothing was published
    s.ok(cancel("v"))
    assert s.P["fin"] == {}
    s.audit()
