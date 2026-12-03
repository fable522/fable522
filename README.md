# Q-MP research kernel — research package and decision (D12)

**Verdict: CONDITIONAL GO** for one named next experiment (§5), **NO-GO for freezing a production core.**
Mandatory gates G5 (comparative, incomplete), G9 (real-world bridge) and G10 (independent challenge: critical
findings partly open) are unresolved. Frozen benchmark: commit `f76e9f85` (`results/freeze.txt`).

## 1. What was built (evidence label in brackets)
* **Measurement instrument** `qmp/bench`: synthetic research-allocation world (`docs/spec/world_model.md`),
  keyed common random numbers, event-driven simulator, policies isolated in spawned uid-65534 processes.
  The simulator matches an independently written exact solver (different provider, spec-only) on 64 tiny worlds to
  4.6e-14 [TESTED].
* **A provable ceiling instead of V3's invalid "clairvoyant oracle"**: Lagrangian + information-relaxation bound,
  Theorem 1 in `docs/03_math_spec.md` [PROVEN under A1–A4; repaired after review]. Never below the exact optimum
  on 64 tiny worlds (mean slack 1.57×) [TESTED]; no family-level violation in 2,100+ evaluated worlds [TESTED].
* **18 contestants** over one guarded interface (`docs/04_candidates.md`), including the new **LIX** allocator
  (shadow prices from the dual, Gittins-type index, joint premise value-of-information, verifier blind-spot
  posteriors, commitment reserve) and four ablations.
* **Kernel contracts**: TLA+ model of ledger/leases/fencing, 5 exhaustive TLC runs (36k–182k states) showing the
  finishing reserve prevents verification deadlock and that clipping invoices or dropping generation fencing
  break the books / allow duplicate publication [MODEL-CHECKED] (`docs/formal_notes.md`); grounded ATMS-style
  support semantics with retraction/restoration, 1,500 random graphs vs brute force [TESTED]
  (`docs/epistemic_notes.md`). An event-sourced SQLite kernel (`qmp/kernel`) was written by a sub-agent that was
  cancelled before reporting; a 4-minute capped run of its suite passed every test it reached (~85 tests, ~70%
  of the suite); the rest and a code review are still to do [OPEN].

**Remaining work, with commands and the gate register: `docs/NEXT_STEPS.md`.**

## 2. Comparative results (pre-registered protocol `docs/02_protocol.md`; 7 of 12 public families completed)
Competitive ratio CR = mean score / mean proven ceiling, n = 300 paired worlds per family
(`results/analysis/summary_F01_F02_F03_F04_F05_F06_F07.json`) [MEASURED-SYNTHETIC]:

| family | LIX | best competitor | ΔCR [95% CI] |
|---|---|---|---|
| F01 central | 0.568 | MARKET 0.526 | +0.042 [+0.012, +0.074] (Holm-significant) |
| F02 cheap independent | 0.937 | QD_NICHE 0.900 | +0.037 [−0.003, +0.077] |
| F03 deep chains | 0.410 | FIFO 0.472 | **−0.061** [−0.143, +0.019] (loss) |
| F04 deceptive rare values | 0.395 | GREEDY 0.370 | +0.025 [−0.019, +0.069] |
| F05 shared false premises | 0.546 | VOI_MYOPIC 0.491 | +0.055 [+0.016, +0.097] (Holm-significant) |
| F06 correlated errors | 0.309 | VOI_MYOPIC 0.276 | +0.032 [−0.001, +0.068] |
| F07 nonstationary models | 0.528 | VOI_MYOPIC 0.495 | +0.033 [−0.002, +0.068] |

* Headline gap closure vs the best fixed competitor (VOI_MYOPIC): **8.2% [5.1%, 11.3%]** of the remaining gap to
  the ceiling. Worst-family shortfall: LIX 0.061 vs 0.075 (CI includes 0). Not the hoped-for large improvement.
* Against naive designs the differences are large (e.g. F05: LIX 0.546 vs FIFO −0.010; F06: 0.309 vs V1_RULES
  −0.045), but those are not strong baselines.
* On tiny worlds with the exact optimum (no sampling noise; corrected after a re-check against the frozen code,
  `docs/05_validation.md`): LIX reaches 85.7% of OPT vs 75.2% for the best competitor, i.e. 42% less regret
  [TESTED]. The no-probe ablation reaches 94.7% (79% less regret; exploratory, an ablation, 64 one-slot worlds
  only) — LIX's probing hurts there, while removing it costs 0.27 CR in F05.
* Rare results: LIX captures a top-value result in 52.4% of worlds that contain one vs 41.9% for the
  exploration-first reference [MEASURED-SYNTHETIC]. Control spend in F02: 0.21% of budget.
