p='docs/03_math_spec.md'
s=open(p).read()
a='''**Assumptions.** A1: keyed draws `H(key,label)` are independent Uniform[0,1) (random-oracle idealisation of
SHA-256). A2: the simulator implements world_model.md (checked against an independent exact solver on tiny
worlds, §6). A3: costs, durations ≥ 0, fault < 1, β_v < 1.'''
b='''**Assumptions.** A1: keyed draws `H(key,label)` are independent Uniform[0,1) (random-oracle idealisation of
SHA-256). A2: the simulator implements world_model.md (checked against an independent exact solver on tiny
worlds, §6). A3: all costs, durations, values and penalties are non-negative; fault < 1; β_v < 1. A4: the bound is
stated conditional on the public structure of the world (directions, premises, priors), which is drawn
independently of the latent variables, and holds exactly in real arithmetic; the floating-point implementation is
valid up to rounding (observed ≤ 3e-16 on tight cases) and the environment's admission tolerance (1e-9 credits).
*Revision 1.0.2 (after independent review, docs/11):* stage-1 time of a shared-subtask arm is min(d_min, 1)/(1−f)
(a copied stage takes one tick); verifier charges/durations in the bound use the minimum of the public and latent
cards (admission uses the public card); the lattice merge requires exactly constant θ. The review's three
counterexamples are regression tests (`tests/bench/test_bound_regressions.py`); none is triggered by any
evaluated family (re-computed bounds of sampled evaluation worlds are bit-identical).'''
assert a in s; s=s.replace(a,b)
a='''be verified with any verifier until it passes and is then worth v[c]; invalid results are worth 0.'''
b='''be verified with any verifier until it passes and is then worth v[c]; invalid results are worth 0. (Stage-1 time
of a subtask arm: min(d_min, 1)/(1−f).)'''
assert a in s; s=s.replace(a,b)
a='''dominated ones pathwise. Arms that are infeasible'''
b='''dominated ones pathwise, except for the fault surcharge: the relaxed per-stage charge c/(1−f) is the *expected*
charge until success, so the comparison in (iv) is made in expectation (the per-arm problem is stationary after a
fault, hence the expected cost of completing a stage is exactly c/(1−f) for any policy that keeps retrying, and any
other behaviour after a fault is available to the relaxed arm as well). Arms that are infeasible'''
assert a in s; s=s.replace(a,b)
open(p,'w').write(s); print('ok')
