# Validation of the measurement instrument (referenced by docs/03_math_spec.md §6)

All numbers below come from files in this package; labels per the mandate.

## Tiny worlds against an independent exact solver [TESTED]
64 tiny worlds (`tests/reference/tiny_worlds/`) solved by an exact belief-MDP solver written by a different model
(OpenAI) from the specification only, without reading the simulator (`qmp/reference/`, 87 passing tests,
`docs/reference_notes.md`). The simulator's exact policy values were computed by exhaustive enumeration of its own
keyed randomness (`qmp/bench/tiny.py`, `scripts/validate_tiny.py`; results `results/validation/tiny_exact.json`,
`tiny_exact_ref.json`; check `scripts/check_tiny.py`).

| check | result |
|---|---|
| simulator vs independent solver, REF_FIFO | max abs difference 4.6e-14 |
| simulator vs independent solver, REF_PROBEFIRST | max abs difference 4.1e-14 |
| ceiling ≥ exact optimum, all 64 worlds | 0 violations; mean optimum 1.133, mean ceiling 1.781 (ratio 1.57) |
| every candidate's exact value ≤ exact optimum | 0 violations (19 policies) |

**Correction (second cross-check).** The process that produced `tiny_exact.json` started at ~20:25 UTC, before
the last three pre-freeze changes to LIX (patches p007–p009), so its values for the LIX variants describe an
earlier build. Re-computed with the frozen code (`scripts/recheck_tiny_lix.py`, `results/validation/recheck_*.json`;
no value exceeds the optimum):

| policy | frozen code | earlier build (recorded) | worlds that changed |
|---|---|---|---|
| LIX | **0.857** of optimum | 0.868 | 4 of 64 (all lower or equal) |
| LIX_NOPROBE | **0.947** of optimum | 0.957 | 5 of 64 |
| LIX_FIXVER, LIX_NOPRICE, LIX_NOCOMMIT | not re-computed | 0.729, 0.756, 0.868 | unknown |

Best non-LIX candidate: STRONG, 0.752 of optimum. Regret (distance to the optimum) relative to STRONG: frozen LIX
−42.1%; LIX_NOPROBE −78.6%. The last three pre-freeze changes, made to help large worlds on development seeds,
slightly lowered LIX on tiny worlds. LIX's results on tiny worlds were first seen after the freeze (the validation
log was empty until 21:30 UTC), so tiny worlds did not shape LIX. LIX_NOPROBE is an ablation, not the
pre-registered primary policy, and removing probing costs 0.27 competitive ratio in family F05; the 78.6% figure is
exploratory and holds only for these 64 one-slot worlds.

Exact value as a fraction of the optimum for the other candidates (ratio of means over the 64 worlds; unchanged,
their code did not change): STRONG 0.752, SINGLE_AGENT 0.676, GREEDY 0.676,
COORDINATOR 0.599, MARKET 0.586, QD_NICHE 0.578, HYBRID 0.540, VOI_MYOPIC 0.511, BLACKBOARD 0.492, FIFO 0.468,
V1_RULES 0.460, BANDIT_SH 0.459, REF_PROBEFIRST 0.450. (Tiny worlds use one slot, no faults, no hidden
dependencies; they validate semantics, not the large-world ranking.)

Caveat: the tiny-world ceilings were computed before bound revision 1.0.2. The revision changes only (a) verifier
charges when latent cards override public ones — tiny worlds have none — and (b) lattice merging under exact
instead of approximate equality of signal tables; the values were not re-computed.

## Large worlds [TESTED]
* P8 (mean score minus ceiling not significantly positive, one-sided 99%): no violation for any policy in F01–F07
  (`results/analysis/summary_F01_F02_F03_F04_F05_F06_F07.json`).
* After bound revision 1.0.2, re-computed ceilings for sampled evaluation worlds of F01, F03–F06 are identical to
  the saved ones (`scripts/check_ub_unchanged.py`: max difference 0).
* Instrument tests `tests/bench/` (30 tests): no latent field reaches any policy in any family; isolated policy
  process runs as uid 65534 and cannot read parent memory or the seal secret; a hostile policy cannot exceed the
  budget or accept without a pass; 1,000 recorded runs replay every decision exactly; three bound-counterexample
  regressions from the independent review.
* Independent reproduction of all F01–F06 competitive ratios by the reviewer (`docs/11_independent_review.md`).

## Not validated
Bound tightness in large worlds; that the synthetic worlds resemble real research; isolation against a malicious
policy that derives world keys from public inputs (open finding B1 in `docs/NEXT_STEPS.md`).