* Not run (stopped at wrap-up): F08–F12, sealed H1, adversarial H2 evaluation worlds, control-free sensitivity.

## 3. The decisive pitfall: calibration
An independent designer (xAI model) built adversarial family H2 after the freeze: the published model card
understates the cheap model's flaw rate (5% stated, 48% actual) and machine verifiers share the blind spot. On 40
design worlds LIX scores −34.9 while STRONG (always buys the best-advertised model) scores +12.3. A post-hoc
gold-audit calibration variant (`qmp/bench/lix_cal.py`, not frozen) improves LIX to −20.2 — still far behind
[MEASURED-SYNTHETIC, exploratory]. Model-based allocation is only as good as its calibration.

## 4. Real models
Verification pilot with 6 models from 5 providers (`docs/06_real_model_pilot.md`) [MEASURED-REAL, small n]:
round 1 at ceiling (all correct); in round 2 two models from different providers accepted the **same** four flawed
derivations — joint false acceptance 17.4% vs 3.8% under independence (φ = 0.87, 23 invalid items). Tool
abstention was self-reported. No real-model research workflow was run; simulator-ranking transfer is untested.

## 5. Independent review and next experiment
`docs/11_independent_review.md` (OpenAI model) reproduced all ratios for F01–F06 and found: three constructed
counterexamples to the bound as written/implemented (all repaired in v1.0.2; none triggered by evaluated families;
saved bounds bit-identical; regression tests added); **public evaluation keys derivable from policy inputs**
(no contestant uses them — verified by inspection — but isolation is incomplete; fix for v1.1); VOI baseline
cannot accept passes at the horizon; incomplete registered inference.
**Next experiment (CONDITIONAL GO):** QMP-BENCH-1.1 with secret-keyed public worlds, completion of F08–F12/H1/H2
and control-free runs, then a calibration-first allocator evaluated on a *new* adversarial family, and a
real-model held-out pilot on generated mathematical worlds with program ground truth.

## 6. Invariants, policies, removed mechanisms; what can be frozen (first version, partial evidence)
* **Necessary invariants (keep in the kernel):** reserve before dispatch plus a finishing reserve for
  verification (without it a verification deadlock is reachable — model-checked); settle to the actual charge,
  never clip (clipping loses liabilities — model-checked); generation fencing with an immutable input snapshot
  (without it two results publish for one task version — model-checked); grounded AND/OR support with retraction
  and restoration (tested against brute force); acceptance only through an evidence contract; hidden truth
  structurally isolated from policies; calibration only from independent certificates, never from the
  controller's own labels (simulation and adversarial family H2).
* **Replaceable policies:** everything that ranks, probes, routes or chooses verification. LIX is one policy, not
  the kernel. No policy dominates: the plain queue wins deep chains (F03); the cautious STRONG rule wins when
  published error rates are wrong (H2 design worlds).
* **Not retained as defaults:** V1-style probe ranking by cost at risk without probabilities (V1_RULES is below LIX
  in 6 of 7 families and negative in F06); treating agreement between models as independent evidence (pilot and
  simulations); V3-style "clairvoyant oracle" normalisation (replaced by a proven ceiling). LIX's own probing rule
  is not uniformly beneficial (helps F05, hurts tiny worlds) and stays a tunable policy component.
* **Safe to freeze now:** nothing for production. The invariants above and the interface shape (observations in,
  proposed actions out, kernel admits and accounts) are suitable as *draft* contracts for the next experiment.
* **Must stay configurable:** allocation policy and all its parameters, verification strategy, evidence contracts
  per domain, resource dimensions and limits, model/verifier cards.
* **Changes that reopen approval:** ledger or fencing semantics, support semantics, acceptance contracts,
  benchmark version, scoring or ceiling.
* Caveats recorded after a second cross-check (`docs/NEXT_STEPS.md` §J): the F01–F07 evaluation did not run from a
  single pinned commit (three logged, non-behavioural patches landed during the run); no literature search was
  run, prior-art references are from memory.

## Index
D01 registers `docs/01_registers.md` · D02 V3 audit (exact source not supplied; analogues) `docs/01_registers.md` ·
D03 `docs/03_math_spec.md` · D04 `docs/04_candidates.md` · D05 `docs/02_protocol.md` · D06 `qmp/bench`,
`tests/bench` · D07 `results/analysis/` · D08 kernel `qmp/kernel` (unverified), `qmp/epistemic` · D09
`formal/`, `tests/` · D10 `docs/06_real_model_pilot.md` · D11 `docs/11_independent_review.md`.
Reproduce: `python -m venv .venv && .venv/bin/pip install -r requirements.txt`, then `scripts/tune.py`,
`scripts/eval.py F01,...,F12 300 1`, `scripts/analyze.py F01,...`.
