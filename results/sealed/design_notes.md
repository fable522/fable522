# Sealed families H1 and H2

Both files are complete family dicts built by deepcopying `FAMILIES["F01"]` and modifying. JSON stores the tuple fields (`D`, `K`, `q`, `decl`, events, latent lists) as lists; the environment unpacks them by index. Neither file was written to match a public family.

## H1 — consortium replication programme (blind)

Designed from `docs/spec/world_model.md` and the public family definitions only. No policy and no simulator was used to choose these parameters.

What a policy sees is a mid-size replication consortium, not a stress test of one public knob.

Five groups, two verifier slots, 48 ticks, budget 64. Claim values are 0.5, 1.5, 4 and 12 with prior 0.30 / 0.40 / 0.22 / 0.08: breakthroughs exist, but they are not the F04 lottery and not F01's 30-point jackpot. The published signal table is weak early and more diagnostic in later stages, unlike F01 (flat), F04 (the jackpot looks poor at the start) and F10 (flat and already class-separated). Three models are available from the first tick: a scout (cost 0.8, duration 2, eps 0.07), a standard model (1.6, 2, 0.03) and a careful model (3.0, 4, 0.012). At tick 24 the careful model's price is publicly cut to 2.0. Probes are moderate (cost 0.6, duration 2, r 0.65, s 0.40), not F05's cheap discriminator and not F11's expensive probe.

The structure mixes conditions that the public set keeps separate: 16–22 directions of depth 4–6, seven premises with confidence 0.62–0.88 and a flat hub (0.55, so no single lemma dominates), some replication of the same claim (`alt_frac` 0.22, duplicate penalty 0.25), some shared methods (`reuse_frac` 0.30), and some follow-on directions (`psi` 0.18). Verifiers are a cheap machine, a stricter machine, and a human reviewer with capacity 4. Common-mode, undeclared dependence and spurious citation are mild in the prospectus (kappa 0.22, h 0.12, sp 0.18). Penalty is 1.4.

The hidden sheet is optimistic reporting, not a trap. Premises are a bit less true than published (`q_shift` −0.08). Breakthroughs are a bit rarer (latent pi 0.38 / 0.38 / 0.18 / 0.06) while follow-ons are a bit richer (pi_child 0.25 / 0.35 / 0.28 / 0.12). Later-stage signals are less diagnostic than the calibration sheet, but the shape is the same, not inverted. Common-mode, hidden dependence and spurious cites are higher (0.32, 0.20, 0.28). Models are 25% worse than their cards (`eps_scale` 1.25). Probes are a bit weaker (r 0.55, s 0.30). Machine checkers are a bit more lenient than advertised. Forty percent of premises share one literature-wide draw (`corr_premises` 0.40). There is no forced retraction and no mid-run flaw jump, so this is not F07 or F09 in disguise.

A scout chain of depth 5 costs about 4 plus a verification and takes about 10 ticks. Budget 64 affords on the order of 14 such chains, and five groups over 48 ticks have more time than that. Completing several medium claims is feasible. The misspecification is a 10–40% shift of published rates, which is the kind of stale prospectus a consortium actually ships with.

## H2 — stale cheap-model card, blind machine checklists (adversarial)

A computational programme whose published model card and checker calibration look safe. The fast default model has degraded, and the two machine checkers have an undocumented blind spot for that error class. The expensive model and the human reviewer still match their cards. A false claim costs 3, the same penalty as public family F06, but here the prospectus does not say the danger exists.

What policies are told, versus what the world does:

| | published | latent |
|---|---|---|
| cheap model flaw rate | 0.05 | 0.48 from tick 0 (`eps_changes`) |
| strong model flaw rate | 0.012 | 0.012 |
| machine A pass rate on a non-common flaw | 0.08 | 0.90 |
| machine B pass rate on a non-common flaw | 0.06 | 0.88 |
| human pass rate on that flaw | 0.02 | 0.02 |
| false-claim penalty | 3 | 3 |

The same latent overrides raise the machine pass rates on common-mode flaws (0.40 / 0.35 published, 0.92 / 0.90 latent) and on premise errors (0.25 / 0.20 published, 0.80 / 0.75 latent). Those matter less here: common-mode share is only 0.25, and most directions cite no premise. The score is driven by ordinary stage flaws that the machines are advertised to catch and do not.

Public structure: 4 groups, 2 verifier slots, 46 ticks, budget 72, 18–24 directions of depth 3–4, two high-confidence premises that few directions cite, no discovery and no reuse. Signals are mildly informative and correctly specified; they are not the attack. The cheap model costs 0.9 per stage and takes 2 ticks; the strong model costs 2.2 and takes 3. Human review costs 2.8, takes 3 ticks, and is capped at 3.

This is not F06. F06 publishes the high flaw rate, the high common-mode share and the fact that machines miss common-mode errors. A policy can see that the strong model and a second checker are worth paying for. Here the card says the cheap model is 5% flawed and a machine pass is strong evidence of validity. This is not F07 either: nothing new arrives mid-run, there is no public price shock, and the degradation is present from tick 0 together with a verifier blind spot F07 does not have.

Why LIX loses. Its model menu and its verifier lookahead both use the published flaw rates and the published pass rates. Under those numbers a cheap stage plus one cheap machine pass has positive terminal value, and the extra cost of the strong model does not pay for itself. A machine pass is treated as strong evidence of validity (published alpha_nc 0.08 against a pass rate of about 0.96 on a valid result), so the acceptance test fires. LIX never observes the true flaw rate or the true pass rates, and the passes confirm the wrong model, so it does not switch. On design world 0 it issued 69 work actions, all on model 0, and 19 verifications, all to machine A.

