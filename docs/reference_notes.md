# Tiny-world exact reference

Run from the repository root:

```sh
.venv/bin/python -m qmp.reference.tiny_gen
.venv/bin/python -m qmp.reference.run_all
.venv/bin/python -m pytest -q -s tests/reference/test_exact.py
```

The generator writes 64 Section 9 worlds using seed 932814. The fixtures include
all three direction and premise counts, both class and model counts, 15
three-stage directions, 32 worlds with shared claims, and 25 with nonzero reload.
Verifier profiles include same-family machines, different-family machines, a
machine and a human, and single-verifier worlds. Both resources can bind:
relaxing only the budget of `tw-0011` to 20 increases OPT from 0 to 0.012319;
relaxing only the deadline of `tw-0010` to 8 increases it from 0.118475 to 0.159302.

## Exact recursion

A memoized decision state stores remaining ticks and credits, the single slot's
work context, stage counts per direction and model, signal counts per claim,
stage and bit, each premise's certificate or inconclusive count, and pass/fail
counts per direction and verifier. Counts suffice because stage signals are
conditionally independent and a direction's flaw distribution depends only on
which models were used, not their order. Given a fixed observed history, the
policy's action choices supply no additional likelihood.

- **Classes.** For each claim, multiply the class prior by the Bernoulli
  likelihood of all its signals, including signals from different directions
  for the same claim, and normalize. The resulting class belief is independent
  of the validity belief given the history.
- **Validity.** Enumerate premise-truth vectors `z`. For a direction with
  model counts `n_m`, the clean probability is `prod_m (1-eps_m)^n_m`.
  Its complement is split once into common-mode and non-common-mode mass.
  The clean mass goes to valid if all premises hold, otherwise to
  premise-invalid. For each type, multiply by the likelihood of the recorded
  checks. Independent draws contribute Bernoulli factors. A machine check on
  a shared uniform sets an upper bound at its threshold for a pass, or a
  lower bound for a fail. The intersection length is the likelihood: one
  interval across **all** machines for a common-mode flaw, one per machine
  family for premise-invalidity. Human checks contribute independent factors
  to both types. Types with inconsistent intervals have zero mass.
- **Premises.** For each `z`, multiply its prior by each probe-record
  likelihood and by each direction's verification likelihood summed over its
  types. These weights give the posterior over truth vectors. Conditional
  on `z` and observations, directions' validity is independent, with
  probabilities found by normalizing their type masses. A certificate fixes
  truth, so inconclusive evidence on that same premise can then be dropped
  as a common factor.
- **Transitions.** WORK branches on the predictive class-mixture signal,
  increments the selected model count, and charges the reload surcharge only
  if the previous action did not work on the same direction. PROBE branches
  via the truth posterior and `r,s`; either certificate ends probing that
  premise. VERIFY branches by the ratio of verification-and-probe evidence
  after and before appending the outcome. All actions debit cost and duration;
  zero-probability branches are skipped.

Only complete directions with a recorded pass are eligible at STOP. For a
candidate accepted subset for a claim, conditional on `z`, let `b_d` be
the validity probability for direction `d`. The probability `a` of any
valid result is `1 - prod_d(1-b_d)`, the expected duplicate count is
`sum_d b_d - a`, and the expected invalid count is `sum_d (1-b_d)`.
The terminal expected score is the posterior mean claim value times `a`,
less the expected penalties, averaged over `z`. Expected score is additive
across claims, so STOP maximizes separately over eligible subsets for each
claim, including the empty subset.

```text
OPT(x) = max(STOP_score(x), max over admissible a of sum_y P(y | x, a) OPT(x_after_a_y))
```

Every timed action strictly decreases remaining time. The reference policies
instead evaluate just their prescribed action (or skip it if inadmissible),
and score all passes at termination rather than optimizing the acceptance
subset.

## Spec readings and limitations

- **Horizon boundary (§5):** admission permits an action finishing exactly at
  `T`. Its completion is processed at that tick and its observations can
  affect instantaneous terminal acceptance. “In flight at T” means an action
  not yet completed, not one completing at T.
- **Availability, idle time and caps (§§2, 8–9):** §8 excludes price changes
  but does not explicitly exclude static availability windows; §9 has no
  window fields and the action set has no WAIT. Models are always available
  in this reference. Timed actions must have positive integer duration;
  zero-duration repeated actions could destroy the finite recursion.
  `human_cap` is omitted/unbounded in §9. If supplied, it must be large
  enough not to bind even if every remaining tick were spent verifying.
- **Locality (§§3.2, 5):** all timed actions use the single worker. Either
  PROBE or VERIFY, or WORK on a different direction, breaks locality. A
  switch of model alone does not break consecutive work on the same direction.
- **Prior and randomness (§§2–4, 7–9):** §9 supplies neither sealed latent
  parameter overrides nor one fixed world key. This computes the expectation
  under the supplied nominal law, not the score of a particular hash draw.
  The keyed values are treated as the Bernoulli and uniform laws of §§3–4.
  Common-mode is sampled once given any stage flaw; a flaw takes precedence
  over false premises. The machine's family is not used for the common-mode
  interval and never couples human checks.
- **Reference ordering and acceptance (§8):** direction/premise IDs determine
  order; the model/verifier tie-break is the zero-based JSON list position.
  Terminal scoring for a reference policy preserves its mandatory acceptance
  of passes, even negative-value ones. For OPT a later fail does not erase a
  recorded pass.
- **Numerics and scaling:** costs use integer units from the input decimals,
  so decimal budget equality needs no epsilon. Probabilities and expectations
  use float64, with separate likelihoods for each response and `math.fsum`
  for sums. There is no sampling or belief discretization in the solver;
  floating-point rounding still applies. The number of states grows quickly
  with the horizon, action count, and number of premises. It is not intended
  for large horizons, unavailable models, sealed misspecification, or the
  non-tiny parallel model.

## Checks and measured results

Hand-derived tests cover one-stage reward/penalty trade-offs (including exact
budget/deadline admission), stage and shared-claim signals, mixed models,
repeated and cross-method verifier evidence, human independence, probe
certificates and repeated inconclusives, reload, and both shared-premise and
independent duplicate routes. There were 87 passing tests, and the maximum
absolute discrepancy from the closed-form score calculations was
`2.22e-16`. All 64 recomputed optima were invariant to
reversing direction-ID order within `1e-12` and dominated both references.
The independent forward REF_FIFO simulation used 65,536 trials per world.
All estimates were within three standard errors; the largest standardized
error was 2.3944 (tw-0046) and the largest absolute error was 0.023003
(tw-0062).

| Policy | Mean | Median | Min | Max |
|---|---:|---:|---:|---:|
| OPT | 1.133264 | 0.648413 | 0 | 5.650151 |
| REF_FIFO | 0.530602 | 0.276537 | -0.975848 | 3.387973 |
| REF_PROBEFIRST | 0.510467 | 0.192498 | -0.628461 | 3.244802 |

OPT strictly improved on FIFO in 56 worlds and PROBEFIRST in 58 (tolerance
`1e-12`). The saved run took 12.08 s in total (median 10.3 ms; slowest
3.08 s, tw-0041), including both references. The OPT search visited 360,703
distinct decision states across the run (median 614, max 82,924). These
counts include terminal states but exclude caches for the policy evaluations
and posterior helpers. Times are machine- and load-dependent.
