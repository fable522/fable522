# D01 — Source, assumption/decision, traceability and unresolved-question registers

## Source register (hashes in `sources/SHA256SUMS`, retrieved 2026-12-03T19:52Z)

| Source | Status | Evidence impact |
|---|---|---|
| Mandate (`sources/mandate.md`) | preserved, sha256 `5337ae85…4c94135` | governing document |
| V1 `LLM_Research_Core_RU*.md` | **not supplied, not found** | no V1 audit claims are made; V1 represented only by the V1_RULES re-implementation built from the mandate's description |
| V3 Python source | **not supplied, not found** (web search returned nothing) | V3-01…22 cannot be reproduced against the exact source; each is mapped to an independent defect-class analogue below (`OPEN` for exact-source audit) |
| Viktor pages (audit, candidates, protocol) | HTML snapshots preserved | owner later said to disregard them; used only as context for the 12-family list and charter numbers; no claim depends on them |
| Gemini share | sign-in shell only (`gemini_share_followed.txt`) | contents unknown; nothing reconstructed |
| `Research_Harness_Architecture_RU.docx` | not supplied | none |

## Assumptions and decisions (ID | detail | choice | rationale | sensitivity / reversibility)

| ID | Ambiguity / decision | Selected default | Rationale | Sensitivity |
|---|---|---|---|---|
| A1 | Implementation language | Python 3.12 + numpy; TLA+ (TLC 1.8) for the formal model; SQLite for durability | mandate default; available locally | reversible |
| A2 | Research world model | synthetic allocation world (docs/spec/world_model.md) | measurement instrument must exist before candidates | results are MEASURED-SYNTHETIC only |
| A3 | Money in the objective | budget is a constraint, not a cost term | unspent budget has no scientific value | our first baselines wrongly used a 1:1 exchange rate (fixed during dev) |
| A4 | Score normalisation | ratio of expectations to a *proven* upper bound (not random=0/oracle=1) | V3's oracle was not a valid ceiling; Theorem 1 is | bound slack (≈1.57× OPT on tiny worlds) makes ratios conservative |
| A5 | Policy information | all candidates get the nominal public card; latent overrides only in sealed families | equal access | Bayesian candidates are fragile to card errors (H2) |
| A6 | Isolation | policies in spawned child processes with uid 65534 | structural, testable | same-host OS isolation; not a security boundary against kernel exploits |
| A7 | Tuning | ≤12 configs × 48 tuning worlds per candidate | compute; equal across candidates | Viktor's 200 settings not used (reduced, declared) |
| A8 | Sample sizes | n = 300 per family | precision analysis in D05 §6 | non-inferiority at 0.02 may be undecidable in heavy-tailed families |
| A9 | Sealed families | designed by an independent model (xAI grok-4.7) after the freeze; H1 blind, H2 adversarial | independence of design | the author generated the seal secret (procedural seal) |
| A10 | Real-model bridge | small verification pilot using platform-funded subagents of 6 models / 5 providers | only authorised model access available; no API keys configured | tool-use abstention is self-reported, not enforced |

### Development decision log (dev / smoke streams only; before the freeze)
1. Baselines: rank by value per cost instead of requiring value > cost (A3).
2. LIX: refuted-premise hard drop removed (Bayesian premise factor handles spurious declarations).
3. LIX: cache key includes claim-level signals and feasibility flags (stale-cache defect).
4. LIX: margin fill — at the dual price identical arms are all marginal; without fill LIX left budget unspent (F02 CR 0.63 → 1.18 on 24 dev worlds).
5. LIX: completed candidates are deferred, not dropped, when verification is not worth it at current prices.
6. LIX: commitment reserve uses the *expected* remaining spend under each arm's own priced policy (full-cost reserve starved exploration in F10).
7. LIX: queue-aware feasibility for new starts (verifier bottleneck in F12).
8. LIX: marginal arms choose their model at their own fair price (zero-price choice bought the strong model).
Residual dev evidence: simpler LIX variants beat the final design in F10 and F12 on dev seeds (reported as limitations).

### Post-freeze changes (all logged)
* v1.0.1: `PolicyState` ignores rejections/issues for invented ids (found by the hostile-policy test). Affects only
  invalid-id code paths no contestant issues; isolated children spawned after the patch loaded it mid-evaluation.
* `runner.py`: registry addition of the post-hoc candidate LIX_CAL (does not change any frozen contestant).
* v1.0.2 (21:44 UTC, during the last chunks of F07): bound repairs in `armdp.py`/`bounds.py` after the independent
  review. `armdp.py` is also imported by LIX; the change (exact instead of approximate equality when merging the
  signal tree) cannot alter LIX's decisions in the public families, whose signal tables are exactly constant or
  clearly non-constant, but it means **the F01–F07 evaluation did not run from one pinned commit**: isolated policy
  processes import the code on disk when each 50-world chunk starts (v1.0.1 from F03 on, the LIX_CAL registry
  line from F04 on, v1.0.2 for the end of F07). No contestant's decision rule was edited after the freeze, but a
  clean re-run from a pinned commit is required before the numbers are treated as final.
