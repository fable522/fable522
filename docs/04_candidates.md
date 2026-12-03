# D04 — Candidate catalogue (what each contestant actually does)

All candidates run over the same guarded interface (observation events → actions; environment-enforced
admission, budget, deadline, slots, ≥ 1-pass acceptance contract), share `PolicyState` bookkeeping and the
locality-aware slot choice, and receive identical public information. Code: `qmp/bench/baselines.py`,
`qmp/bench/lix.py`.

| Candidate | Family (mandate §4.1) | Decision rule actually implemented | Predicted strength | Falsification test |
|---|---|---|---|---|
| RANDOM | reference | random admissible actions | sanity floor | must be worst nearly everywhere |
| FIFO | plain queue | id order, cheapest model, one cheapest verification, accept on pass, drop on fail, retry timeouts | F02 (cheap independent work) | loses where premises are false (F05) |
| GREEDY | simple heuristic | posterior commit value per remaining cost, cheapest model, best single verifier | central mixes | no option value, no probes |
| STRONG | strongest-capable | lowest-flaw advertised model, two verifier families, accept after two passes | high-penalty / unreliable-cheap regimes (F06, H2) | wastes budget where errors are rare |
| SINGLE_AGENT | single capable agent (simulated judgement) | one slot, sticky focus with anchoring threshold, checks its focus premise, LLM control charge | F03 (locality) | no parallel breadth. *Not a real LLM.* |
| COORDINATOR | conventional LLM coordinator (simulated) | re-plans every round with noisy value judgements; planning charged ∝ open directions | parallel breadth | control cost; judgement noise. *Not a real LLM.* |
| V1_RULES | V1 decision-centred | five ordered tiers (contradictions, critical path, exposure-per-cost probes, known operations with tracked model, exploration floor); refutation cancels/retracts dependants | F05 | probes ranked by cost at risk without probability; rule 3 under rule 2 |
| VOI_MYOPIC | VOI/VOC (myopic) | one-step knowledge gradient, one-step premise EVSI, depth-1 verification lookahead, fixed value-per-credit rate | Bayesian baseline | no option value, budget-insensitive price |
| BANDIT_SH | portfolio / extreme bandit | asynchronous successive halving (rungs 1,2,4,8), protected random fraction; exploration-first reference for P6 | many directions with informative early signals | deceptive early signals (F04) |
| QD_NICHE | quality-diversity (allocation flavour) | niches = premise signature × depth; round-robin across niche elites | diverse regimes | **no mutation/recombination** (worlds have fixed directions) — labelled honestly |
| BLACKBOARD | blackboard / opportunistic | event-triggered knowledge sources with fixed ratings on a shared agenda | event-rich regimes | fixed ratings |
| MARKET | internal market | per-slot sealed-bid second-price (Vickrey) auction among direction and premise agents; internal credits redistributed (conservation asserted) | decentralised allocation | bids are myopic estimates; truthfulness only for single-item private values |
| HYBRID | adaptive hybrid (V3-A6-like) | picks FIFO / V1_RULES / BANDIT_SH / GREEDY from observable start-of-run features | regime adaptation | evaluated as a policy, no oracle switching |
| **LIX** | VOI + Lagrangian index (new combination) | see docs/03_math_spec.md §4 | robust across regimes when the card is right | H2 (card misspecification) |
| LIX_NOPROBE / FIXVER / NOPRICE / NOCOMMIT | ablations | LIX minus premise EVSI / verification optimisation / shadow prices / commitment reserve | — | P7 |
| LIX_CAL (post-hoc, not frozen) | LIX + gold-label calibration | audits with the human verifier; grid posteriors for flaw and false-pass rates; deferred acceptance | card misspecification | exploratory only |

**Not implemented (OPEN):** a genuine Monte-Carlo tree search / rollout planner (C6), a real-LLM single agent and
coordinator, procedure compilation and caching beyond shared-subtask reuse.

**Prior art for LIX's ingredients (NO literature search was run in this study; the references below are cited
from memory and were not checked against the primary sources; novelty is not claimed):** Gittins index; Whittle (1988) restless
bandits; Weber & Weiss (1990); Brown & Smith (2020), *Index policies and performance bounds for dynamic selection
problems* (Lagrangian index policies with information-relaxation bounds); knowledge-gradient policies (Frazier,
Powell, Dayanik 2008); de Kleer (1986) ATMS for the support layer. The combination with joint premise EVSI over
shared foundations, verifier-blind-spot posteriors and a commitment reserve is, to our search, not published, but
absence of a found predecessor is not evidence of novelty.
