"""K6 support semantics: assumption-based, grounded (least-fixed-point) support.

Labels follow de Kleer's ATMS (1986). The label of a node is the antichain of minimal assumption
environments E such that the node is derivable from E plus the admitted base evidence by a finite
(well-founded) derivation over usable justifications; justifications are Horn clauses (AND over
antecedents, OR across justifications). Environments are bitmasks over assumption indices.
Formal definitions, proofs and limitations: docs/epistemic_notes.md.

Two views are computed: *verified* (verified justifications, ACCEPTED evidence) and *pending*
(additionally unverified justifications and PENDING evidence). A node whose (status, environments)
differ between the views is UNDER_REVIEW. State is a fold over an append-only command log.
"""
from __future__ import annotations

import contextlib
from collections import defaultdict, deque
from dataclasses import dataclass
from enum import Enum
from typing import Iterable

FALSE = "⊥"
NEG = "not:"


class Kind(str, Enum):
    ASSUMPTION = "assumption"  # premise under investigation; holds in environments containing it
    EVIDENCE = "evidence"      # base evidence; holds unconditionally iff active and admitted
    CLAIM = "claim"            # holds only through justifications
    NEGATION = "negation"      # not:X, holds only through (refutation) justifications
    FALSE = "false"


class Status(str, Enum):
    ESTABLISHED = "established"
    CONDITIONAL = "conditional"
    UNSUPPORTED = "unsupported"
    REFUTED = "refuted"
    CONFLICTING = "conflicting"
    UNDER_REVIEW = "under_review"


class Acceptance(str, Enum):
    ACCEPTED = "accepted"
    PENDING = "pending"
    REJECTED = "rejected"


class Role(str, Enum):  # declared role of an antecedent; both are AND-antecedents semantically
    ASSUMES = "assumes"
    USES = "uses"


class Edge(str, Enum):
    ASSUMES = "assumes"
    USES = "uses"
    ESTABLISHES = "establishes"
    REFUTES = "refutes"
    ALTERNATIVE = "alternative"
    EXPOSED_TO = "exposed_to"
    TESTS = "tests"
    SUPERSEDES = "supersedes"
    RETRACTS = "retracts"


@dataclass
class Node:
    id: str
    kind: Kind
    statement: str = ""
    acceptance: Acceptance | None = None
    active: bool = True


@dataclass
class Justification:
    id: str
    antecedents: tuple[str, ...]
    roles: tuple[Role, ...]
    consequent: str
    method: str
    certificate: str | None
    verified: bool
    active: bool = True


@dataclass(frozen=True)
class NodeStatus:
    node: str
    status: Status                               # claim status (UNDER_REVIEW if views disagree)
    environments: tuple[frozenset[str], ...]     # minimal consistent environments (verified view)
    framework: str | None                        # set iff ESTABLISHED
    verified_status: Status
    pending_status: Status
    evidence_status: str                         # proof/evidence status
    artifact_status: str                         # CURRENT | SUPERSEDED | WITHDRAWN (record kept)
    authorization: str                           # NOT_ACCEPTED | ACCEPTED | ACCEPTED_LAPSED
    availability: str                            # USABLE | USABLE_UNDER_ASSUMPTIONS | HOLD | BLOCKED | ...
    review_flags: tuple[str, ...]
    truncated: bool                              # label/nogood cap hit: result is an under-approximation


@dataclass(frozen=True)
class _View:
    raw: dict[str, tuple[int, ...]]      # labels before quarantine / nogood filtering
    labels: dict[str, tuple[int, ...]]   # final labels, nogood environments removed
    nogoods: tuple[int, ...]
    conflict: frozenset[str]             # quarantined nodes (base-level contradiction)
    truncated: frozenset[str]
    nogoods_truncated: bool


def _minimize(envs: Iterable[int], cap: int) -> tuple[tuple[int, ...], bool]:
    """Canonical antichain: minimal environments sorted by (size, mask), cut to `cap`."""
    out: list[int] = []
    for e in sorted(set(envs), key=lambda x: (x.bit_count(), x)):
        if all(k & e != k for k in out):
            out.append(e)
    return tuple(out[:cap]), len(out) > cap


