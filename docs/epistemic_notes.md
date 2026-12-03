# Epistemic layer (K6): support semantics and belief updating

Code: `qmp/epistemic/support.py` (523 lines), `qmp/epistemic/belief.py` (336 lines).
Tests: `tests/epistemic/` (24 test functions; 3 of them are Hypothesis property tests).
Every number below comes from a run recorded in this file. The simulations are reproducible with
`.venv/bin/python -m qmp.epistemic.belief` (fixed seeds).

## 1. Support semantics

### 1.1 Objects

* **Nodes**: *assumptions* (premises under investigation), *evidence* (base evidence with acceptance
  `ACCEPTED | PENDING | REJECTED`), *claims*, *negations* `not:x` (only derived, e.g. from a checked
  counterexample), and the contradiction node `⊥`. Every node has an `active` flag (retract/restore).
* **Justifications** `j = (ante(j), cons(j), method, certificate, verified, active)`, with a declared
  role per antecedent (`ASSUMES` = hypothetical, `USES` = claimed independently established).
  The antecedents form an AND; several justifications for the same consequent form an OR (alternative
  routes). A conditional theorem "A ⇒ C" is its own claim node with its own justifications. Modus
  ponens is an ordinary justification `{A, "A⇒C"} → C`.
* **Typed edges** (`SupportGraph.edges()`): ASSUMES, USES, ESTABLISHES, REFUTES (into `not:x` or `⊥`),
  ALTERNATIVE (a justification whose consequent has another live justification), EXPOSED_TO, TESTS,
  SUPERSEDES and RETRACTS. EXPOSED_TO and TESTS never enter the support computation.

### 1.2 Definitions (least-fixed-point semantics)

Fix a **view** `v ∈ {verified, pending}`:

* usable justifications `J_v`: active, with `verified` true (or any, in the pending view), and with
  `method` in the framework's admissible set if one is configured;
* admitted base `B_v`: active evidence that is ACCEPTED (or also PENDING, in the pending view);
* `A`: the set of active assumptions. An environment is any `E ⊆ A`.

For a set `K` of blocked nodes, `M_K(E)` is the **least** set `M` such that `(E ∪ B_v) \ K ⊆ M`, and
for every `j ∈ J_v` with `cons(j)` active and not in `K`, `ante(j) ⊆ M ⇒ cons(j) ∈ M`. This is the
least Herbrand model of a propositional Horn program. It exists, and equals `⋃_k T^k(∅)` for the
monotone immediate-consequence operator `T`.

* `M` is **inconsistent** iff `⊥ ∈ M`, or `x ∈ M` and `not:x ∈ M` for some `x`.
* **Base conflict set** `K := {x, not:x : both in M_∅(∅)} ∪ ⋃{ante(j) : j ∈ J_v, cons(j)=⊥, ante(j) ⊆ M_∅(∅)}`.
  This set is empty iff the base is consistent. From here on, `M := M_K`. This is the *quarantine*.
* **Nogoods** `N := Min{E ⊆ A : M(E) inconsistent}`.
* **Label** `L(x) := Min{E ⊆ A : x ∈ M(E) and M(E) consistent}`, an antichain of minimal
  environments.
