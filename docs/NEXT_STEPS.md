# Everything still to do (written at wrap-up, 2026-12-03)

Status at wrap-up: benchmark frozen (commit `f76e9f85`), 7 of 12 public families evaluated, verdict
CONDITIONAL GO / NO-GO for a production freeze (see `README.md`). Nothing is running.

## A. Compute only — frozen code, just needs machine time (~1.5–2 h on 2 CPUs)

| # | Task | Command | Est. time |
|---|---|---|---|
| A1 | Remaining public families | `.venv/bin/python scripts/eval.py F08,F09,F10,F11,F12 300 1` | 45–60 min |
| A2 | Sealed H1 + adversarial H2 (already designed, hashes in `results/sealed/SHA256SUMS`) | `.venv/bin/python scripts/eval.py H1,H2 300 1` (needs `results/sealed/secret.bin`, see H) | 15–20 min |
| A3 | Pre-registered control-free sensitivity (worlds 0–99, LIX + top 3) | `.venv/bin/python scripts/eval.py F01,...,F12 100 1 free LIX,VOI_MYOPIC,MARKET,HYBRID` | ~15 min |
| A4 | Full analysis (P1–P8) over all families, then sealed separately | `scripts/analyze.py F01,...,F12` and `scripts/analyze.py H1,H2` | seconds |
| A5 | Finish kernel test suite (a 4-min capped run passed every test it reached, ~85 tests, ~70% of the suite) | `.venv/bin/python -m pytest tests/kernel -q` (uncapped) | few min |
| A6 | Full test suite once | `.venv/bin/python -m pytest tests -q` | ~10 min |

## B. Logic fixes required before benchmark v1.1 (from the independent review, `docs/11_independent_review.md`)

1. **Evaluation-key isolation.** World keys are derivable from the public family name + run id that policies
   receive. Fix: key public streams with a secret too; give policies an opaque run id. No contestant uses the leak
   (checked by inspection), but isolation must be structural. Creates v1.1 → re-run all families (compute).
2. **VOI_MYOPIC final step** cannot accept results that pass at the horizon (unfair to that baseline).
3. **STRONG performs no verifications in F03** (all 300 runs score 0): investigate and fix or relabel.
4. **Spec ↔ simulator alignment:** document cache/subtask reuse, free final acceptance at the horizon, timeout
   semantics, controller-slot behaviour; remove the remaining discrepancies the reviewer listed.
5. **Analysis completeness:** multiplicity-aware inference for the post-hoc choice of b*; P8 table in the report;
   crash/exclusion reporting; cohort pinning (record exact code hash per run).
6. Bound repairs v1.0.2 are done (regression tests in `tests/bench/test_bound_regressions.py`); re-review the
   revised proof text in `docs/03_math_spec.md` independently.

## C. Research work (where more thinking can change the verdict)

1. **Calibration-first allocator (top priority).** Adversarial family H2 showed LIX collapses when the published
   model/verifier error rates are wrong (−34.9 vs +12.3 for STRONG on 40 design worlds). Post-hoc gold-audit
   variant `qmp/bench/lix_cal.py` only reached −20.2. Ideas to test: robust (worst-case over a credible set)
   pricing instead of point estimates; mandatory early gold audits sized by value of information; detecting
   card/observation mismatch from verifier disagreement; falling back to STRONG-like conservatism when calibration
   evidence is thin. Then evaluate on a *new* adversarial family designed against the repaired policy.
2. **Regimes LIX loses:** F03 (deep chains: plain queue wins by 0.061 CR) and the tiny-world finding that LIX's
   premise probing costs value (no-probe ablation 95.7% of OPT vs 86.8%). Investigate the probe trigger.
3. **Tighter ceiling:** the bound is ~1.57× the true optimum on tiny worlds; add verification-strategy DP and
   shared-premise coupling so competitive ratios are less conservative.
4. **Missing candidate families:** genuine MCTS/rollout planner; real-LLM single agent and real-LLM coordinator
   (current ones are simulated judgement); procedure compilation/caching (V3-16) is not modelled.
