# Synthetic research-world model — semantics v1.0 (benchmark instrument)

Status: frozen semantics for benchmark version `QMP-BENCH-1`. Any change creates a new benchmark version.
This document is the single source of truth for (a) the simulator `qmp/bench`, (b) the independent exact
solver `qmp/reference`, and (c) the rigorous upper bound `qmp/bench/bounds.py`.

## 1. Interpretation

A *world* abstracts a research programme: **directions** (lines of attack) each produce, after `K` sequential
work stages, a candidate result (a proof of a **claim**). A direction relies on **premises** (shared lemmas /
conjectures) that may be false. Work produces noisy **signals** about how valuable the claim is. Candidate
results can be **flawed**; **verifiers** are fallible and can share blind spots (common mode). **Probes**
attempt to prove or refute a premise; a proof or counterexample is a checkable certificate (certain), an
inconclusive probe is weak evidence. The controller (policy) chooses what to run under a money budget `B`,
`W` parallel worker slots, `V` verifier slots and a deadline `T`.

It is a model of *allocation under epistemic uncertainty*, not a model of mathematical creativity.

## 2. Public specification (visible to every policy)

| Symbol | Meaning |
|---|---|
| `W, V, T, B` | worker slots, verifier slots (VERIFY needs one of each), deadline (integer ticks), budget (credits) |
| `classes`: `v[c]`, `pi[c]` | value of a true result of a claim of class `c`; nominal prior over classes |
| `theta[c][j]` | nominal P(signal = 1 after completing stage `j+1` \| class `c`) |
| `models[m]`: `cost, dur, eps, avail` | price, duration, *nominal* per-stage flaw probability, availability windows / price changes (observed when they occur) |
| `probe`: `cost, dur, r, s` | P(refuted \| premise false) = r, P(proved \| premise true) = s |
| `verifiers[v]`: `cost, dur, alpha_nc, alpha_cm, alpha_prem, beta, family, human` | pass probabilities by validity type (Section 4) |
| `kappa` | nominal P(a flaw is common-mode) |
| `hidden_rate h`, `spurious_rate sp` | nominal P(direction has one undeclared dependency); P(a declared dependency is not real) |
| `pen`, `dup` | penalty per accepted invalid result; penalty per duplicate valid acceptance of the same claim |
| `reload` | context-reconstruction surcharge per stage index (Section 3.2) |
| `fault` | P(an attempt times out) |
| `psi` | P(a direction has a latent child direction) |
| `human_cap` | maximum number of human-verifier uses per run |
| `ctrl_code, ctrl_llm` | control charge per decision for code-only vs LLM-judgment controllers |
| structure | directions `d`: `K_d`, `claim(d)`, declared premises `S_decl(d)`; premises `p`: prior `q_p` |

In *sealed* families the latent generative parameters may differ from the public nominal ones
(misspecification). Policies always receive the nominal public parameters.

## 3. Latent world (evaluator-owned, never sent to a policy)

* `z_p ∈ {0,1}`: truth of premise `p`, `z_p ~ Bern(q_p^true)` independently.
* `c_k`: class of claim `k`, `c_k ~ pi^true` independently. All directions with the same claim share the class.
* `S_true(d)`: each declared premise is kept unless spurious (prob `sp`); with prob `h` one extra undeclared
  premise drawn uniformly from the remaining premises is added.
* latent children (open-world discovery): with prob `psi` direction `d` has a child direction, revealed (made
  visible) when `d` completes its final stage. A child has its own new claim, `K` from the family range and
  inherits `S_decl(child) = S_decl(d)`, `S_true(child) = S_true(d)`.
* `premOK(d) = AND_{p in S_true(d)} z_p`.

### 3.1 Signals, flaws, validity

* After stage `j` (1-based) of `d` completes: signal `o ~ Bern(theta^true[c][j-1])`, `c = c_claim(d)`,
  conditionally independent given classes.
* Completing stage `j` with model `m` creates a flaw with prob `eps^true_m(t)`, independently.
  `flawed(d) = OR_j flaw_j`. If flawed, the flaw is common-mode (`cm`) with prob `kappa^true`.
* Validity type: `valid` if `premOK ∧ ¬flawed`; `flaw_cm` / `flaw_nc` if flawed; `prem` if `¬flawed ∧ ¬premOK`.

### 3.2 Costs and time

* `WORK(d, m)` on the next stage `j` of `d`: cost `cost_m(t) + reload_surcharge`, duration `dur_m`.
  `reload_surcharge = reload·(j−1)` for `j ≥ 2` unless the executing worker slot's previous action was
  `WORK(d, ·)` on stage `j−1` of the same direction (context locality).
* `PROBE(p)`: cost `probe.cost`, duration `probe.dur`. `VERIFY(d, v)`: cost/duration of `v`; needs a verifier slot.
* Every attempt times out with prob `fault`: full cost and duration, no outcome, no state change.
* One in-flight `WORK` per direction (stages are sequential).

## 4. Verification and probes

`VERIFY(d, v)` (admissible only once all `K_d` stages are done) returns pass/fail:

