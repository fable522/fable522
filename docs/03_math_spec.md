# D03 — Mathematical specification (benchmark objective, bound, policy, support semantics)

Evidence labels follow the mandate (§0.2). "Model" below always means the synthetic world model of
`docs/spec/world_model.md` (QMP-BENCH-1); nothing here is a claim about real research.

## 1. Decision problem

State, actions and dynamics are those of world_model.md §§2–6. A *policy* π maps the public history (init message
and observation events) to actions; it is *non-anticipating*: its action at time t is measurable w.r.t. the
public history up to t. The objective is

    maximise  E[S_π]   subject to (almost surely)  Σ charges ≤ B,  Σ busy slot-time ≤ W·T,  t+dur ≤ T,
              verifier-slot / human limits, admission contract (≥ 1 pass before acceptance)

with S the evaluator score of §6 (value of distinct valid accepted claims minus penalties). Money is a
constraint, not a term of S: unspent budget has no value. (This corrected a defect in our own first baselines,
which required expected value > credit cost at an implicit 1:1 exchange rate — `TESTED`, see results/dev logs.)

## 2. Theorem 1 — a rigorous upper bound valid for every policy  [`PROVEN` under assumptions A1–A3]

**Assumptions.** A1: keyed draws `H(key,label)` are independent Uniform[0,1) (random-oracle idealisation of
SHA-256). A2: the simulator implements world_model.md (checked against an independent exact solver on tiny
worlds, §6). A3: all costs, durations, values and penalties are non-negative; fault < 1; β_v < 1. A4: the bound is
stated conditional on the public structure of the world (directions, premises, priors), which is drawn
independently of the latent variables, and holds exactly in real arithmetic; the floating-point implementation is
valid up to rounding (observed ≤ 3e-16 on tight cases) and the environment's admission tolerance (1e-9 credits).
*Revision 1.0.2 (after independent review, docs/11):* stage-1 time of a shared-subtask arm is min(d_min, 1)/(1−f)
(a copied stage takes one tick); verifier charges/durations in the bound use the minimum of the public and latent
cards (admission uses the public card); the lattice merge requires exactly constant θ. The review's three
counterexamples are regression tests (`tests/bench/test_bound_regressions.py`); none is triggered by any
evaluated family (re-computed bounds of sampled evaluation worlds are bit-identical).

**Revealed information ξ.** z (premise truths), S_true, latent children, the classes of claims with ≥ 2 routes,
and the shared-subtask flaw uniforms `H(key,('flawsub',s))`.

**Relaxed single-arm problem for direction d.** Dominated model: c_min = min over models and over the public
price schedule, d_min = min duration, e_min = min over models and over the latent flaw-rate schedule. Arm d is
*feasible* iff premOK(d)=1 (under ξ), K_d·d_min + min_v dur_v ≤ T, and (if it has a shared subtask s)
H(key,('flawsub',s)) ≥ e_min. A feasible arm passes through K_d stages (stage cost c_min/(1−f), time
d_min/(1−f); stage 1 of a subtask arm costs min(c_min, reuse_cost)/(1−f)), observes signal o_j ~ Bern(θ[c][j−1])
after each stage, may stop at any stage boundary, and at completion learns its validity type. A valid result can
be verified with any verifier until it passes and is then worth v[c]; invalid results are worth 0. (Stage-1 time
of a subtask arm: min(d_min, 1)/(1−f).) With prices
λ, μ ≥ 0 the per-attempt verification charge is (λc_v + μt_v)/(1−f) and the expected charge until a pass is
κ(λ,μ) = min_v (λc_v + μt_v)/((1−f)(1−β_v)). Let W_d(λ,μ;ξ) be the optimal expected value of
reward − λ·money − μ·time of this single-arm problem (0 for infeasible arms).

**Theorem 1.** For every non-anticipating policy π and every measurable λ(ξ), μ(ξ) ≥ 0,

    E[S_π] ≤ E_ξ[ λ(ξ)·B + μ(ξ)·W·T + Σ_d W_d(λ(ξ), μ(ξ); ξ) ].