* The exact tiny-world values of the LIX variants in `results/validation/tiny_exact.json` were computed by a
  process started at ~20:25 UTC, i.e. with the LIX code *before* its last three pre-freeze changes (patches
  p007–p009); see `docs/05_validation.md` for the re-check against the frozen code.

## Traceability: mandate V3 targets → evidence in this package

| ID | Exact-source audit | Independent defect-class evidence |
|---|---|---|
| V3-01 belief double count | OPEN (no source) | `tests/epistemic/test_belief.py` double-count regression (TESTED); posterior 0.9905 vs 0.99999984 |
| V3-02 correlated evidence / ESS | OPEN | `docs/epistemic_notes.md` correlated-verifier calibration study (MEASURED-SYNTHETIC) |
| V3-03 self-generated truth labels | OPEN | self-labelling simulation: est. false-accept 0.136 vs true 0.35 (MEASURED-SYNTHETIC); LIX_CAL uses gold labels only |
| V3-04 settle clipping | OPEN | kernel regression in `tests/kernel/` (kernel notes not delivered; see NEXT_STEPS I.13); TLA+ `ClipOverInvoice` violates NoLostLiability (MODEL-CHECKED) |
| V3-05 speculation lost on timeout | OPEN | kernel regression |
| V3-06 exploration floor abuse | OPEN | kernel regression; floor marking requires an authorised principal |
| V3-07 fixed 35/65 refund | OPEN | kernel regression; TLA+ ProviderFaults |
| V3-08 versions at completion | OPEN | kernel regression; TLA+ `NoGenerationFence` violates AtMostOnePublished (MODEL-CHECKED) |
| V3-09 progress before CAS / leases | OPEN | kernel regression |
| V3-10 cascade / bare independent_support | OPEN | epistemic layer: 1,500 random graphs vs brute force; OR-route and conditional-theorem survival (TESTED) |
| V3-11 verifier reads truth | OPEN | env owns truth; verifier outcomes are keyed draws by validity type; no policy-visible truth (`test_no_latent_fields_reach_policy`) |
| V3-12 hidden-state exposure | OPEN | spawned uid-65534 policy processes; tests that the child cannot read parent memory or the seal secret (TESTED) |
| V3-13 oracle validity | OPEN | Theorem 1 (PROVEN under A1–A3); UB ≥ OPT on 64 independent tiny worlds; P8 on all families (TESTED) |
| V3-14 policy-dependent discovery denominator | OPEN | latent children fixed per world; bound makes all children available from t=0 (relaxation) |
| V3-15 candidate fidelity | OPEN | labels in D04; MCTS not implemented; Vickrey auction implemented with credit-conservation assertion |
| V3-16 compilation fairness | OPEN | procedure compilation not modelled in QMP-BENCH-1 (gap) |
| V3-17 coupled-law ablation | OPEN | independent ablation toggles (LIX_NOPROBE/FIXVER/NOPRICE/NOCOMMIT) |
| V3-18 execution-time semantics | OPEN | model, cost and flaw rate pinned at admission time in `env.py` |
| V3-19 randomness / inference | OPEN | keyed CRN; ratio of expectations; paired bootstrap; Holm |
| V3-20 formality / time claims | OPEN | evidence labels used throughout; simulated ticks are not wall clock |
| V3-21 scope | OPEN | D05 states exactly what ran |
| V3-22 persistence / authority | OPEN | SQLite event-sourced kernel with crash/concurrency tests in `tests/kernel/` (unreviewed; see NEXT_STEPS D1) |

## Unresolved-question register (prioritised)

| QID | Gate | Uncertainty | Discriminating investigation |
|---|---|---|---|
| U1 | G9 | do synthetic rankings transfer to real research workflows? | real-model held-out pilot on generated math worlds with program ground truth (calls through an authorised API) |
| U2 | G5/G7 | robustness of model-based allocation to card misspecification (H2) | calibration-first variants evaluated on a *new* adversarial family designed against them |
| U3 | G9 | real verifier error correlation at research difficulty | harder verification items (pilot rounds were at or near ceiling) |
| U4 | G3 | tightness of the bound in large worlds | tighter relaxations (verification strategy DP, shared-premise coupling) |
| U5 | G4 | distributed multi-node durability | replace SQLite single node; Jepsen-style partition tests |
