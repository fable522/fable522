# Q-MP kernel contract — candidate v0.1 (to be implemented, model-checked and attacked)

The kernel is a **deterministic event-sourced state machine** with a narrow interface. Policies (controllers),
workers, verifiers and humans interact only through commands. A command is validated against current state and
either rejected (with a reason, no state change) or turned into one or more events appended atomically to a
hash-chained log. State = fold(events). Scientific judgement and allocation live in replaceable policies.

## K1 Authority
* Principals have capabilities `(principal, project, verb, envelope, expiry)`. Verbs: `propose, admit, dispatch,
  report, verify, accept, retract, amend_goal, set_limits, grant`.
* A controller principal may `admit` only within its delegated envelope (resource vector cap); it can never
  `set_limits`, `grant`, `amend_goal` or alter acceptance contracts. Worker/tool output is *data*: no payload
  field can create, extend or exercise authority.
* Every privileged transition records the capability used. Expired or cross-project capabilities are rejected.

## K2 Versioned objects
Goals, claims (exact statement text + assumptions → content hash), premises, artifacts, procedures, models are
versioned; a new version never mutates an old one. Accepted state refers to exact versions.

## K3 Resource ledger (exact integer micro-units; floats, NaN, inf, negative, unit mismatch are rejected)
Per project and per resource dimension `r` with limit `B_r`:
`confirmed_r + reserved_r + liability_r + protected_uncommitted_r ≤ B_r` must hold after every admission.
* **Reserve before dispatch**: admission atomically reserves the provider-declared *maximum* charge `max_charge`.
* **Settle to actual**: `settle(action, actual)`: `confirmed += actual`, `reserved −= max_charge`. If
  `actual > max_charge`: record the full actual (never clipped), raise `BoundViolation`, freeze further
  admissions for that provider/project until an authorised `set_limits`/resolution.
* **Ambiguous outcome** (timeout, unknown billing): move `max_charge` from reserved to `liability`; reconcile
  later to the observed charge; if the provider declares no bound → liability is `UNBOUNDED`, admissions on that
  provider freeze. A cancellation is a *logical revocation*; no refund is booked without provider evidence.
* **Idempotency**: an *intent key* identifies a logical operation; at most one live attempt per intent; every
  attempt carries its own reservation (k retries ⇒ k+1 possible bills tracked). Duplicate settlement of the same
  attempt is a no-op if identical, a recorded conflict otherwise.
* **Protected reserves**: (a) *finishing reserve* — admitting work that will produce an artifact requiring
  verification also reserves the declared verification cost, so completed work can always be verified (prevents
  the verification deadlock); (b) *exploration floor* — capacity usable only by actions on branches marked
  exploratory by an authorised principal (not by the requesting policy), with a per-branch cap.

## K4 Execution, leases and fencing
* Action lifecycle: `PROPOSED → ADMITTED → DISPATCHED → RESULT_RECEIVED → SETTLED | RECONCILING`, terminal
  `COMPLETED | CANCELLED | EXPIRED | REJECTED`; result disposition `PUBLISHED | STALE | CONFLICT`.
* Dispatch creates a lease `(action, generation g, holder, expiry)` and records an **immutable input snapshot**:
  the exact versions of every input (claim/premise/goal/procedure/model) and capability used.
* Result publication is one transaction that checks: lease generation is current and not revoked/expired,
  every snapshot version equals the current version, the reporter holds the lease. Pass → `PUBLISHED` (progress
  counters change only here). Fail → `STALE` (kept as a candidate, never published, no counter change). A late
  result can never overwrite a newer artifact (artifacts are content-addressed + versioned).
* Duplicate callbacks (same action, generation, result hash) are idempotent no-ops.
* Slot capacity is freed only on physical completion/confirmed cancellation; logical revocation does not free it.

## K5 Acceptance (evidence contracts)
A claim version is promoted only if its declared evidence contract is satisfied by verification records bound to
that exact claim version and artifact hash, from verifiers satisfying the independence requirement (different
principal from the author; different verifier family when required). Contracts are set by authorised principals,
not by policies.

## K6 Support semantics (see qmp/epistemic)
Assumption-based, grounded support (AND within a justification, OR across justifications, least fixed point);
statuses ESTABLISHED / CONDITIONAL(environments) / UNSUPPORTED / REFUTED / CONFLICTING / UNDER_REVIEW; exposure
records distinct from support; retraction and restoration recompute status without erasing history.

## K7 Durability, recovery, replay
Append-only SQLite log with `BEGIN IMMEDIATE` transactions and a SHA-256 hash chain over events. Each command is
one transaction; writers check the log head before appending (optimistic concurrency, serialised by the DB lock).
Recovery = replay. Actions `DISPATCHED` with unknown outcome at recovery become `RECONCILING` with their
liability. Deterministic replay of recorded commands reproduces the identical event sequence and state hash.

## Invariants to enforce and test (subset of mandate I01–I12)
* I01 no transition without a valid, unexpired, in-scope capability.
* I02 ledger inequality after every admission; full liability visible; no clipping; no refund without evidence.
* I03 at most one PUBLISHED result per (task, version); duplicates and zombies cannot publish.
* I04 a PUBLISHED result's snapshot equals current versions at publication.
* I05 no promotion without a satisfied evidence contract bound to the exact version.
* I06 grounded support; alternative routes and conditional theorems survive refutation of one antecedent.
* I08 completed work can always be verified (finishing reserve) — no reachable verification deadlock.
* I09 recovery from a crash at any transaction boundary loses no committed event or obligation.
* I11 cascades terminate (support recomputation is a monotone fixed point over a finite graph).