*Proof.* Fix ξ; all statements are conditional on ξ.
(i) *Score domination.* S_π ≤ Σ_d R_d with R_d = v[c(d)]·1{d accepted and valid}: penalties are non-negative and
counting a claim's value once per accepted valid route can only over-count.
(ii) *Pathwise relaxation.* Under the keyed coupling, the flaw at stage j of d is 1{H(key,('flaw',d,j)) < e_m}
for the model m used (or the subtask uniform for stage 1 of a subtask arm). Since e_min ≤ e_m for every model and
time, the relaxed flaw indicator 1{H < e_min} is ≤ the real one pathwise, so valid(d) ⇒ valid'(d) (relaxed
validity) and R_d ≤ R'_d := v[c(d)]·1{d accepted and valid'(d)}. Real charges and durations of arm d are ≥ the
dominated ones pathwise, except for the fault surcharge: the relaxed per-stage charge c/(1−f) is the *expected*
charge until success, so the comparison in (iv) is made in expectation (the per-arm problem is stationary after a
fault, hence the expected cost of completing a stage is exactly c/(1−f) for any policy that keeps retrying, and any
other behaviour after a fault is available to the relaxed arm as well). Arms that are infeasible have R_d = 0 for every real policy (a false premise makes every
result invalid; an arm that cannot finish before T cannot be accepted; a flawed shared stage 1 makes every route
through it invalid).
(iii) *Lagrangian.* Let C_d, D_d be π's real money and slot-time spent on arm d (work and verification). Almost
surely Σ_d C_d ≤ B and Σ_d D_d ≤ W·T (probes, control charges and idle time only add to the left-hand totals).
Hence for λ, μ ≥ 0: E[Σ R_d] ≤ λB + μWT + Σ_d E[R_d − λC_d − μD_d].
(iv) *Decomposition.* Given ξ, the random variables local to arm d (its class if single-route, its signal, flaw,
common-mode, verifier and fault draws) are independent of those of other arms (A1). Construct a randomised
single-arm policy σ_d that simulates all other arms with fresh independent randomness and the revealed ξ, follows
π's work decisions on d using the dominated model (signals do not depend on the model, so the trajectory of
decisions is reproduced), and at completion uses the optimal terminal rule given the revealed type. The relaxed
terminal rule is optimal among all verification/acceptance behaviours (given a valid result, attempts are
stationary, so verifying with the verifier of minimum expected charge per success until it passes, or not at
all, is optimal; given an invalid result no positive reward exists). Therefore
E[R_d − λC_d − μD_d] under π ≤ E[R'_d − λC'_d − μD'_d] under σ_d ≤ W_d(λ,μ;ξ), the last inequality because
a randomised policy is a mixture of deterministic ones.
(v) Summing over d and taking expectation over ξ proves the claim. ∎

**Computation.** W_d is computed exactly by backward induction over the signal tree (`armdp.backward` with
`ub_terminal`): stopping is available at every stage boundary; after a fault the state is unchanged, so retrying
until success has expected cost c/(1−f). The bound reported is the minimum over evaluated grid points; any
evaluated point is a valid bound (optimisation error can only loosen the bound).

**Lemma 1 (lattice merge is exact)** [`PROVEN`]. If θ[:,j] is constant for j ≥ k, every history with s ones among
the next i stages has per-path weight π⊙θ^s(1−θ)^{i−s}; the per-path recursion depends only on this weight
vector, so histories with equal (i,s) have equal values and can be merged (tree width 2^i → i+1).

**What Theorem 1 does not say.** It bounds E over the world distribution, not each world: per-world ratios
U_π/UB can exceed 1 and are never clipped. It is generous (information relaxation, expected-resource
relaxation, per-route over-counting); its tightness is measured, not assumed (§6). Measured gaps to UB therefore
over-state true regret.

## 3. Primary metrics (definitions; pre-registered in D05)

* Family competitive ratio `CR_F(π) = E_F[S_π] / E_F[UB]` (ratio of expectations over the family's worlds).
* Normalised regret `R_F(π) = 1 − CR_F(π)` (gap to the certified ceiling; includes the bound's slack).
* Gap closure vs the best competitor `GC_F = (R_F(b*) − R_F(LIX)) / R_F(b*)`, b* = best non-LIX candidate in F
  (selected on the evaluation data itself, which biases b* upward, i.e. against LIX).
* Worst-family regret relative to the per-family best: `MR(π) = max_F (max_π' CR_F(π') − CR_F(π))`.

## 4. LIX — what is exact and what is approximate

| Component | Status |
|---|---|
| Per-direction DP over its signal tree with stopping, best single model for the remaining stages, best verification strategy among {single, ordered pair}, under the policy's nominal model | exact DP for that restricted single-arm problem (`DERIVED`) |
| Shadow prices from the expected-resource Lagrangian over a grid | approximation (grid; assumes arms independent; ignores shared-premise coupling) (`HYPOTHESIS` that it helps — tested by ablation LIX_NOPRICE) |
| Fair-charge index g_d = sup{a: W_d(a·λ*, a·μ*) > 0} | Gittins-type index for the priced problem; not proven optimal for the multi-arm budgeted problem (`HYPOTHESIS`) |
| Premise EVSI with priced continuation values | one-step lookahead on the premise; exact Bayes for the premise; joint across all dependants. EVSI ≥ 0 by convexity of W_d in the premise probability and the martingale property of the posterior (`PROVEN`, Prop. 2) |
| Verification: exact type posterior incl. comonotone blind spots; depth-2 lookahead | exact posterior under the nominal model (`DERIVED`); lookahead depth is a heuristic |
| Empirical-Bayes premise calibration | leave-one-out hierarchical logit shift; protects against prior misspecification (`HYPOTHESIS`, tested in sealed regimes) |

**Proposition 2 (non-negative joint value of a premise check)** [`PROVEN`]. For a direction d depending on
premise p, d's premise factor is affine in q_p, and for any fixed single-arm policy the expected priced value is
affine in the premise factor; W_d is a supremum of affine functions, hence convex in q_p. A probe outcome y gives
a posterior q'(y) with E_y[q'(y)] = q_p. By Jensen, E_y[Σ_d W_d(q'(y))] ≥ Σ_d W_d(q_p). ∎ The value is computed
jointly over all dependants of p (overlapping exposures are not added separately).

## 5. Support semantics (kernel K6)

Implemented in `qmp/epistemic` (see `docs/epistemic_notes.md` for definitions, proofs and tests): ATMS-style
labels (sets of minimal assumption environments) computed as a least fixed point over typed justifications;
AND inside a justification, OR across justifications; a node is ESTABLISHED iff ∅ is in its label, CONDITIONAL iff
its label is non-empty and contains only consistent non-empty environments, UNSUPPORTED iff its label is empty,
REFUTED/CONFLICTING from established negations. Because labels are a least fixed point built from grounded leaves,
a cycle without a grounded entry contributes nothing (no circular self-support).

## 6. Validation of the instrument

* Tiny worlds: an independent exact belief-MDP solver (written by a different model from the specification only,
  without access to the simulator) computes OPT and the exact values of two fully specified reference policies.
  Checks: simulator value of each reference policy (exact enumeration) = solver value; UB ≥ OPT ≥ value of every
  candidate policy. Results in `docs/05_validation.md`.
* Large worlds: for every policy and family, the paired mean of S_π − UB must not be significantly positive.