* **Status in view v**, decided by the first rule that applies:
  1. `CONFLICTING` if `x ∈ K`;
  2. `ESTABLISHED` (under the graph's named framework) if `x ∈ M(∅)`, i.e. `L(x) = {∅}`;
  3. `REFUTED` if `not:x ∈ M(∅)`, or `x` is an active assumption and `{x} ∈ N` (reductio);
  4. `CONDITIONAL(L(x))` if `L(x) ≠ ∅`;
  5. `UNSUPPORTED` otherwise.
* **Final status**: the verified-view status, except `UNDER_REVIEW` when (status, label) differ
  between the verified and pending views. Typical causes are a pending refutation, a claim whose only
  route uses unverified justifications or pending evidence, or an extra pending route.

`NodeStatus` keeps separate fields:

| field | values |
|---|---|
| `status` | the six statuses above |
| `verified_status`, `pending_status` | per view |
| `evidence_status` | evidence: ACCEPTED/PENDING/REJECTED/RETRACTED; assumption: ASSUMED/WITHDRAWN; claims: VERIFIED_ROUTE / UNVERIFIED_ROUTE_ONLY / NO_ROUTE |
| `artifact_status` | CURRENT / SUPERSEDED / WITHDRAWN (the record is never deleted) |
| `authorization` | NOT_ACCEPTED / ACCEPTED / ACCEPTED_LAPSED (accepted earlier, no longer established) |
| `availability` | USABLE (established, no flags) / USABLE_UNDER_ASSUMPTIONS (conditional; only as an ASSUMES antecedent) / HOLD (under review, exposure flag, or truncated) / BLOCKED (refuted, unsupported, conflicting) / SUPERSEDED / WITHDRAWN |
| `review_flags`, `truncated` | conservative flags |

`accept()` succeeds only for ESTABLISHED, unflagged, untruncated, current nodes; anything else
(for example CONFLICTING) raises. The module checks the *epistemic* precondition only. Who may accept
is K1/K5's job.

### 1.3 Implementation (ATMS, de Kleer 1986)

Environments are bitmasks. Labels are computed by chaotic (worklist) iteration of
`L(x) = Min(init(x) ∪ ⋃_{cons(j)=x} ⊗_{a∈ante(j)} L(a))`, where `init(x)` is `{{x}}` for an active
assumption, `{∅}` for admitted evidence, and `∅` otherwise. `⊗` is the pairwise union. Nogoods are
`Min(L(⊥) ∪ ⋃_x L(x) ⊗ L(not:x))`. If `∅` is a nogood, `K` is read off the labels (`∅ ∈ L`) and the
labels are recomputed once with `K` blocked. Final labels drop every environment that is a superset of
a nogood. Each command recomputes from scratch, at most two passes per view and two views.

### 1.4 Claims and proofs

**P1 Grounded support; cycles cannot establish.** `x ∈ M(E)` iff there is a finite derivation tree
for `x` whose leaves lie in `(E ∪ B_v) \ K` and whose internal steps are usable justifications. This
follows by induction on the Kleene stage `k` with `x ∈ T^k(∅)`.

*Cycle lemma.* Let `C` be a set of nodes (for example a cycle) containing no fact, where every usable
justification of every member has an antecedent in `C`. Then `C ∩ M(E) = ∅`. *Proof:* otherwise take
the least stage `k` at which some `c ∈ C` enters `T^k(∅)`. It enters through some `j` with
`ante(j) ⊆ T^{k-1}(∅)`. By hypothesis `ante(j)` contains some `c' ∈ C`, so `c' ∈ T^{k-1}(∅)`, which
contradicts the minimality of `k`. ∎

So two claims citing each other are UNSUPPORTED unless one has a grounded route. Because labels are
recomputed from the least fixed point rather than patched, a cycle also cannot keep itself alive after
its grounding is retracted (the classic JTMS stale-support failure). See
`test_cyclic_self_support_is_rejected_and_does_not_linger`.

**P2 Label correctness (no truncation).** *Soundness invariant:* every environment placed in `L(x)`
satisfies `x ∈ M(e)`, because products of sound environments are sound by monotonicity of `M`.
*Completeness:* at termination, `⊗_{a∈ante(j)} L(a) ⊆ ↑L(cons j)` for every queued `j`. Induction on
the stage at which `x` enters `M(E)` then gives some `e ∈ L(x)` with `e ⊆ E`. The inconsistent
environments are exactly `↑(L(⊥) ∪ ⋃ L(x)⊗L(not:x))`, so `N` is the minimal set of that. Because `↑N`
is an up-set, `Min(↑L(x) \ ↑N) = L(x) \ ↑N`: filtering minimal environments is enough.

**P3 Quarantine restores consistency, so there is no ex-falso explosion.** Blocking nodes only
removes facts and rules, so `M_K(∅) ⊆ M_∅(∅)`. Suppose `M_K(∅)` were inconsistent. Then the witness
(the pair `x, not:x`, or all antecedents of a ⊥-justification) is already in `M_∅(∅)`. Hence it is in
`K`, hence absent from `M_K(∅)`, a contradiction. So `∅` is never a nogood after one quarantine pass
(the code asserts this). Unrelated established claims stay ESTABLISHED. See
`test_conflict_detected_and_blocks_acceptance_without_explosion`.

**P4 Termination (I11).** Without truncation, every label change strictly enlarges the up-set
`↑L(x) ⊆ 2^A`. That allows at most `2^|A|` changes per node, and each change re-queues at most `|J|`
justifications. With a cap `c ≥ 1`, labels are kept sorted by `(|e|, mask)` and cut to `c`. Every
change strictly decreases the key tuple padded with `+∞`, in lexicographic order. The reason: the
smallest element of the symmetric difference between the old and new labels is a *new* element,
because a removed element is a strict superset of a new one and so comes later in the order. A strictly
decreasing sequence in a finite set terminates.

**P5 No false cascade; conditional theorems survive.** REFUTED arises only from rule 3: a
*established* negation, or reductio on an assumption. Neither propagates along support edges.
Take a derived claim all of whose environments become nogoods because an assumption it rests on was
refuted. Its label becomes empty, so it is UNSUPPORTED, never REFUTED. Now take "A⇒C" established
independently (`∅ ∈ L`). Refuting A adds `{A}` to `N`. That cannot remove `∅`, which is consistent by
P3, so "A⇒C" stays ESTABLISHED, while `C` (label `{{A}}`) becomes UNSUPPORTED. Modus tollens for
assumptions comes for free: given `{A, A⇒C} → C` and an established `not:C`, the environment `{A}` is
a nogood, so A is REFUTED.

### 1.5 Retraction, restoration, exposure, history

* State is a fold over an append-only command log (`g.log`, with a sequence number and a commit id).
  `retract`/`restore` flip `active` on nodes or justifications. Nothing is deleted: a retracted item
  keeps its record and becomes `artifact_status=WITHDRAWN`. `g.transitions` appends
  `(commit, node, old, new)` at commit boundaries. `SupportGraph.replay(log, **config)` reproduces the
  same statuses and transitions; this is property-tested on every random script.
* *Simultaneous retraction*: `retract(x, y, ...)` is one commit, validated before any mutation, with
  one status transition per node. `batch()` groups several commands so intermediate states are not
  recorded. `batch()` is not a rollback transaction.
* *Reconsidering a refuted premise*: retract the refuting evidence or justification. The premise
  returns from REFUTED to CONDITIONAL and its dependents regain their conditional labels (tested). If
  new evidence instead grounds the premise while the refutation still stands, both sides become
  CONFLICTING and acceptance is blocked until one side is retracted.
* *Exposure* records `(target, source, source status when seen)` and never enters labels. A target
  gets the flag `exposed_to:<source>` (availability HOLD, acceptance blocked; status unchanged) when
  the source is retracted, becomes REFUTED or CONFLICTING, or was ESTABLISHED when seen and no longer
  is. `clear_review` removes the flag for that (target, source) pair. Declared support, by contrast, is
  recomputed precisely.
* `record_test` (TESTS edge) confers no support. A counterexample has to be entered as evidence plus a
  `refute()` justification.

## 2. Belief updating (`belief.py`)

H means "the premise is true". `Belief` is immutable: a stable prior plus the set of incorporated
observations. The posterior is always `σ(logit(prior) + log LR_joint)`.

* **Explicit likelihoods.** A standalone item carries `(P(e|H), P(e|¬H))` and is assumed independent
  given H. A *verdict* belongs to a method group (common source, model or method) with parameters
  `sens = P(accept|H)`, `fpr = P(accept|¬H)` and `ρ`.
* **Exact dependence models**, closed form, for a sequence with `k` accepts out of `n` and `p = sens`
  or `fpr`:
  * common mode: `P = ρ·[k=n]·p + ρ·[k=0]·(1−p) + (1−ρ)·p^k(1−p)^(n−k)`;
  * beta-binomial: `P = B(α+k, β+n−k)/B(α,β)`, with `α = p(1/ρ−1)` and `β = (1−p)(1/ρ−1)`.

  In both, the pairwise verdict correlation given H is exactly ρ. Under common mode, when n verifiers
  all agree, the LR tends to `sens/fpr` as n→∞. Agreement saturates at the strength of one verdict.
* **Effective sample size (an APPROXIMATION, labelled as such in code):**
  `log LR ≈ (n_eff/n)·Σ log LR_i` with `n_eff = n/(1+(n−1)ρ)`. It assumes exchangeable,
  equicorrelated verdicts and that dependence merely rescales the evidence. It is not a likelihood.
* **Sequential equals batch.** By the chain rule, `P(v_1..n|H) = Π P(v_i|v_<i,H)`.
  `conditional_log_lr` is the coherent one-step likelihood, so `sequential_posterior` equals the batch
  posterior.
* **No double counting.** `add()` refuses an already-incorporated id. `sync(full_history)` adds only
  unseen ids, raises if an incorporated item changed, and is idempotent.
* **Certified labels only.** `estimate_reliability()` raises unless every label source is
  `formal_proof` or `checked_counterexample`. Controller-assigned statuses are rejected.

### 2.1 Numeric results (seeded runs)

**Double counting (V3-01 bug class).** The naive update receives the current posterior together with
the full history at each arrival. Example: five items each with LR = 3, prior 0.3.

| update | posterior | log-odds |
|---|---|---|
| correct | 0.99049 | 4.646 |
| naive | 0.99999984 | 15.632 |

The naive version counts each item 5, 4, 3, 2 and 1 times, 15 LR units instead of 5. On the test
stream (mixed correlated groups) it gives 0.9999999999924 against the correct 0.99568.

**N agreeing correlated verifiers.** Prior 0.5, sens 0.85, fpr 0.15, ρ 0.5. "Empirical" is the
frequency of H among 400,000 simulated items per row (generated by the common-mode model) on which
all n verifiers accepted.

| n | independent | ESS approx | exact common-mode | empirical |
|---|---|---|---|---|
| 1 | 0.8500 | 0.8500 | 0.8500 | 0.8509 |
| 2 | 0.9698 | 0.9099 | 0.9011 | 0.9018 |
| 3 | 0.9945 | 0.9310 | 0.9052 | 0.9057 |
| 5 | 0.9998 | 0.9474 | 0.8961 | 0.8965 |
| 10 | 1.0000 | 0.9591 | 0.8747 | 0.8749 |
| 20 | 1.0000 | 0.9646 | 0.8556 | 0.8551 |

Under this model the exact posterior is non-monotone in n. Ten out of ten agreeing is better
explained by common mode than by ten independent successes, so it tends to the single-verdict value
0.85. The ESS approximation overstates confidence here (0.96 against 0.87 at n = 10).

**Calibration under correct and misspecified dependence.** Five verifiers per item, 200,000 items,
prior 0.5, sens 0.85, fpr 0.15. "nc err" is the error rate among near-certain predictions (p > 0.99 or
p < 0.01), with the share of such predictions in brackets. Columns `CM` and `BB` are the exact models
given the true ρ; `CM ρ/2` is the common-mode model given half the true ρ. At ρ = 0 all estimators
coincide (Brier 0.0229, ECE 0.0010, near-certain error 0.27%).

| data (ρ) | metric | naive indep. | ESS approx | CM | CM ρ/2 | BB |
|---|---|---|---|---|---|---|
| CM 0.3 | ECE / Brier | 0.0456 / 0.0612 | 0.0298 / 0.0645 | **0.0008** / 0.0579 | 0.0196 / 0.0585 | 0.0971 / 0.0710 |
| CM 0.3 | nc err (share) | 5.3% (89%) | – (0%) | 0.54% (28%) | 0.54% (28%) | – (0%) |
| CM 0.6 | ECE / Brier | 0.0901 / 0.0993 | 0.0757 / 0.0983 | **0.0009** / 0.0888 | 0.0329 / 0.0902 | 0.1043 / 0.1130 |
| CM 0.6 | nc err (share) | 9.7% (93%) | – (0%) | 0.53% (16%) | 0.53% (16%) | – (0%) |
| CM 0.9 | ECE / Brier | 0.1348 / 0.1372 | 0.0242 / 0.1214 | **0.0009** / 0.1179 | 0.0431 / 0.1199 | 0.0350 / 0.1284 |
| CM 0.9 | nc err (share) | 13.7% (98%) | – (0%) | 0.41% (4%) | 0.41% (4%) | – (0%) |
| BB 0.3 | ECE / Brier | 0.0793 / 0.0898 | 0.0249 / 0.0790 | 0.0356 / 0.0911 | 0.0524 / 0.0897 | **0.0016** / 0.0776 |
| BB 0.3 | nc err (share) | 5.5% (84%) | – (0%) | 14.8% (21%) | 14.8% (21%) | – (0%) |
| BB 0.6 | ECE / Brier | 0.1234 / 0.1272 | 0.0254 / 0.1057 | 0.0448 / 0.1243 | 0.0653 / 0.1229 | **0.0017** / 0.1026 |
| BB 0.6 | nc err (share) | 10.7% (91%) | – (0%) | 32.6% (12%) | 32.6% (12%) | – (0%) |
| BB 0.9 | ECE / Brier | 0.1469 / 0.1476 | 0.0095 / 0.1237 | 0.0174 / 0.1312 | 0.0549 / 0.1322 | **0.0013** / 0.1220 |
| BB 0.9 | nc err (share) | 14.3% (98%) | – (0%) | 46.7% (3%) | 46.7% (3%) | – (0%) |

Log scores, CM data, at ρ = 0.6: naive 0.814, ESS 0.356, CM 0.312, BB 0.393. All other values are in
the run output.

Reliability diagram, CM data with ρ = 0.6 (bin: mean predicted / observed frequency):

| | [0,0.1) | [0.1,0.2) | [0.8,0.9) | [0.9,1] |
|---|---|---|---|---|
| naive independent | 0.001 / 0.098 | 0.150 / 0.155 | 0.850 / 0.851 | 0.999 / 0.904 |
| exact CM | 0.005 / 0.006 | 0.118 / 0.120 | 0.882 / 0.882 | 0.995 / 0.995 |

Findings:

1. With ρ ≥ 0.3, naive multiplication puts 84–98% of predictions at "near-certain", and these are
   wrong 5.3–14.3% of the time.
2. Each exact model is calibrated (ECE ≤ 0.002) when its *structure* is right, and it degrades
   gracefully when only ρ is wrong (CM given ρ/2 on CM data: ECE 0.020–0.043).
3. Under the wrong structure the common-mode model is dangerous. It reads a mixed verdict pattern as
   proof that the verifiers were independent and becomes confidently wrong: 15–47% error on its
   near-certain predictions under beta-binomial data.
4. The ESS approximation never produced near-certain outputs in these runs. Its ECE ranged from
   0.0095 to 0.076 (worst on common-mode data with ρ = 0.6), so it is not calibrated either.

**Self-labelling versus certificate-only calibration.** Rounds of 2,000 claims, prior 0.4, a biased
verifier family (sens 0.9, fpr 0.35) of 3 verifiers in common mode with ρ = 0.5, and a random 10% of
claims receiving an exact certificate. All arms use the exact CM likelihood with the true ρ, so only
the label source differs. Metrics are scored on each round before its labels are used. "conf|acc" is
the mean posterior on claims with p > 0.5, and "freq|acc" is the observed fraction of those that are
true.

| arm | round | senŝ | fpr̂ | prior̂ | Brier | ECE | conf\|acc | freq\|acc | self-assessed Brier |
|---|---|---|---|---|---|---|---|---|---|
| controller (own statuses) | 1 | 0.800 | 0.200 | 0.500 | 0.1739 | 0.1576 | 0.849 | 0.656 | 0.040 |
| controller | 5 | 0.929 | 0.138 | 0.550 | 0.1857 | 0.1512 | 0.912 | 0.656 | 0.022 |
| controller | 15 | 0.927 | 0.136 | 0.548 | 0.1884 | 0.1515 | 0.915 | 0.659 | 0.019 |
| certificate-only | 5 | 0.907 | 0.357 | 0.438 | 0.1423 | 0.0184 | 0.762 | 0.737 | – |
| certificate-only | 15 | 0.906 | 0.342 | 0.421 | 0.1485 | 0.0232 | 0.758 | 0.717 | – |
| oracle (true params) | 15 | 0.900 | 0.350 | 0.400 | 0.1479 | 0.0144 | 0.734 | 0.717 | – |

The controller learns that its verifier almost never accepts false claims (fpr̂ 0.14 against a true
0.35). It ends at 0.915 mean confidence on claims that are true 66% of the time. Its Brier score
measured against its own labels is 0.019, while against the truth it is 0.188. The certificate-only
estimator converges to the true parameters, and its Brier score matches the oracle to within 0.001.

## 3. Tests (real run: `.venv/bin/python -m pytest tests/epistemic -q`)

There are 24 test functions:

* `test_support_reference.py` holds 2 Hypothesis property tests.
  * The first runs 1,500 random scripts, each a graph of at most 7 base nodes and at most 4
    assumptions, with cycles, AND/OR structure, negations, ⊥, pending and rejected evidence and
    unverified justifications, followed by up to 5 operations (retract/restore, simultaneous retract,
    acceptance changes, verification changes). After every operation it checks labels, nogoods, both
    view statuses and the final status *exactly* against a brute-force reference. The reference
    enumerates all `2^|A|` environments and computes least models by naive iteration. It also checks
    that replay is deterministic. Coverage events in the last run: 61% of scripts contain a cycle, 25%
    nogoods, 14% a multi-environment label, 16% REFUTED, 41% UNDER_REVIEW, and 1.7% (about 26
    scripts) CONFLICTING.
  * The second runs 300 graphs with cap 1 or 2. Unflagged nodes must equal the uncapped result, and
    ESTABLISHED and CONFLICTING must be unaffected by truncation. About 15% of node instances were
    truncated.
* `test_support_regressions.py` has 15 named tests: OR-route survival, survival of a conditional
  theorem, cyclic self-support rejected and not lingering, descendants unsupported rather than refuted,
  restoration after retraction (reconsidering a refuted premise), simultaneous retraction, conflict
  blocking acceptance without explosion, a nogood between assumptions, exposure versus support, pending
  refutation leading to UNDER_REVIEW, unverified and inadmissible methods, tests conferring no support,
  supersession and append-only history, truncation reporting, and typed edges.
* `test_belief.py` has 7 tests. One property test (300 random streams over at most 3 mixed CM/BB
  groups and at most 12 items) checks that sequential, batch and an independent latent-state filter
  agree to 1e-9 and that the result does not depend on order. The latent-state filter tracks the
  common-mode latent variables and uses the Pólya urn for BB groups. The other tests cover the
  double-count regression (passes on `Belief.sync`; a second test asserts that the naive update
  *fails* the same check), agreeing correlated verifiers staying below near-certainty, the correlated
  calibration simulation (60k items), rejection of non-certificate labels, and the self-labelling
  simulation.
* Mutation check (run ad hoc, not committed): five deliberately broken variants of `support.py` were
  each detected by the reference property test through assertion mismatches. They dropped reductio,
  ignored ⊥ in nogoods, skipped nogood filtering, used non-minimal labels, and treated an unsupported
  antecedent as grounded.

## 4. Limitations (what this does not capture)

* **Exponential labels.** `d_k = AND_{i≤k}(a_i OR b_i)` has `2^k` minimal environments. With the
  default cap of 64: k = 8 reports 64 of 256 environments and k = 10 reports 64 of 1,024, both with
  `truncated=True` and availability HOLD. With cap 1024, k = 8 is exact. A truncated result is an
  under-approximation. ESTABLISHED, CONFLICTING and refutation-by-established-negation stay exact
  (∅ sorts first and is never cut; this is property-tested). CONDITIONAL environments, reductio
  refutations and UNSUPPORTED may be wrong for flagged nodes. If any nogood input is truncated, every
  node is flagged.
* **Full recomputation per command** (no incremental ATMS). Measured: 1,000 claims, 10 assumptions
  and 2 routes per claim took 0.15 s per retraction; 300 claims and 12 assumptions took 0.06 s. Long
  unbatched command sequences on large graphs will be slow.
* **Propositional Horn logic only.** There are no quantifiers or terms, negation nodes cannot be
  assumed or negated again, and contradictions are only `x`/`not:x` pairs or explicit ⊥
  justifications. There is no general classical inference: contraposition happens only through
  reductio on assumptions.
* **Quarantine is conservative.** A grounded contradiction blocks both sides, every antecedent of a
  fired ⊥-justification, and everything derived solely through them. It does not diagnose which
  evidence item is wrong; that would require treating evidence as assumptions and enlarging the
  environments.
* **One named framework per graph.** Framework axioms that are themselves in question must be modelled
  as assumptions. `verified`, acceptance and certificates are inputs; this module checks neither
  certificates (K5) nor capabilities (K1).
* **UNDER_REVIEW can be triggered by any pending item.** The kernel must restrict who may submit
  pending refutations, otherwise they become a denial-of-service lever. Exposure-flag clearing is
  permanent for each (target, source) pair. `replay` needs the original configuration (framework,
  cap, admissible methods).
* **Belief model scope.** H is binary. `sens`, `fpr` and `ρ` are inputs; ρ is not estimated here.
  Only two dependence structures are implemented, and each is badly miscalibrated on data generated
  by the other (table above), so choosing the model is itself a source of error.
* **Simulation scope.** All simulations are synthetic: one group of 3–5 verifiers per item, fixed
  sens and fpr, exact certificates, and certification of a uniformly random subset. If certificate
  availability depends on truth or on the verdict, for example because proofs are easier to find for
  true statements, the certificate-only base rate and `P(H|verdict)` are biased. No real-model data
  were used, and nothing here is a real-world calibration claim.
