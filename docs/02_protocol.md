# D05 — Pre-registered evaluation protocol, QMP-BENCH-1

**Status:** written and frozen *before* any tuning-stream or evaluation-stream run. Freeze = the git commit that
first contains this file; its hash is recorded in `results/freeze.txt`. Development used only the `dev` and
`smoke` world streams (F01–F12, n ≤ 30 per family) and the 64 independent tiny worlds; those runs shaped LIX
(defects found and fixed are listed in `docs/01_registers.md`, decision log). Any change after the freeze creates
benchmark version 1.1 and all affected contestants are re-run; the change history is kept.

## 1. Contestants (all over the same guarded interface)
RANDOM, FIFO, GREEDY, STRONG, SINGLE_AGENT, COORDINATOR (simulated LLM orchestrator), V1_RULES, VOI_MYOPIC,
BANDIT_SH, QD_NICHE, BLACKBOARD, MARKET (Vickrey), HYBRID (A6-like), LIX, and LIX ablations LIX_NOPROBE,
LIX_FIXVER, LIX_NOPRICE, LIX_NOCOMMIT. Ablations reuse LIX's tuned parameters. Not implemented (stated as such):
a genuine MCTS/rollout planner (C6 family); a real-LLM single agent or coordinator (simulated judgement only).

## 2. Equal comparison contract
Same public information (nominal family parameters, structure, observations), same worker/verifier slots, budget,
deadline, admission rules and keyed outcome streams; the same shared bookkeeping (`PolicyState`) and
locality-aware slot choice; control charges by *registered* control type enforced by the environment (code:
`ctrl_code`, LLM: `ctrl_llm`, LLM planner: `ctrl_llm·(1+open/20)`); policies run in a spawned child process with
dropped privileges (uid 65534) that receives only public messages. Tuning budget: each candidate evaluates at most
12 configurations (default + random draws from its declared space, fixed seed) on the `tune` stream, 4 worlds per
public family (48 worlds); selected configuration = maximum equal-family-weight mean of per-family
competitive ratio. Candidates with no declared space run their defaults.

## 3. Families and worlds
* Public F01–F12 (`qmp/bench/families.py` at the freeze commit): `eval` stream indices 0–299 per family.
* H1 (sealed, blind): designed after the freeze by an independent model of a different provider from the
  world-model specification only, **without running any policy**; latent parameters may be misspecified relative
  to the public nominal ones. H2 (adversarial): designed after the freeze by the same independent designer, who
  may run the frozen policies on its own design stream and is asked to make LIX lose. Evaluation worlds for H1/H2:
  indices 0–299 of stream `sealed` keyed with a secret whose SHA-256 commitment is
  `5127438cfbe9d954122e543fc56fa7b7f3160385125b27fb2e50abb6785bb791` (revealed after evaluation). Limitation:
  the author generated the secret; the seal is procedural.

## 4. Metrics (definitions in docs/03_math_spec.md §3)
Per family F: competitive ratio CR_F(π) = mean S / mean UB (UB from Theorem 1); regret R_F = 1 − CR_F;
gap closure GC_F = (R_F(b*) − R_F(LIX)) / R_F(b*), b* = best non-LIX, non-ablation candidate in F on the
evaluation data. Secondary: false acceptances per run, jackpot (top-class) capture rate given availability,
control spend share, budget use, time to first valid result, CPU per decision.

## 5. Pre-registered hypotheses and analyses
* **P1 (robustness, primary):** worst-family shortfall MR(π) = max_F (max_π' CR_F(π') − CR_F(π)) over the 12 public
  families. Claim: MR(LIX) < MR(π) for every competitor π. Uncertainty: paired bootstrap over worlds within each
  family (10,000 resamples), reporting the bootstrap distribution of MR(best competitor) − MR(LIX).
* **P2 (per-family superiority/non-inferiority):** for each family, paired difference ΔCR = CR(LIX) − CR(b*) with a
  95% paired-bootstrap interval, Holm-adjusted across the 12 public families. Superiority if the adjusted lower
  bound > 0; non-inferiority (Viktor-derived margin) if the adjusted lower bound > −0.02; otherwise a declared
  loss/limitation. b* chosen post hoc on evaluation data (biased against LIX).
* **P3 (aggregate gap closure, headline):** GC_all = (R̄(b) − R̄(LIX)) / R̄(b) with R̄ the equal-family-weight
  mean regret over public families and b the single best fixed competitor by mean CR. Reported with bootstrap CI.
  We pre-commit to reporting this number whatever it is; no target value is assumed.
* **P4 (sealed/adversarial):** P2 statistics on H1 and H2 separately; losses reported as limitations.
* **P5 (economy):** LIX control spend share in F02 ≤ 10% (measured bound, not proven); budget used.
* **P6 (rare results):** jackpot capture rate of LIX vs the exploration-first reference BANDIT_SH, margin 0.05
  absolute (non-inferiority), Wilson intervals on pooled public families.
* **P7 (mechanism ablations):** ΔCR(LIX − ablation) per family; a mechanism is retained only if it improves some
  family by ≥ 0.02 CR without harming another by more than 0.02, or is required by a kernel invariant.
* **P8 (instrument validity):** for every policy and family the mean of S − UB must not be significantly positive
  (one-sided 99% bound); any violation invalidates the bound until resolved.
* **Control-free sensitivity:** worlds 0–99 of every public family re-run with all control charges set to zero for
  LIX and the three best competitors.

## 6. Statistical details
Paired design (identical worlds and keyed outcomes). Bootstrap resamples worlds within a family. Ratio-of-means is
the estimand (not the mean of per-world ratios; per-world ratios may exceed 1 and are never clipped). Families get
equal weight in aggregates. No exclusions; a policy crash scores 0 and is reported. Precision rationale: dev runs
show per-world score SDs of 3–25 with strong positive pairing; n = 300 gives paired CR half-widths of roughly
0.01–0.04, so non-inferiority at 0.02 may be undecidable in heavy-tailed families — such cases are reported as
undecided, not as passes.