5. **Tuning budget:** 12 configs × 48 worlds per candidate was used; the original charter suggested 200 settings.
   Re-tune all candidates equally if compute allows.
6. **Statistical power:** n = 300 leaves several families undecided at the 0.02 margin; consider n = 1,000 for
   decisive comparisons.

## D. Kernel (durable core)

1. **Review the event-sourced SQLite kernel** (`qmp/kernel/`, `tests/kernel/`). Its implementer sub-agent was
   cancelled before reporting; no implementation notes were delivered. Read the code, run A5, write down bugs and
   limitations.
2. Integrate the epistemic layer (`qmp/epistemic`) with kernel acceptance: `accept()` currently records the
   principal without an authority check (belongs to kernel K1/K5).
3. Connect the TLA+ model (`formal/`) to the implementation: model-based tests that replay TLC traces against the
   Python kernel.
4. Multi-node durability and partition testing (SQLite is single-node); exactly-once external effects need a
   provider idempotency contract.
5. Security: sandboxing of untrusted tool/code execution, prompt-injection handling of untrusted documents,
   tenant separation — specified in the contract, not implemented or tested.

## E. Real-world bridge (gate G9 — blocked on access)

1. **Real-model held-out pilot** of the allocation policies on generated mathematical worlds with program ground
   truth. Needs an authorised model API (none configured in this project). Measure whether simulator rankings
   transfer.
2. **Harder verification pilot.** Round 1 was at ceiling; round 2 found strongly correlated cross-provider errors
   (n = 23 invalid items). Run larger, research-level items with enforced (not self-reported) tool abstention;
   use the measurements to re-fit verifier error parameters of the simulator.
3. **Human workflow pilot** with actual mathematicians (none available).

## F. Missing source material (audit claims stay OPEN)

V1 design document, V3 Python source, Gemini artifact (sign-in wall), `Research_Harness_Architecture_RU.docx`.
If supplied, audit V3-01…22 against the exact source (currently only defect-class analogues exist, see
`docs/01_registers.md`).

## G. Gate register at wrap-up

| Gate | Status | Evidence / blocker |
|---|---|---|
| G0 Sources & requirements | PASS WITH DECLARED SCOPE | registers; V1/V3 sources missing |
| G1 Architecture expressibility | IN PROGRESS | 18 policies over one interface; kernel/policy boundary not exercised by real kernel |
| G2 Mathematical correctness | IN PROGRESS | Theorem 1 repaired after 3 counterexamples; needs independent re-review |
| G3 Measurement validity | IN PROGRESS | exact-solver agreement, isolation tests; key-derivation leak open (B1) |
| G4 Reliability & recovery | IN PROGRESS | TLC model checks passed; kernel tests partially run (A5, D1) |
| G5 Comparative effectiveness | IN PROGRESS | 7/12 public families; sealed/adversarial not evaluated; F03 loss |
| G6 Economy | IN PROGRESS | F02 control share 0.21% (measured, not proven) |
| G7 Exploration & acceptance | IN PROGRESS | rare-result capture 52.4% vs 41.9% reference; calibration failure in H2 |
| G8 Adaptivity & evolvability | NOT STARTED | extension/migration cases not run |
| G9 Real-world bridge | BLOCKED | no model API / no human researchers; small verification pilot only |
| G10 Independent challenge | IN PROGRESS | one independent review done; findings B1–B5 open |

## H. How to resume

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest tests/bench tests/epistemic tests/reference -q
```
* The sealed-evaluation secret `results/sealed/secret.bin` is deliberately **not** in the zip or git (its SHA-256
  commitment is in `results/sealed/secret_commitment.txt`). It remains in the original workspace. If it is lost,
  generate a new secret, publish its new commitment, and record that the seal was re-issued before evaluating H1/H2.
* The TLA+ tools jar (`formal/tools/`) is not included; download and SHA-256 are documented in `docs/formal_notes.md`.
* Full git history is included as `qmp-history.bundle` (`git clone qmp-history.bundle qmp`).