| validity type | machine verifier (`human = false`) | human verifier |
|---|---|---|
| valid | pass ~ Bern(1−β_v), independent per attempt | same |
| flaw_nc | pass ~ Bern(α_nc_v), independent per attempt | same |
| flaw_cm | pass iff `U_d < α_cm_v`, one uniform `U_d` per direction shared by **all** machine verifiers and attempts (comonotone blind spot) | Bern(α_cm_v) independent per attempt |
| prem | pass iff `U'_{d,family(v)} < α_prem_v`, one uniform per (direction, verifier family) | Bern(α_prem_v) independent per attempt |

`PROBE(p)`: if `z_p = 0` → `refuted` w.p. `r` else `inconclusive`; if `z_p = 1` → `proved` w.p. `s` else
`inconclusive`; independent per attempt. Refuted/proved are certificates; further probes of `p` are inadmissible.

## 5. Dynamics and admission

Event-driven, integer time. A policy is asked for actions whenever a slot is free (or an event occurred). An
action is admitted only if: its object is visible and in the right state; a worker slot (and verifier slot for
VERIFY) is free; `t + dur ≤ T`; `spent + reserved + cost ≤ B` (the full cost is reserved at admission and
settled at completion). `ACCEPT(d)` (needs all stages done and ≥ 1 recorded pass for `d`), `RETRACT(d)`,
`STOP` are instantaneous and free (beyond the control charge). The run ends at `T`, on `STOP` with nothing in
flight, or when nothing is admissible and nothing is in flight. In-flight actions at `T` are charged, produce
nothing. Each policy decision call is charged `ctrl_code` or `ctrl_llm` according to the controller's declared
control type (reported separately; a control-free variant of every comparison is also reported).

## 6. Score (evaluator, at the horizon)

`A` = accepted and not retracted directions.

```
S = Σ_claims k  v[c_k] · 1{∃ d ∈ A: claim(d)=k ∧ valid(d)}
    − pen · |{d ∈ A : ¬valid(d)}|
    − dup · Σ_k max(0, |{d ∈ A : claim(d)=k ∧ valid(d)}| − 1)
```

## 7. Common random numbers (keyed randomness)

Every random quantity is `u = H(world_key, label)` with `H` = first 8 bytes of SHA-256, mapped to [0,1).
Labels: `('z',p)`, `('class',k)`, `('sp',d,p)`, `('hid',d)`, `('hidp',d)`, `('child',d)`, `('sig',d,j)`
(signal = `u < theta`), `('flaw',d,j)` (flaw = `u < eps_m`: monotone coupling across models), `('cm',d)`,
`('U',d)`, `('Up',d,family)`, `('ver',d,v,n)` (n-th attempt of method v on d), `('probe',p,n)`,
`('fault',kind,obj,n)`. Policies cannot influence any draw except by choosing *which* keys are consumed; the
n-th attempt at the same thing has the same outcome across policies. Marginals equal Sections 3–4.

## 8. Tiny-world restriction (used for exact validation)

`W = V = 1`, `fault = 0`, `psi = 0`, `h = sp = 0`, `ctrl_* = 0`, no price changes, durations integer,
`human_cap` large. The **exact optimum** is `OPT = sup_π E[S]` over non-anticipating policies on the action set
`{WORK, PROBE, VERIFY, ACCEPT, RETRACT, STOP}`, expectation over the prior of Sections 3–4. Because acceptance is
free, instantaneous and has no effect on dynamics, deferring all acceptance decisions to termination is
without loss of optimality.

Reference policies with exactly specified behaviour (used to cross-check simulator semantics):

* `REF_FIFO`: for directions in increasing id: while the direction is incomplete, `WORK(d, m*)` with `m*` the
  cheapest model (tie → lowest index); when complete, `VERIFY(d, v*)` once with the cheapest verifier (tie →
  lowest index); if pass, `ACCEPT(d)`; then the next direction. A timed-out action is repeated. If the next
  required action is inadmissible (budget or deadline), skip to the next direction. When none remain, `STOP`.
* `REF_PROBEFIRST`: first `PROBE(p)` once for each premise in increasing id (skipping inadmissible probes), then
  behave as `REF_FIFO` except that directions with a refuted declared premise are skipped.

## 9. Tiny-world JSON schema

```json
{"id": "tw-0001", "W":1, "V":1, "T":12, "B":9.0, "pen":1.0, "dup":0.2, "reload":0.0, "kappa":0.3,
 "classes": {"v":[0.25,1.0,5.0], "pi":[0.5,0.4,0.1]},
 "theta": [[0.3,0.3],[0.5,0.5],[0.8,0.8]],
 "models": [{"name":"cheap","cost":1.0,"dur":1,"eps":0.1}],
 "probe": {"cost":0.5,"dur":1,"r":0.7,"s":0.4},
 "verifiers": [{"name":"mA","cost":0.5,"dur":1,"alpha_nc":0.2,"alpha_cm":0.9,"alpha_prem":0.7,"beta":0.05,"family":"A","human":false}],
 "premises": [{"id":0,"q":0.6}],
 "directions": [{"id":0,"K":2,"claim":0,"S":[0]},{"id":1,"K":1,"claim":1,"S":[]}]}
```
`S` is the (declared = true) premise set. Classes are per claim (claim ids 0..n−1).