class SupportGraph:
    def __init__(self, framework: str = "unnamed", *, max_label: int = 64,
                 admissible_methods: Iterable[str] | None = None):
        if max_label < 1:
            raise ValueError("max_label must be >= 1")
        self.framework, self.max_label = framework, max_label
        self.admissible = None if admissible_methods is None else frozenset(admissible_methods)
        self.nodes: dict[str, Node] = {FALSE: Node(FALSE, Kind.FALSE)}
        self.justs: dict[str, Justification] = {}
        self.bits: dict[str, int] = {}
        self.exposures: list[tuple[str, str, Status]] = []
        self.cleared: dict[tuple[str, str], str] = {}
        self.tests: list[tuple[str, str, str]] = []
        self.superseded_by: dict[str, str] = {}
        self.accepted_by: dict[str, str] = {}
        self.log: list[dict] = []
        self.transitions: list[tuple[int, str, Status | None, Status]] = []
        self._status: dict[str, NodeStatus] = {}
        self._recorded: dict[str, Status] = {}
        self._views: dict[bool, _View] = {}
        self._depth, self._commit_no, self._dirty = 0, 0, True

    # ------------------------------------------------------------------ commands
    def assume(self, id: str, statement: str = "") -> str:
        self._cmd({"op": "node", "id": id, "kind": Kind.ASSUMPTION.value, "statement": statement})
        return id

    def evidence(self, id: str, statement: str = "", acceptance: Acceptance | str = Acceptance.ACCEPTED) -> str:
        self._cmd({"op": "node", "id": id, "kind": Kind.EVIDENCE.value, "statement": statement,
                   "acceptance": Acceptance(acceptance).value})
        return id

    def claim(self, id: str, statement: str = "") -> str:
        self._cmd({"op": "node", "id": id, "kind": Kind.CLAIM.value, "statement": statement})
        return id

    def neg(self, id: str) -> str:
        n = NEG + id
        if n not in self.nodes:
            self._cmd({"op": "node", "id": n, "kind": Kind.NEGATION.value, "statement": f"not ({id})"})
        return n

    def justify(self, consequent: str, antecedents: Iterable[str] = (), *, id: str | None = None,
                roles: Iterable[Role | str] | None = None, method: str = "proof",
                certificate: str | None = None, verified: bool = True) -> str:
        ante = tuple(antecedents)
        if roles is None:
            roles = [Role.ASSUMES if a in self.nodes and self.nodes[a].kind is Kind.ASSUMPTION
                     else Role.USES for a in ante]
        jid = id if id is not None else f"j{len(self.justs)}"
        self._cmd({"op": "just", "id": jid, "antecedents": list(ante), "roles": [Role(r).value for r in roles],
                   "consequent": consequent, "method": method, "certificate": certificate,
                   "verified": bool(verified)})
        return jid

    def refute(self, target: str, by: Iterable[str] = (), **kw) -> str:
        return self.justify(self.neg(target), by, **kw)

    def contradiction(self, *nodes: str, **kw) -> str:
        """Declare (prove) that the given nodes cannot jointly hold."""
        return self.justify(FALSE, nodes, **kw)

    def retract(self, *ids: str, reason: str = "") -> None:
        """Retract nodes and/or justifications in one commit (simultaneous retraction)."""
        self._cmd(*({"op": "active", "id": i, "active": False, "reason": reason} for i in ids))

    def restore(self, *ids: str, reason: str = "") -> None:
        self._cmd(*({"op": "active", "id": i, "active": True, "reason": reason} for i in ids))

    def set_acceptance(self, id: str, acceptance: Acceptance | str) -> None:
        self._cmd({"op": "acceptance", "id": id, "acceptance": Acceptance(acceptance).value})

    def set_verified(self, jid: str, verified: bool = True, certificate: str | None = None) -> None:
        self._cmd({"op": "verified", "id": jid, "verified": bool(verified), "certificate": certificate})

    def expose(self, target: str, source: str) -> None:
        """Record that whoever produced `target` saw `source`. Confers no support."""
        if source not in self.nodes or source == FALSE:
            raise ValueError(f"expose: unknown node {source!r}")
        self._cmd({"op": "expose", "target": target, "source": source,
                   "source_status": self.status(source).status.value})

    def clear_review(self, target: str, source: str, reviewer: str) -> None:
        self._cmd({"op": "clear", "target": target, "source": source, "reviewer": reviewer})

    def record_test(self, target: str, tester: str, outcome: str) -> None:
        """A test / refutation attempt. Surviving a test confers no support; a found counterexample
        must be entered as evidence plus a refute() justification."""
        self._cmd({"op": "test", "target": target, "tester": tester, "outcome": outcome})

    def supersede(self, old: str, new: str) -> None:
        self._cmd({"op": "supersede", "old": old, "new": new})

    def accept(self, node: str, principal: str) -> None:
        ok, why = self.acceptance_check(node)
        if not ok:
            raise PermissionError(f"acceptance of {node!r} blocked: {why}")
        self._cmd({"op": "accept", "id": node, "principal": principal})

    @contextlib.contextmanager
    def batch(self):
        """Group commands into one commit: statuses/transitions are recorded once at the end."""
        if self._depth == 0:
            self._commit_no += 1
        self._depth += 1
        try:
            yield self
        finally:
            self._depth -= 1
            if self._depth == 0:
                self._refresh(record=True)

    @classmethod
    def replay(cls, log: list[dict], **config) -> SupportGraph:
        g = cls(**config)
        for i, ev in enumerate(log):
            g._apply(ev)
            g.log.append(dict(ev))
            if i + 1 == len(log) or log[i + 1]["commit"] != ev["commit"]:
                g._commit_no = ev["commit"]
                g._refresh(record=True)
        return g

    # ------------------------------------------------------------------ queries
    def status(self, node: str) -> NodeStatus:
        if self._dirty:
            self._refresh(record=self._depth == 0)
        return self._status[node]

    def statuses(self) -> dict[str, NodeStatus]:
        if self._dirty:
            self._refresh(record=self._depth == 0)
        return dict(self._status)

    def labels(self, optimistic: bool = False) -> dict[str, frozenset[frozenset[str]]]:
        self.statuses()
        v = self._views[optimistic]
        return {n: frozenset(self._names(e) for e in lab) for n, lab in v.labels.items() if n != FALSE}

    def nogoods(self, optimistic: bool = False) -> frozenset[frozenset[str]]:
        self.statuses()
        return frozenset(self._names(e) for e in self._views[optimistic].nogoods)

    def acceptance_check(self, node: str) -> tuple[bool, str]:
        s = self.status(node)
        if s.status is not Status.ESTABLISHED:
            return False, f"status is {s.status.value}"
        if s.review_flags:
            return False, f"review flags {list(s.review_flags)}"
        if s.truncated:
            return False, "label truncated"
        if s.availability != "USABLE":
            return False, f"availability {s.availability}"
        return True, "ok"

    def edges(self) -> list[tuple[str, str, Edge]]:
        out: list[tuple[str, str, Edge]] = []
        live = defaultdict(int)
        for j in self.justs.values():
            live[j.consequent] += j.active
        for j in self.justs.values():
            if not j.active:
                continue
            out += [(a, j.id, Edge(r.value)) for a, r in zip(j.antecedents, j.roles)]
            neg = self.nodes[j.consequent].kind in (Kind.NEGATION, Kind.FALSE)
            out.append((j.id, j.consequent, Edge.REFUTES if neg else Edge.ESTABLISHES))
            if live[j.consequent] > 1:
                out.append((j.id, j.consequent, Edge.ALTERNATIVE))
        out += [(t, s, Edge.EXPOSED_TO) for t, s, _ in self.exposures]
        out += [(tester, t, Edge.TESTS) for t, tester, _ in self.tests]
        out += [(new, old, Edge.SUPERSEDES) for old, new in self.superseded_by.items()]
        out += [(ev.get("reason") or "?", ev["id"], Edge.RETRACTS)
                for ev in self.log if ev["op"] == "active" and not ev["active"]]
        return out

    # ------------------------------------------------------------------ event application
    def _cmd(self, *events: dict) -> None:
        for ev in events:  # validate everything before mutating anything
            self._check(ev)
        if self._depth == 0:
            self._commit_no += 1
        for ev in events:
            ev = dict(ev, seq=len(self.log), commit=self._commit_no)
            self._apply(ev)
            self.log.append(ev)
        self._dirty = True
        if self._depth == 0:
            self._refresh(record=True)

    def _check(self, ev: dict) -> None:
        op, nodes = ev["op"], self.nodes
        need = {"active": [], "acceptance": ["id"], "verified": [], "expose": ["target", "source"],
                "clear": ["target", "source"], "test": ["target"], "supersede": ["old", "new"], "accept": ["id"]}
        for key in need.get(op, []):
            if ev[key] not in nodes or ev[key] == FALSE:
                raise ValueError(f"{op}: unknown node {ev[key]!r}")
        if op == "node":
            if ev["id"] in nodes or ev["id"] in self.justs:
                raise ValueError(f"duplicate id {ev['id']!r}")
            if ev["kind"] == Kind.NEGATION.value:
                base = ev["id"][len(NEG):]
                if base not in nodes or nodes[base].kind in (Kind.NEGATION, Kind.FALSE):
                    raise ValueError(f"cannot negate {base!r}")
        elif op == "just":
            if ev["id"] in self.justs or ev["id"] in nodes:
                raise ValueError(f"duplicate id {ev['id']!r}")
            c = nodes.get(ev["consequent"])
            if c is None or c.kind is Kind.EVIDENCE:
                raise ValueError(f"invalid consequent {ev['consequent']!r}")
            if any(a not in nodes or a == FALSE for a in ev["antecedents"]):
                raise ValueError("unknown or invalid antecedent")
            if len(ev["roles"]) != len(ev["antecedents"]):
                raise ValueError("roles must match antecedents")
            if c.kind is Kind.FALSE and not ev["antecedents"]:
                raise ValueError("a contradiction needs at least one antecedent")
        elif op == "active" and (ev["id"] == FALSE or (ev["id"] not in nodes and ev["id"] not in self.justs)):
            raise ValueError(f"unknown id {ev['id']!r}")
        elif op == "acceptance" and nodes[ev["id"]].kind is not Kind.EVIDENCE:
            raise ValueError("acceptance applies to evidence only")
        elif op == "verified" and ev["id"] not in self.justs:
            raise ValueError(f"unknown justification {ev['id']!r}")
        elif op == "supersede" and (ev["old"] == ev["new"] or ev["old"] in self.superseded_by):
            raise ValueError("invalid supersession")

    def _apply(self, ev: dict) -> None:
        op = ev["op"]
        if op == "node":
            kind = Kind(ev["kind"])
            acc = Acceptance(ev["acceptance"]) if kind is Kind.EVIDENCE else None
            self.nodes[ev["id"]] = Node(ev["id"], kind, ev.get("statement", ""), acc)
            if kind is Kind.ASSUMPTION:
                self.bits[ev["id"]] = len(self.bits)
        elif op == "just":
            self.justs[ev["id"]] = Justification(
                ev["id"], tuple(ev["antecedents"]), tuple(Role(r) for r in ev["roles"]), ev["consequent"],
                ev["method"], ev["certificate"], ev["verified"])
        elif op == "active":
            (self.nodes.get(ev["id"]) or self.justs[ev["id"]]).active = ev["active"]
        elif op == "acceptance":
            self.nodes[ev["id"]].acceptance = Acceptance(ev["acceptance"])
        elif op == "verified":
            j = self.justs[ev["id"]]
            j.verified = ev["verified"]
            j.certificate = ev["certificate"] or j.certificate
        elif op == "expose":
            self.exposures.append((ev["target"], ev["source"], Status(ev["source_status"])))
        elif op == "clear":
            self.cleared[(ev["target"], ev["source"])] = ev["reviewer"]
        elif op == "test":
            self.tests.append((ev["target"], ev["tester"], ev["outcome"]))
        elif op == "supersede":
            self.superseded_by[ev["old"]] = ev["new"]
        elif op == "accept":
            self.accepted_by[ev["id"]] = ev["principal"]
        self._dirty = True

    # ------------------------------------------------------------------ semantics
    def _usable(self, j: Justification, optimistic: bool) -> bool:
        return j.active and (j.verified or optimistic) and (self.admissible is None or j.method in self.admissible)

    def _labels(self, optimistic: bool, blocked: frozenset[str]):
        """Least fixed point of the label equations by chaotic (worklist) iteration."""
        cap = self.max_label

        def ok(n):
            return self.nodes[n].active and n not in blocked
        lab: dict[str, tuple[int, ...]] = {n: () for n in self.nodes}
        for n, node in self.nodes.items():
            if not ok(n):
                continue
            if node.kind is Kind.ASSUMPTION:
                lab[n] = (1 << self.bits[n],)
            elif node.kind is Kind.EVIDENCE and (node.acceptance is Acceptance.ACCEPTED or
                                                (optimistic and node.acceptance is Acceptance.PENDING)):
                lab[n] = (0,)
        js = [j for j in self.justs.values()
              if self._usable(j, optimistic) and ok(j.consequent) and all(ok(a) for a in j.antecedents)]
        users: dict[str, list[Justification]] = defaultdict(list)
        for j in js:
            for a in set(j.antecedents):
                users[a].append(j)
        trunc: set[str] = set()
        queue, queued = deque(js), {j.id for j in js}
        while queue:
            j = queue.popleft()
            queued.discard(j.id)
            prod: tuple[int, ...] = (0,)
            for a in j.antecedents:
                prod, t = _minimize([p | e for p in prod for e in lab[a]], cap)
                if t:
                    trunc.add(j.consequent)
                if not prod:
                    break
            merged, t = _minimize(lab[j.consequent] + prod, cap)
            if t:
                trunc.add(j.consequent)
            if merged != lab[j.consequent]:
                lab[j.consequent] = merged
                for k in users[j.consequent]:
                    if k.id not in queued:
                        queue.append(k)
                        queued.add(k.id)
        stack = list(trunc)  # anything computed from an under-approximated label is flagged too
        while stack:
            for k in users[stack.pop()]:
                if k.consequent not in trunc:
                    trunc.add(k.consequent)
                    stack.append(k.consequent)
        return lab, frozenset(trunc)

    def _nogoods(self, lab, trunc):
        envs, inputs = list(lab[FALSE]), {FALSE}
        for n, node in self.nodes.items():
            if node.kind is Kind.NEGATION:
                envs += [a | b for a in lab[n[len(NEG):]] for b in lab[n]]
                inputs |= {n, n[len(NEG):]}
        nogoods, t = _minimize(envs, self.max_label)
        return nogoods, t or bool(inputs & trunc)  # incomplete if any input label was truncated

    def _view(self, optimistic: bool) -> _View:
        raw, trunc = self._labels(optimistic, frozenset())
        nogoods, nt = self._nogoods(raw, trunc)
        lab, conflict = raw, frozenset()
        if nogoods[:1] == (0,):
            # Base-level contradiction. Instead of letting {} be a nogood (which empties every label),
            # quarantine exactly the grounded contradictory nodes and recompute once.
            def g(n):
                return raw[n][:1] == (0,)
            k: set[str] = set()
            for n, node in self.nodes.items():
                if node.kind is Kind.NEGATION and g(n) and g(n[len(NEG):]):
                    k |= {n, n[len(NEG):]}
            for j in self.justs.values():
                if j.consequent == FALSE and self._usable(j, optimistic) and all(g(a) for a in j.antecedents):
                    k |= set(j.antecedents)
            conflict = frozenset(k)
            lab, trunc = self._labels(optimistic, conflict)
            nogoods, nt = self._nogoods(lab, trunc)
            assert nogoods[:1] != (0,), "quarantine must restore base consistency"
        filtered = {n: tuple(e for e in l if all(g & e != g for g in nogoods)) for n, l in lab.items()}
        return _View(raw, filtered, nogoods, conflict, trunc, nt)

    def _classify(self, n: str, v: _View) -> tuple[Status, tuple[int, ...]]:
        node, lab = self.nodes[n], v.labels[n]
        if n in v.conflict:
            return Status.CONFLICTING, ()
        if lab[:1] == (0,):
            return Status.ESTABLISHED, lab
        negated = NEG + n in self.nodes and v.labels[NEG + n][:1] == (0,)
        reductio = node.kind is Kind.ASSUMPTION and node.active and (1 << self.bits[n]) in v.nogoods
        if negated or reductio:
            return Status.REFUTED, ()
        return (Status.CONDITIONAL, lab) if lab else (Status.UNSUPPORTED, ())

    def _names(self, env: int) -> frozenset[str]:
        return frozenset(a for a, b in self.bits.items() if env >> b & 1)

    def _refresh(self, record: bool) -> None:
        views = {False: self._view(False), True: self._view(True)}
        self._views = views
        base = {}
        for n in self.nodes:
            if n != FALSE:
                (sv, ev), (so, eo) = self._classify(n, views[False]), self._classify(n, views[True])
                base[n] = (sv if (sv, ev) == (so, eo) else Status.UNDER_REVIEW, sv, ev, so)
        new: dict[str, NodeStatus] = {}
        for n, (st, sv, env, so) in base.items():
            node = self.nodes[n]
            flags = tuple(sorted({f"exposed_to:{s}" for t, s, was in self.exposures
                                  if t == n and (t, s) not in self.cleared and self._degraded(s, was, base[s][0])}))
            truncated = any(n in v.truncated or v.nogoods_truncated for v in views.values())
            if node.kind is Kind.EVIDENCE:
                evs = node.acceptance.value.upper() if node.active else "RETRACTED"
            elif node.kind is Kind.ASSUMPTION:
                evs = "ASSUMED" if node.active else "WITHDRAWN"
            else:
                evs = ("VERIFIED_ROUTE" if views[False].raw[n] else
                       "UNVERIFIED_ROUTE_ONLY" if views[True].raw[n] else "NO_ROUTE")
            art = "WITHDRAWN" if not node.active else "SUPERSEDED" if n in self.superseded_by else "CURRENT"
            auth = ("NOT_ACCEPTED" if n not in self.accepted_by else
                    "ACCEPTED" if st is Status.ESTABLISHED else "ACCEPTED_LAPSED")
            if art != "CURRENT":
                avail = art
            elif st in (Status.REFUTED, Status.UNSUPPORTED, Status.CONFLICTING):
                avail = "BLOCKED"
            elif st is Status.UNDER_REVIEW or flags or truncated:
                avail = "HOLD"
            else:
                avail = "USABLE" if st is Status.ESTABLISHED else "USABLE_UNDER_ASSUMPTIONS"
            new[n] = NodeStatus(n, st, tuple(self._names(e) for e in env),
                                self.framework if st is Status.ESTABLISHED else None, sv, so, evs, art, auth,
                                avail, flags, truncated)
        self._status, self._dirty = new, False
        if record:
            for n, s in new.items():
                if self._recorded.get(n) is not s.status:
                    self.transitions.append((self._commit_no, n, self._recorded.get(n), s.status))
            self._recorded = {n: s.status for n, s in new.items()}

    def _degraded(self, source: str, was: Status, now: Status) -> bool:
        """Conservative exposure rule: flag for review, never change support."""
        return (not self.nodes[source].active or now in (Status.REFUTED, Status.CONFLICTING)
                or (was is Status.ESTABLISHED and now is not Status.ESTABLISHED))
