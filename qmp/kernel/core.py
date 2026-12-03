"""Q-MP kernel core (contract K1-K5): a pure, deterministic, event-sourced state machine.

handle(state, command) -> [events] | Rejection   never mutates `state`; [] means an idempotent no-op
fold(state, event)     -> state                   applies one event in place and decides nothing
All amounts are exact int micro-units; time is the state's logical clock (advanced only by `tick`).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

UNITS = frozenset(("usd_u", "tokens", "gpu_ms", "wall_ms"))
MAXAMT = 1 << 62
FOREVER = 1 << 62
VERBS = frozenset("propose admit dispatch report verify accept retract amend_goal set_limits grant".split())
KIND_VERBS = {  # a principal kind can never hold a verb outside its row (policies: propose/admit only)
    "admin": VERBS, "policy": frozenset(("propose", "admit")), "operator": frozenset(("dispatch",)),
    "worker": frozenset(("report",)), "verifier": frozenset(("verify",)), "reviewer": frozenset(("accept", "retract")),
}
ACTION_KINDS = ("work", "verification", "management")
OBJ_KINDS = ("claim", "premise", "goal", "procedure", "model")
OBJ_VERB = {"claim": "propose", "premise": "propose", "goal": "amend_goal", "procedure": "amend_goal", "model": "amend_goal"}
LIVE = ("PROPOSED", "ADMITTED", "DISPATCHED", "RESULT_RECEIVED")  # statuses that occupy an intent
SPEC = ("intent", "provider", "branch", "kind", "inputs", "assumption", "deadline", "needs_ver", "fin_for")
MAX_NOISE = 32  # per action: candidate reports, and recorded conflicts


@dataclass(frozen=True)
class Rejection:
    code: str
    detail: str = ""


class Reject(Exception):
    def __init__(self, code, detail=""):
        self.code, self.detail = code, detail


def canon(o) -> str:
    return json.dumps(o, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(x: str) -> str:
    return hashlib.sha256(x.encode()).hexdigest()


def _need(ok, code, detail=""):
    if not ok:
        raise Reject(code, str(detail))


# ---------------------------------------------------------------- vectors and field validation
def vadd(a, b, k=1):
    r = dict(a)
    for u, x in b.items():
        n = r.get(u, 0) + k * x
        if n:
            r[u] = n
        else:
            r.pop(u, None)
    return r


def vle(a, b):
    return all(x <= b.get(u, 0) for u, x in a.items())


def _vec(v, name="amount"):
    _need(isinstance(v, dict), "BAD_AMOUNT", name)
    for u, x in v.items():
        _need(isinstance(u, str) and u in UNITS, "UNKNOWN_UNIT", u)
        _need(type(x) is int and 0 <= x <= MAXAMT, "BAD_AMOUNT", f"{name}.{u}")  # no float/NaN/inf/bool/negative
    return {u: v[u] for u in sorted(v) if v[u]}


def _str(c, k, opt=False):
    v = c.get(k)
    if v is None and opt:
        return None
    _need(isinstance(v, str) and 0 < len(v) <= 128, "BAD_FIELD", k)
    return v


def _int(c, k, lo=0, opt=False):
    v = c.get(k)
    if v is None and opt:
        return None
    _need(type(v) is int and lo <= v <= FOREVER, "BAD_FIELD", k)
    return v


def _plain(x, depth=0):  # content for versioned objects: JSON without floats
    _need(depth < 8, "BAD_CONTENT")
    if isinstance(x, dict):
        for k, v in x.items():
            _need(isinstance(k, str), "BAD_CONTENT")
            _plain(v, depth + 1)
    elif isinstance(x, list):
        for v in x:
            _plain(v, depth + 1)
    else:
        _need(x is None or type(x) in (str, int, bool), "BAD_CONTENT")


# ---------------------------------------------------------------- state
def new_state(root="root"):
    return {"root": root, "clock": 0, "principals": {root: {"kind": "admin", "family": ""}}, "caps": {},
            "projects": {}, "actions": {}, "intents": {}, "versions": {}, "artifacts": {}, "published": {},
            "claims": {}}


def _proj(s, c):
    pj = _str(c, "project")
    _need(pj in s["projects"], "UNKNOWN_PROJECT", pj)
    return s["projects"][pj]


def _act(s, c, key="action"):
    a = s["actions"].get(_str(c, key))
    _need(a is not None, "UNKNOWN_ACTION", c.get(key))
    _need(a["project"] == c["project"], "CROSS_PROJECT", c.get(key))
    return a


def _held(P):
    r = {}
    for k in ("confirmed", "reserved", "liability", "fin"):
        r = vadd(r, P[k])
    return r


def _floor_rem(P, branch=None, add=None):
    """Exploration floor not yet used by exploratory work; `add` hypothetically extra spend on `branch`."""
    rem = {}
    for u, e in P["floor"].items():
        used = 0
        for b, br in P["branches"].items():
            sp = P["spend"].get(b, {}).get(u, 0) + (add.get(u, 0) if add and b == branch else 0)
            used += min(sp, br["cap"].get(u, 0))
        if e - used > 0:
            rem[u] = e - used
    return rem


def protected_uncommitted(P):
    return vadd(P["fin"], _floor_rem(P))


def load(P):
    """confirmed + reserved + liability + protected_uncommitted (the left side of the K3 inequality)."""
    return vadd(_held(P), _floor_rem(P))


# ---------------------------------------------------------------- command registry and authorisation
H = {}


def command(name, req="", opt="", verb=None, root=False):
    def deco(fn):
        keys = set(req.split()) | {"type", "principal"} | ({"cap", "project"} if verb else set())
        H[name] = (fn, frozenset(keys), frozenset(opt.split()), verb, root)
        return fn
    return deco


def _auth(s, c, verb):
    pr = _str(c, "principal")
    _need(pr in s["principals"], "UNKNOWN_PRINCIPAL", pr)
    cap = s["caps"].get(_str(c, "cap"))
    _need(cap is not None, "UNKNOWN_CAP", c["cap"])
    _need(cap["principal"] == pr, "CAP_NOT_HELD", c["cap"])
    _need(cap["project"] == _str(c, "project"), "CROSS_PROJECT", c["project"])
    _need(not cap["revoked"], "CAP_REVOKED", c["cap"])
    _need(s["clock"] < cap["expiry"], "CAP_EXPIRED", c["cap"])
    _need(verb in cap["verbs"] and verb in KIND_VERBS[s["principals"][pr]["kind"]], "NO_VERB", verb)
    return cap


def handle(s, c):
    try:
        _need(isinstance(c, dict) and isinstance(c.get("type"), str) and c["type"] in H, "UNKNOWN_COMMAND")
        fn, req, opt, verb, root = H[c["type"]]
        keys = set(c)
        _need(req <= keys, "MISSING_FIELD", sorted(req - keys))
        _need(keys <= req | opt, "UNKNOWN_FIELD", sorted(keys - req - opt))  # no smuggled payload fields
        if root:
            _need(_str(c, "principal") == s["root"], "NOT_ROOT")
        evs = fn(s, c, _auth(s, c, verb(c) if callable(verb) else verb) if verb else None) or []
        by = [c["principal"], c.get("cap")]
        for e in evs:
            e["by"] = by  # every privileged transition records the capability used
        return evs
    except Reject as r:
        return Rejection(r.code, r.detail)


# ---------------------------------------------------------------- K1 authority
@command("create_project", req="project", root=True)
def _create_project(s, c, cap):
    pj = _str(c, "project")
    _need("/" not in pj and pj not in s["projects"], "EXISTS", pj)
    return [{"e": "ProjectCreated", "project": pj, "cap": f"root@{pj}"}]


@command("tick", req="to", root=True)
def _tick(s, c, cap):
    _need(_int(c, "to") > s["clock"], "NON_MONOTONIC", c["to"])
    return [{"e": "Ticked", "to": c["to"]}]


@command("register_principal", req="name kind", opt="family", verb="grant")
def _register_principal(s, c, cap):
    _proj(s, c)
    name, kind, fam = _str(c, "name"), c["kind"], c.get("family", "")
    _need(kind in KIND_VERBS and isinstance(fam, str) and len(fam) <= 64, "BAD_FIELD", "kind/family")
    if name in s["principals"]:
        _need(s["principals"][name] == {"kind": kind, "family": fam}, "EXISTS", name)
        return []
    return [{"e": "PrincipalRegistered", "name": name, "kind": kind, "family": fam}]


@command("grant", req="grantee verbs expiry new_cap", opt="envelope", verb="grant")
def _grant(s, c, cap):
    _proj(s, c)
    g = s["principals"].get(_str(c, "grantee"))
    _need(g is not None, "UNKNOWN_PRINCIPAL", c["grantee"])
    verbs = c["verbs"]
    _need(isinstance(verbs, list) and verbs and all(isinstance(v, str) for v in verbs) and set(verbs) <= VERBS,
          "BAD_FIELD", "verbs")
    vs = sorted(set(verbs))
    _need(set(vs) <= set(cap["verbs"]), "ESCALATION", "verbs exceed grantor")
    _need(set(vs) <= KIND_VERBS[g["kind"]], "KIND_VIOLATION", f"{g['kind']} cannot hold {sorted(set(vs) - KIND_VERBS[g['kind']])}")
    exp = _int(c, "expiry")
    _need(s["clock"] < exp <= cap["expiry"], "BAD_EXPIRY")
    _need(_str(c, "new_cap") not in s["caps"], "EXISTS", c["new_cap"])
    env = None
    if "admit" in vs:
        _need(c.get("envelope") is not None, "ENVELOPE_REQUIRED")
    if c.get("envelope") is not None:
        env = _vec(c["envelope"], "envelope")
        if cap["envelope"] is not None:  # delegation consumes the grantor's own envelope
            _need(vle(env, vadd(cap["envelope"], cap["used"], -1)), "ESCALATION", "envelope exceeds grantor remainder")
    return [{"e": "CapGranted", "cap": c["new_cap"], "principal": c["grantee"], "project": c["project"],
             "verbs": vs, "envelope": env, "expiry": exp, "parent": c["cap"]}]


@command("revoke", req="target", verb="grant")
def _revoke(s, c, cap):
    pj = _proj(s, c)["id"]
    t = s["caps"].get(_str(c, "target"))
    _need(t is not None and t["project"] == pj, "UNKNOWN_CAP", c["target"])
    kill, todo = [], [c["target"]]
    while todo:  # descendants die with their parent
        x = todo.pop()
        if not s["caps"][x]["revoked"]:
            kill.append(x)
        todo += [k for k, v in sorted(s["caps"].items()) if v["parent"] == x]
    return [{"e": "CapRevoked", "caps": sorted(set(kill))}] if kill else []


# ---------------------------------------------------------------- K3 configuration
@command("set_limits", req="limits", opt="floor", verb="set_limits")
def _set_limits(s, c, cap):
    P = _proj(s, c)
    lim, floor = _vec(c["limits"], "limits"), _vec(c.get("floor", {}), "floor")
    _need(vle(floor, lim), "BAD_FLOOR", "floor above limit")
    probe = dict(P, floor=floor)
    _need(vle(load(probe), lim), "BELOW_COMMITTED", "new limits below committed load")
    return [{"e": "LimitsSet", "project": P["id"], "limits": lim, "floor": floor}]


@command("register_provider", req="provider max_charge slots", opt="assumed", verb="set_limits")
def _register_provider(s, c, cap):
    P = _proj(s, c)
    mc = None if c["max_charge"] is None else _vec(c["max_charge"], "max_charge")
    asm = None if c.get("assumed") is None else _vec(c["assumed"], "assumed")
    _need(type(c["slots"]) is int and 1 <= c["slots"] <= 1024, "BAD_FIELD", "slots")
    name = _str(c, "provider")
    _need(name != "project", "BAD_FIELD", "'project' is a reserved freeze scope")
    old = P["providers"].get(name)
    _need(old is None or c["slots"] >= old["in_use"], "SLOTS_BELOW_IN_USE", name)  # running work keeps its slots
    return [{"e": "ProviderRegistered", "project": P["id"], "provider": name, "max": mc,
             "assumed": asm, "slots": c["slots"]}]


@command("mark_branch", req="branch floor_cap", verb="set_limits")
def _mark_branch(s, c, cap):  # only an authorised principal can make a branch exploratory
    P = _proj(s, c)
    b, fc = _str(c, "branch"), _vec(c["floor_cap"], "floor_cap")
    if b in P["branches"]:
        _need(P["branches"][b]["cap"] == fc, "EXISTS", b)
        return []
    return [{"e": "BranchMarked", "project": P["id"], "branch": b, "cap": fc}]


@command("resolve_freeze", req="scope", verb="set_limits")
def _resolve_freeze(s, c, cap):
    P, sc = _proj(s, c), _str(c, "scope")
    if sc == "project":
        _need(P["frozen"], "NOT_FROZEN")
        _need(vle(load(P), P["limits"]), "STILL_OVER_LIMIT")
    else:
        pv = P["providers"].get(sc)
        _need(pv is not None and pv["frozen"], "NOT_FROZEN", sc)
        _need(pv["unb_open"] == 0, "UNBOUNDED_LIABILITY_OPEN", sc)
    return [{"e": "FreezeResolved", "project": P["id"], "scope": sc}]


# ---------------------------------------------------------------- actions: propose / admit
@command("propose", req="action intent provider branch kind inputs",
         opt="assumption deadline needs_verification finishing_for", verb="propose")
def _propose(s, c, cap):
    P = _proj(s, c)
    aid, kind = _str(c, "action"), c["kind"]
    _need(kind in ACTION_KINDS, "BAD_KIND", kind)
    inp = c["inputs"]
    _need(isinstance(inp, list) and len(inp) <= 32 and all(isinstance(i, str) for i in inp), "BAD_FIELD", "inputs")
    for i in inp:
        _need(f"{P['id']}/{i}" in s["versions"], "UNKNOWN_INPUT", i)
    nv = _vec(c.get("needs_verification", {}), "needs_verification")
    _need(not nv or kind == "work", "BAD_FIELD", "only work needs verification")
    ff = _str(c, "finishing_for", opt=True)
    if ff is not None:
        w = s["actions"].get(ff)
        _need(kind == "verification" and w is not None and w["project"] == P["id"] and w["kind"] == "work",
              "BAD_FIELD", "finishing_for")
    spec = {"intent": _str(c, "intent"), "provider": _str(c, "provider"), "branch": _str(c, "branch"), "kind": kind,
            "inputs": list(inp), "assumption": _str(c, "assumption", opt=True),
            "deadline": _int(c, "deadline", opt=True), "needs_ver": nv, "fin_for": ff}
    _need(spec["provider"] in P["providers"], "UNKNOWN_PROVIDER", spec["provider"])
    if aid in s["actions"]:
        a = s["actions"][aid]
        _need(a["project"] == P["id"] and {k: a[k] for k in SPEC} == spec, "DUPLICATE_ACTION", aid)
        return []
    ik = f"{P['id']}/{spec['intent']}"
    for x in s["intents"].get(ik, {"attempts": []})["attempts"]:
        _need(s["actions"][x]["status"] not in LIVE, "DUPLICATE_INTENT", f"{spec['intent']} live as {x}")
    return [{"e": "Proposed", "action": aid, "project": P["id"], "ikey": ik, "spec": spec}]


@command("reject", req="action", verb="admit")
def _reject(s, c, cap):
    a = _act(s, c)
    if a["status"] == "REJECTED":
        return []
    _need(a["status"] == "PROPOSED", "BAD_STATE", a["status"])
    return [{"e": "Rejected", "action": a["id"]}]


@command("admit", req="action", verb="admit")
def _admit(s, c, cap):
    """Atomic check-and-reserve: max charge + finishing reserve, within the envelope and the protected floors."""
    P, a = _proj(s, c), _act(s, c)
    if a["status"] == "ADMITTED":
        return []  # duplicate admit never double-reserves
    _need(a["status"] == "PROPOSED", "BAD_STATE", a["status"])
    pv = P["providers"][a["provider"]]
    _need(not P["frozen"], "PROJECT_FROZEN", P["frozen"])
    _need(not pv["frozen"], "PROVIDER_FROZEN", pv["frozen"])
    _need(a["deadline"] is None or s["clock"] < a["deadline"], "DEADLINE_PASSED")
    basis = pv["max"] if pv["max"] is not None else pv["assumed"]
    _need(basis is not None, "NO_RESERVATION_BASIS", "unbounded provider without assumed charge")
    fin, consume = a["needs_ver"], {}
    if a["fin_for"]:  # verification of finished work draws on that work's finishing reserve
        w = s["actions"][a["fin_for"]]
        _need(w["published"] and w["status"] in ("RESULT_RECEIVED", "SETTLED", "COMPLETED"), "WORK_NOT_FINISHED", w["status"])  # an artifact must exist
        consume = {u: m for u, x in basis.items() if (m := min(x, w["fin"].get(u, 0)))}
    want = vadd(basis, fin)
    for u in want:
        _need(u in P["limits"], "UNKNOWN_UNIT", u)
    draw = vadd(want, consume, -1)
    if cap["envelope"] is not None:
        _need(vle(draw, vadd(cap["envelope"], cap["used"], -1)), "ENVELOPE_EXCEEDED")
    elig = a["kind"] == "work" and a["branch"] in P["branches"]  # management/verification never use the floor
    total = vadd(vadd(_held(P), draw), _floor_rem(P, a["branch"] if elig else None, basis if elig else None))
    _need(vle(total, P["limits"]), "INSUFFICIENT", "ledger inequality would break")
    return [{"e": "Admitted", "action": a["id"], "cap": c["cap"], "reserved": basis, "fin": fin, "consume": consume,
             "draw": draw, "unb": pv["max"] is None}]


# ---------------------------------------------------------------- K4 execution, leases, fencing
@command("dispatch", req="action holder ttl", verb="dispatch")
def _dispatch(s, c, cap):
    P, a = _proj(s, c), _act(s, c)
    _need(a["status"] == "ADMITTED", "BAD_STATE", a["status"])
    _need(a["deadline"] is None or s["clock"] < a["deadline"], "DEADLINE_PASSED")
    hp = s["principals"].get(_str(c, "holder"))
    _need(hp is not None and "report" in KIND_VERBS[hp["kind"]], "BAD_HOLDER", c["holder"])
    ttl = _int(c, "ttl", lo=1)
    pv = P["providers"][a["provider"]]
    _need(pv["in_use"] < pv["slots"], "SLOT_FULL", a["provider"])
    snap = {i: s["versions"][f"{P['id']}/{i}"]["n"] for i in a["inputs"]}
    gen = s["intents"][a["ikey"]]["gen"] + 1  # fencing generation is per intent
    return [{"e": "Dispatched", "action": a["id"], "gen": gen, "holder": c["holder"], "expiry": s["clock"] + ttl,
             "snap": snap, "cap": c["cap"], "admit_cap": a["admit_cap"]}]


@command("report_result", req="action generation result_hash", verb="report")
def _report(s, c, cap):
    P, a = _proj(s, c), _act(s, c)
    gen, h, L, pr = _int(c, "generation"), _str(c, "result_hash"), a["lease"], c["principal"]
    _need(L is not None, "NO_LEASE", a["status"])
    rk = f"{pr}|{gen}"
    if rk in a["reports"]:  # duplicate callback: identical = no-op, differing = recorded conflict
        if a["reports"][rk]["hash"] == h or {"rk": rk, "hash": h} in a["conflicts"]:
            return []
        _need(len(a["conflicts"]) < MAX_NOISE, "FLOOD", a["id"])
        return [{"e": "ResultConflict", "action": a["id"], "rk": rk, "hash": h}]
    _need(len(a["reports"]) < MAX_NOISE, "FLOOD", a["id"])  # candidate results from non-holders cannot grow the log forever
    why = []
    if gen != L["gen"]:
        why.append("GEN_MISMATCH")
    if L["gen"] != s["intents"][a["ikey"]]["gen"]:
        why.append("SUPERSEDED")
    if not L["live"] or a["status"] != "DISPATCHED":
        why.append("LEASE_NOT_LIVE")
    if s["clock"] >= L["expiry"]:
        why.append("LEASE_EXPIRED")
    if pr != L["holder"]:
        why.append("NOT_HOLDER")
    for obj, n in sorted(L["snap"].items()):
        if s["versions"][f"{P['id']}/{obj}"]["n"] != n:
            why.append(f"SNAPSHOT:{obj}")
    pk = f"{a['ikey']}#{sha(canon(L['snap']))[:16]}"
    if pk in s["published"]:
        why.append("ALREADY_PUBLISHED")
    return [{"e": "ResultReceived", "action": a["id"], "rk": rk, "hash": h, "pk": pk,
             "disp": "STALE" if why else "PUBLISHED", "why": why, "phys": pr == L["holder"] and gen == L["gen"]}]


def _charge(s, a, actual, bucket, status, evidence, release_own_fin=False):
    bound = a[bucket]
    evs = [{"e": "Charged", "action": a["id"], "bucket": bucket, "release": bound, "actual": actual,
            "status": status, "evidence": evidence}]
    excess = {u: x - bound.get(u, 0) for u, x in actual.items() if x > bound.get(u, 0)}
    if excess:  # never clipped: the full actual is in `Charged`; the violation freezes admissions
        evs.append({"e": "BoundViolation", "action": a["id"], "provider": a["provider"], "excess": excess})
    if a["fin_for"] and s["actions"][a["fin_for"]]["fin"]:
        evs.append({"e": "FinReleased", "work": a["fin_for"], "vec": s["actions"][a["fin_for"]]["fin"]})
    if release_own_fin and a["fin"]:
        evs.append({"e": "FinReleased", "work": a["id"], "vec": a["fin"]})
    return evs


def _ledger_cmd(name, status_from, bucket, status_to, field):
    def fn(s, c, cap):
        _proj(s, c)
        a = _act(s, c)
        actual, ev = _vec(c[field], field), _str(c, "evidence")
        if a["settled"]:
            if a["confirmed"] == actual or {"claimed": actual} in a["conflicts"]:
                return []  # duplicate settlement of the same attempt
            _need(len(a["conflicts"]) < MAX_NOISE, "FLOOD", a["id"])
            return [{"e": "ChargeConflict", "action": a["id"], "claimed": actual}]
        _need(a["status"] == status_from, "BAD_STATE", a["status"])
        if name == "confirm_stopped":
            _need(a["cancel"], "BAD_STATE", "cancel not requested")
        own = status_to == "CANCELLED" or (name != "confirm_stopped" and a["kind"] == "work" and not a["published"])
        return _charge(s, a, actual, bucket, status_to, ev, release_own_fin=own)
    return fn


for _n, _sf, _b, _st, _f in (("settle", "RESULT_RECEIVED", "reserved", "SETTLED", "actual"),
                             ("reconcile", "RECONCILING", "liab", "SETTLED", "observed"),
                             ("confirm_stopped", "DISPATCHED", "reserved", "CANCELLED", "charged")):
    command(_n, req=f"action {_f} evidence", verb="dispatch")(_ledger_cmd(_n, _sf, _b, _st, _f))


def _ambiguous(a, reason):
    return {"e": "Ambiguous", "action": a["id"], "moved": a["reserved"], "unb": a["unb"], "reason": reason}


@command("mark_ambiguous", req="action reason", verb="dispatch")
def _mark_ambiguous(s, c, cap):
    _proj(s, c)
    a = _act(s, c)
    if a["status"] == "RECONCILING":
        return []
    _need(a["status"] in ("DISPATCHED", "RESULT_RECEIVED"), "BAD_STATE", a["status"])
    return [_ambiguous(a, _str(c, "reason"))]


@command("cancel", req="action reason", verb="dispatch")
def _cancel(s, c, cap):
    """Logical revocation. Undispatched work refunds in full (provably never sent); dispatched work keeps its
    reservation and its slot until physical completion is confirmed with evidence."""
    _proj(s, c)
    a = _act(s, c)
    _str(c, "reason")
    if a["status"] in ("CANCELLED",) or (a["status"] == "DISPATCHED" and a["cancel"]):
        return []
    if a["status"] in ("PROPOSED", "ADMITTED"):
        return [{"e": "Closed", "action": a["id"], "status": "CANCELLED", "released": a["reserved"], "fin": a["fin"],
                 "refin": a["from_fin"]}]
    _need(a["status"] == "DISPATCHED", "BAD_STATE", a["status"])
    return [{"e": "CancelRequested", "action": a["id"]}]


@command("expire_lease", req="action", verb="dispatch")
def _expire(s, c, cap):
    _proj(s, c)
    a = _act(s, c)
    if a["status"] == "EXPIRED":
        return []
    if a["status"] in ("PROPOSED", "ADMITTED"):
        _need(a["deadline"] is not None and s["clock"] >= a["deadline"], "NOT_EXPIRED")
        return [{"e": "Closed", "action": a["id"], "status": "EXPIRED", "released": a["reserved"], "fin": a["fin"],
                 "refin": a["from_fin"]}]
    _need(a["status"] == "DISPATCHED", "BAD_STATE", a["status"])
    _need(s["clock"] >= a["lease"]["expiry"], "NOT_EXPIRED")
    return [_ambiguous(a, "lease_expired")]


@command("release_finishing", req="action", verb="set_limits")
def _release_finishing(s, c, cap):  # an authorised principal abandons the protection of an artifact nobody will verify
    _proj(s, c)
    a = _act(s, c)
    _need(a["fin"] and a["status"] in ("RESULT_RECEIVED", "SETTLED", "COMPLETED", "RECONCILING"), "NOTHING_TO_RELEASE", a["status"])
    return [{"e": "FinReleased", "work": a["id"], "vec": a["fin"]}]


@command("complete", req="action", verb="dispatch")
def _complete(s, c, cap):
    _proj(s, c)
    a = _act(s, c)
    if a["status"] == "COMPLETED":
        return []
    _need(a["status"] == "SETTLED", "BAD_STATE", a["status"])
    return [{"e": "Completed", "action": a["id"]}]


@command("recover_ambiguous", root=True)
def _recover(s, c, cap):  # crash recovery: DISPATCHED with unknown outcome -> RECONCILING with liability
    return [_ambiguous(a, "crash_recovery") for _, a in sorted(s["actions"].items()) if a["status"] == "DISPATCHED"]


# ---------------------------------------------------------------- K2 versions, K5 acceptance
def _bump_verb(c):
    _need(c.get("kind") in OBJ_KINDS, "BAD_KIND", c.get("kind"))
    return OBJ_VERB[c["kind"]]


@command("bump_version", req="kind name content", verb=_bump_verb)
def _bump(s, c, cap):
    P = _proj(s, c)
    name = _str(c, "name")
    _plain(c["content"])
    if c["kind"] == "claim":
        ct = c["content"]
        _need(isinstance(ct, dict) and set(ct) == {"statement", "assumptions"} and isinstance(ct["statement"], str)
              and isinstance(ct["assumptions"], list) and all(isinstance(x, str) for x in ct["assumptions"]),
              "BAD_CONTENT", "claim = statement + assumptions")
    h = sha(canon(c["content"]))
    cur = s["versions"].get(f"{P['id']}/{c['kind']}:{name}")
    _need(cur is None or cur["hash"] != h, "UNCHANGED", name)
    return [{"e": "VersionBumped", "key": f"{P['id']}/{c['kind']}:{name}", "n": 1 if cur is None else cur["n"] + 1,
             "hash": h, "author": c["principal"]}]


@command("set_contract", req="claim min_passes family_diff", verb="amend_goal")
def _set_contract(s, c, cap):
    P = _proj(s, c)
    _need(type(c["family_diff"]) is bool, "BAD_FIELD", "family_diff")
    return [{"e": "ContractSet", "claim": f"{P['id']}/{_str(c, 'claim')}", "min": _int(c, "min_passes", lo=1),
             "fam": c["family_diff"]}]


@command("record_verification", req="claim claim_version artifact verdict", verb="verify")
def _verify(s, c, cap):
    P = _proj(s, c)
    cl, ver, art = _str(c, "claim"), _int(c, "claim_version", lo=1), _str(c, "artifact")
    _need(c["verdict"] in ("pass", "fail"), "BAD_FIELD", "verdict")
    v = s["versions"].get(f"{P['id']}/claim:{cl}")
    _need(v is not None and v["n"] == ver, "STALE_VERSION", cl)
    A = s["artifacts"].get(art)
    _need(A is not None and A["project"] == P["id"] and A["snap"].get(f"claim:{cl}") == ver, "ARTIFACT_UNBOUND", art)
    rec = {"verifier": c["principal"], "family": s["principals"][c["principal"]]["family"], "version": ver,
           "artifact": art, "verdict": c["verdict"]}
    if rec in s["claims"].get(f"{P['id']}/{cl}", {"records": []})["records"]:
        return []
    return [{"e": "Verified", "claim": f"{P['id']}/{cl}", "rec": rec}]


def passers(s, pj, claim, ver, art):
    """Verifiers whose records satisfy independence for this exact claim version + artifact."""
    ck = f"{pj}/{claim}"
    v = s["versions"].get(f"{pj}/claim:{claim}")
    _need(v is not None and v["n"] == ver, "STALE_VERSION", claim)
    cl = s["claims"].get(ck)
    _need(cl is not None and cl["contract"] is not None, "NO_CONTRACT", claim)
    A = s["artifacts"].get(art)
    _need(A is not None and A["snap"].get(f"claim:{claim}") == ver, "ARTIFACT_UNBOUND", art)
    authors = {v["author"], A["author"]}
    fams = {s["principals"][x]["family"] for x in authors}
    ok = {r["verifier"] for r in cl["records"]
          if r["verdict"] == "pass" and r["version"] == ver and r["artifact"] == art and r["verifier"] not in authors
          and (not cl["contract"]["fam"] or (r["family"] and r["family"] not in fams))}
    return sorted(ok), cl["contract"]


@command("promote_claim", req="claim version artifact", verb="accept")
def _promote(s, c, cap):
    P = _proj(s, c)
    cl, ver, art = _str(c, "claim"), _int(c, "version", lo=1), _str(c, "artifact")
    ok, ct = passers(s, P["id"], cl, ver, art)
    _need(len(ok) >= ct["min"], "CONTRACT_UNSATISFIED", f"{len(ok)}/{ct['min']} independent passes")
    acc = s["claims"][f"{P['id']}/{cl}"]["accepted"]
    if acc and acc["version"] == ver and acc["artifact"] == art:
        return []
    return [{"e": "Promoted", "claim": f"{P['id']}/{cl}", "version": ver, "artifact": art, "passers": ok}]


@command("retract_claim", req="claim", verb="retract")
def _retract(s, c, cap):
    P = _proj(s, c)
    key = f"{P['id']}/{_str(c, 'claim')}"
    _need(s["claims"].get(key, {}).get("accepted") is not None, "NOT_ACCEPTED", c["claim"])
    return [{"e": "Retracted", "claim": key}]


# ---------------------------------------------------------------- fold: events decide nothing
F = {}


def _ev(fn):
    F[fn.__name__[2:]] = fn
    return fn


def _spend(s, a, vec, k=1):
    P = s["projects"][a["project"]]
    if a["kind"] == "work":
        P["spend"][a["branch"]] = vadd(P["spend"].get(a["branch"], {}), vec, k)
    if a["assumption"]:
        P["expo"][a["assumption"]] = vadd(P["expo"].get(a["assumption"], {}), vec, k)


def _free_slot(s, a):
    if a["slot"]:
        a["slot"] = False
        s["projects"][a["project"]]["providers"][a["provider"]]["in_use"] -= 1


@_ev
def f_ProjectCreated(s, e):
    s["projects"][e["project"]] = {
        "id": e["project"], "limits": {}, "floor": {}, "confirmed": {}, "reserved": {}, "liability": {}, "fin": {},
        "frozen": None, "providers": {}, "branches": {}, "spend": {}, "expo": {}, "progress": {}, "violations": []}
    s["caps"][e["cap"]] = {"principal": s["root"], "project": e["project"], "verbs": sorted(VERBS), "envelope": None,
                           "used": {}, "expiry": FOREVER, "parent": None, "revoked": False}


@_ev
def f_Ticked(s, e):
    s["clock"] = e["to"]


@_ev
def f_PrincipalRegistered(s, e):
    s["principals"][e["name"]] = {"kind": e["kind"], "family": e["family"]}


@_ev
def f_CapGranted(s, e):
    s["caps"][e["cap"]] = {"principal": e["principal"], "project": e["project"], "verbs": e["verbs"],
                           "envelope": e["envelope"], "used": {}, "expiry": e["expiry"], "parent": e["parent"],
                           "revoked": False}
    par = s["caps"][e["parent"]]
    if par["envelope"] is not None and e["envelope"]:
        par["used"] = vadd(par["used"], e["envelope"])


@_ev
def f_CapRevoked(s, e):
    for k in e["caps"]:
        s["caps"][k]["revoked"] = True


@_ev
def f_LimitsSet(s, e):
    P = s["projects"][e["project"]]
    P["limits"], P["floor"] = e["limits"], e["floor"]


@_ev
def f_ProviderRegistered(s, e):
    pv = s["projects"][e["project"]]["providers"].setdefault(
        e["provider"], {"in_use": 0, "frozen": None, "unb_open": 0})
    pv.update(max=e["max"], assumed=e["assumed"], slots=e["slots"])


@_ev
def f_BranchMarked(s, e):
    s["projects"][e["project"]]["branches"][e["branch"]] = {"cap": e["cap"]}


@_ev
def f_FreezeResolved(s, e):
    P = s["projects"][e["project"]]
    if e["scope"] == "project":
        P["frozen"] = None
    else:
        P["providers"][e["scope"]]["frozen"] = None


@_ev
def f_Proposed(s, e):
    sp = e["spec"]
    s["actions"][e["action"]] = dict(
        sp, id=e["action"], project=e["project"], ikey=e["ikey"], status="PROPOSED", reserved={}, liab={},
        confirmed={}, fin={}, unb=False, lease=None, cancel=False, reports={}, published=False, slot=False,
        conflicts=[], admit_cap=None, settled=False, from_fin={})
    it = s["intents"].setdefault(e["ikey"], {"gen": 0, "attempts": []})
    it["attempts"].append(e["action"])


@_ev
def f_Rejected(s, e):
    s["actions"][e["action"]]["status"] = "REJECTED"


@_ev
def f_Admitted(s, e):
    a = s["actions"][e["action"]]
    P = s["projects"][a["project"]]
    a.update(status="ADMITTED", reserved=e["reserved"], fin=e["fin"], unb=e["unb"], admit_cap=e["cap"],
             from_fin=e["consume"])
    P["reserved"] = vadd(P["reserved"], e["reserved"])
    P["fin"] = vadd(vadd(P["fin"], e["fin"]), e["consume"], -1)
    if e["consume"]:
        w = s["actions"][a["fin_for"]]
        w["fin"] = vadd(w["fin"], e["consume"], -1)
    cap = s["caps"][e["cap"]]
    cap["used"] = vadd(cap["used"], e["draw"])
    _spend(s, a, e["reserved"])


@_ev
def f_Dispatched(s, e):
    a = s["actions"][e["action"]]
    a["status"], a["slot"] = "DISPATCHED", True
    a["lease"] = {"gen": e["gen"], "holder": e["holder"], "expiry": e["expiry"], "snap": e["snap"],
                  "cap": e["cap"], "live": True}
    s["intents"][a["ikey"]]["gen"] = e["gen"]
    s["projects"][a["project"]]["providers"][a["provider"]]["in_use"] += 1


@_ev
def f_ResultReceived(s, e):
    a = s["actions"][e["action"]]
    a["reports"][e["rk"]] = {"hash": e["hash"], "disp": e["disp"], "why": e["why"]}
    if e["phys"]:  # the holder's own report: physical completion frees the slot and consumes the lease
        a["lease"]["live"] = False
        _free_slot(s, a)
        if a["status"] == "DISPATCHED":
            a["status"] = "RESULT_RECEIVED"
    if e["disp"] == "PUBLISHED":  # the only place progress changes
        P = s["projects"][a["project"]]
        a["published"] = True
        s["published"][e["pk"]] = a["id"]
        s["artifacts"].setdefault(e["hash"], {"project": a["project"], "action": a["id"],
                                              "snap": a["lease"]["snap"], "author": e["by"][0]})
        P["progress"][a["branch"]] = P["progress"].get(a["branch"], 0) + 1


@_ev
def f_ResultConflict(s, e):
    s["actions"][e["action"]]["conflicts"].append({"rk": e["rk"], "hash": e["hash"]})


@_ev
def f_ChargeConflict(s, e):
    s["actions"][e["action"]]["conflicts"].append({"claimed": e["claimed"]})


@_ev
def f_Charged(s, e):
    a = s["actions"][e["action"]]
    P = s["projects"][a["project"]]
    bk = e["bucket"]
    P["reserved" if bk == "reserved" else "liability"] = vadd(
        P["reserved" if bk == "reserved" else "liability"], e["release"], -1)
    P["confirmed"] = vadd(P["confirmed"], e["actual"])
    a[bk], a["confirmed"], a["status"], a["settled"] = {}, e["actual"], e["status"], True
    _spend(s, a, e["actual"])
    _spend(s, a, e["release"], -1)
    _free_slot(s, a)
    if bk == "liab" and a["unb"]:
        P["providers"][a["provider"]]["unb_open"] -= 1
    if a["lease"]:
        a["lease"]["live"] = False


@_ev
def f_BoundViolation(s, e):
    P = s["projects"][s["actions"][e["action"]]["project"]]
    P["frozen"] = P["frozen"] or "BOUND_VIOLATION"
    pv = P["providers"][e["provider"]]
    pv["frozen"] = pv["frozen"] or "BOUND_VIOLATION"
    P["violations"].append({"action": e["action"], "excess": e["excess"]})


@_ev
def f_FinReleased(s, e):
    w = s["actions"][e["work"]]
    P = s["projects"][w["project"]]
    w["fin"] = vadd(w["fin"], e["vec"], -1)
    P["fin"] = vadd(P["fin"], e["vec"], -1)


@_ev
def f_Ambiguous(s, e):
    a = s["actions"][e["action"]]
    P = s["projects"][a["project"]]
    a["status"], a["liab"], a["reserved"] = "RECONCILING", e["moved"], {}
    P["reserved"] = vadd(P["reserved"], e["moved"], -1)
    P["liability"] = vadd(P["liability"], e["moved"])
    if a["lease"]:
        a["lease"]["live"] = False  # slot stays held: the physical outcome is unknown
    if e["unb"]:
        pv = P["providers"][a["provider"]]
        pv["unb_open"] += 1
        pv["frozen"] = pv["frozen"] or "UNBOUNDED_LIABILITY"


@_ev
def f_CancelRequested(s, e):
    a = s["actions"][e["action"]]
    a["cancel"] = True
    a["lease"]["live"] = False


@_ev
def f_Closed(s, e):
    a = s["actions"][e["action"]]
    P = s["projects"][a["project"]]
    P["reserved"] = vadd(P["reserved"], e["released"], -1)
    P["fin"] = vadd(vadd(P["fin"], e["fin"], -1), e["refin"])
    _spend(s, a, e["released"], -1)
    if e["refin"]:  # a never-sent verification gives its consumed reserve back to the finished work
        w = s["actions"][a["fin_for"]]
        w["fin"] = vadd(w["fin"], e["refin"])
    a.update(status=e["status"], reserved={}, fin={}, from_fin={})


@_ev
def f_Completed(s, e):
    s["actions"][e["action"]]["status"] = "COMPLETED"


@_ev
def f_VersionBumped(s, e):
    s["versions"][e["key"]] = {"n": e["n"], "hash": e["hash"], "author": e["author"]}


@_ev
def f_ContractSet(s, e):
    s["claims"].setdefault(e["claim"], {"contract": None, "records": [], "accepted": None})["contract"] = {
        "min": e["min"], "fam": e["fam"]}


@_ev
def f_Verified(s, e):
    s["claims"].setdefault(e["claim"], {"contract": None, "records": [], "accepted": None})["records"].append(e["rec"])


@_ev
def f_Promoted(s, e):
    s["claims"][e["claim"]]["accepted"] = {"version": e["version"], "artifact": e["artifact"], "passers": e["passers"]}


@_ev
def f_Retracted(s, e):
    s["claims"][e["claim"]]["accepted"] = None


def fold(s, e):
    F[e["e"]](s, e)
    return s


# ---------------------------------------------------------------- audit: structural invariants of any state
def audit(s):
    """Recompute every aggregate from per-action facts; return a list of violated invariants (empty = sound)."""
    bad = []
    for pj, P in s["projects"].items():
        agg = {"confirmed": {}, "reserved": {}, "liability": {}, "fin": {}}
        spend, expo = {}, {}
        for a in s["actions"].values():
            if a["project"] != pj:
                continue
            for k, ak in (("confirmed", "confirmed"), ("reserved", "reserved"), ("liability", "liab"), ("fin", "fin")):
                agg[k] = vadd(agg[k], a[ak])
            held = vadd(vadd(a["reserved"], a["liab"]), a["confirmed"])
            if a["kind"] == "work":
                spend[a["branch"]] = vadd(spend.get(a["branch"], {}), held)
            if a["assumption"]:
                expo[a["assumption"]] = vadd(expo.get(a["assumption"], {}), held)
            st = a["status"]
            if (a["reserved"] and st not in ("ADMITTED", "DISPATCHED", "RESULT_RECEIVED")) or \
               (a["liab"] and st != "RECONCILING") or (a["confirmed"] and st not in ("SETTLED", "COMPLETED", "CANCELLED")):
                bad.append(f"bucket/status mismatch {a['id']} {st}")
            if a["lease"] and a["lease"]["live"] and st != "DISPATCHED":
                bad.append(f"live lease on non-dispatched {a['id']}")
            if a["slot"] and st not in ("DISPATCHED", "RECONCILING"):
                bad.append(f"slot held by {st} {a['id']}")
            if a["fin"] and st in ("SETTLED", "COMPLETED", "CANCELLED", "EXPIRED", "REJECTED") and not a["published"]:
                bad.append(f"stranded finishing reserve on {st} unpublished {a['id']}")  # nothing can ever consume it
        for k, v in agg.items():
            if v != P[k]:
                bad.append(f"{pj} aggregate {k} drift {P[k]} != {v}")
        if {b: v for b, v in spend.items() if v} != {b: v for b, v in P["spend"].items() if v}:
            bad.append(f"{pj} branch spend drift")
        if {b: v for b, v in expo.items() if v} != {b: v for b, v in P["expo"].items() if v}:
            bad.append(f"{pj} exposure drift")
        for k in ("confirmed", "reserved", "liability", "fin"):
            if any(x < 0 for x in P[k].values()):
                bad.append(f"{pj} negative {k}")
        if not P["frozen"] and not vle(load(P), P["limits"]):
            bad.append(f"{pj} ledger inequality violated while not frozen")
        for n, pv in P["providers"].items():
            held = sum(1 for a in s["actions"].values() if a["project"] == pj and a["provider"] == n and a["slot"])
            if pv["in_use"] != held or held > pv["slots"]:
                bad.append(f"{pj}/{n} slots in_use={pv['in_use']} held={held} cap={pv['slots']}")
            unb = sum(1 for a in s["actions"].values()
                      if a["project"] == pj and a["provider"] == n and a["status"] == "RECONCILING" and a["unb"])
            if pv["unb_open"] != unb or (unb and not pv["frozen"]):
                bad.append(f"{pj}/{n} unbounded liability not frozen/counted")
    pubs = [a for a in s["actions"].values() if a["published"]]
    if len(pubs) != len(s["published"]):
        bad.append("published index drift")
    return bad


class Kernel:
    new_state = staticmethod(new_state)
    handle = staticmethod(handle)
    fold = staticmethod(fold)
    audit = staticmethod(audit)

    @staticmethod
    def apply(s, c):
        r = handle(s, c)
        if isinstance(r, Rejection):
            return r
        for e in r:
            fold(s, e)
        return r

    @staticmethod
    def state_hash(s):
        return sha(canon(s))