Why STRONG is the best competitor. It selects the lowest advertised flaw rate, so it uses the strong model, whose card is true. It accepts only after two verifiers from different families have passed. On design world 0 it issued 28 work actions, all on model 1, and split verification across the human and both machines. It does not need to detect the misspecification. The other listed policies also prefer the cheap model (GREEDY, FIFO and HYBRID by rule; VOI, MARKET, COORDINATOR and V1_RULES because the published rates say it is fine). They accept the same false passes and finish near LIX. V1_RULES's pass-rate tracking does not save it: the broken model plus the blind checker looks like a high pass rate, which is exactly the signal that tracker rewards.

The world is not degenerate. Budget 72 and 46 ticks let the strong model finish several depth-3–4 chains (about 8 on budget, more than that on time). STRONG does so. The cheap model can also finish many chains; they are just secretly flawed, and the published checkers do not catch them.

### Design-stream measurements

Stream `design`, indices 0–39, empty secret, family name `H2`. Means over 40 worlds. `se` is the standard error of the mean score. `inv` is mean invalid claims still accepted at the end. `valid` is mean distinct valid accepted claims.

| policy | score | se | value | inv | valid | work | probe |
|---|---:|---:|---:|---:|---:|---:|---:|
| STRONG | 12.275 | 1.21 | 12.575 | 0.10 | 5.78 | 26.07 | 0.00 |
| RANDOM | −1.900 | 0.72 | 1.550 | 1.15 | 0.93 | 39.83 | 5.45 |
| SINGLE_AGENT | −12.287 | 0.62 | 0.912 | 4.40 | 0.53 | 19.98 | 0.00 |
| BANDIT_SH | −29.337 | 1.68 | 4.412 | 11.25 | 1.43 | 62.80 | 0.00 |
| COORDINATOR | −29.762 | 1.55 | 5.338 | 11.70 | 1.75 | 62.60 | 0.00 |
| BLACKBOARD | −29.887 | 1.71 | 5.662 | 11.85 | 1.80 | 65.28 | 1.73 |
| VOI_MYOPIC | −30.700 | 1.61 | 4.850 | 11.85 | 1.68 | 66.05 | 3.30 |
| V1_RULES | −34.612 | 1.57 | 5.588 | 13.40 | 2.10 | 67.17 | 3.50 |
| LIX | −34.850 | 1.61 | 6.550 | 13.80 | 2.23 | 65.20 | 3.48 |
| QD_NICHE | −35.200 | 1.58 | 5.375 | 13.53 | 2.00 | 67.75 | 0.00 |
| MARKET | −35.300 | 1.71 | 5.875 | 13.72 | 2.08 | 68.83 | 1.48 |
| HYBRID | −35.987 | 1.67 | 6.013 | 14.00 | 2.12 | 69.83 | 0.00 |
| GREEDY | −35.987 | 1.67 | 6.013 | 14.00 | 2.12 | 69.83 | 0.00 |
| FIFO | −37.337 | 1.59 | 5.487 | 14.28 | 2.08 | 70.00 | 0.00 |

Gap of STRONG over LIX: 47.1. The separate standard errors put the standard error of that gap near 2, so the ranking is not a small-sample artefact. Among the eight required competitors, STRONG is first and LIX is next to last (FIFO is 2.5 points worse, because it accepts slightly more of the same false passes). LIX was not made uniquely worst of the cheap-model users; it was made as far as possible behind the only policy that refuses the cheap model.

An information-relaxation upper bound on the same stream, 20 worlds, refinement off, averaged 46.8 (range 38.0–50.0). On that scale STRONG's competitive ratio is about 0.26 and LIX's is about −0.74. The bound uses the strong model's true flaw rate, so the headroom is real work the careful model can do, not an artefact of the broken one.

### Attacks that were tried and dropped

All of these were also run on stream `design` only, n=10 unless noted.

Reversed signal table plus a higher true breakthrough rate. FIFO scored 83.3 and LIX 41.1, because LIX abandoned the quiet directions that were actually the jackpots (1.0 of 5.2 captured, against FIFO's 2.4). The raw gap was 42, but the upper bound on that family was about 160, so the competitive-ratio gap was only about 0.26. LIX still scored well. Dropped in favour of the larger ratio gap above.

Probes advertised as decisive (r = s = 0.80) but almost powerless in fact (r = s = 0.04), with uncertain premises. LIX re-probed (44 probes, 4.9 work actions) and scored 3.6 against GREEDY's 10.9. Real weakness, small gap. An inconclusive result does not change LIX's posterior when the published r and s are equal, so the value of information stays above the probe's priced cost and it keeps commissioning tests. Not large enough.

A widely cited lemma forced false, with a probe that looks too weak to be worth running (published r 0.18) but is actually decisive (latent r 0.90), and machine checkers blind to premise errors. LIX probed anyway and won (8.5 against V1_RULES at 5.7). The exposure-weighted value of information still covered the probe. Dropped.

A milder version of the chosen attack (true cheap-model flaw rate 0.32, machine pass rate on flaws 0.75) still had STRONG at 15.7 and LIX at −19.5 on 12 worlds, gap 35. Softening further to 0.25 / 0.65 cut the gap to 22. The frozen family keeps the severe rates because they widen the shortfall without removing the careful model's ability to finish work. The degradation is large on purpose: a per-stage flaw rate of 0.48 against a card of 0.05, and checkers that pass about 90% of an error class they are advertised to catch at 6–8%.
