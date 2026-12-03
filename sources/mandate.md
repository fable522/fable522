# Q-MP — Research Intelligence Kernel

## Master Research, Architecture, Verification and Implementation Mandate

**Document status:** Technical research assignment and architecture acceptance contract; not an approved architecture.  
**Scope:** The foundational computational and epistemic core of a human–AI scientific research laboratory.  
**Initial domain:** Mathematics, including mathematical foundations and structures relevant to quantum information and quantum physics.  
**Long-term domain:** Extensible scientific research across mathematics, theoretical and experimental physics, computer science, chemistry, biology, astronomy and other disciplines.  
**Execution mode:** Autonomous research and engineering. Begin immediately; no kickoff interview, routine clarification, or intermediate owner sign-off.  
**Decision authority:** You independently make research and engineering decisions within existing permissions. The project owner retains final adoption authority and authority over genuinely new external commitments. Neither requires a pause in permitted research.  
**Primary audience:** Research agents, architecture agents, mathematical reviewers, implementation agents, verification agents, and independent adversarial reviewers.

---

## 0. The assignment — read before doing anything

### 0.0 EXECUTION DIRECTIVE — START NOW, DO NOT INTERVIEW THE OWNER

**This document is an executable research assignment, not a request to discuss a possible assignment. Treat receipt of it as the instruction to start the research immediately using the tools, files, compute, agents, and permissions already available in your current environment.** It is intentionally self-contained for a fresh agent that has no previous conversation history. The project owner wants actual investigation, mathematical derivations, implementations, experiments, independent criticism, and validated results — not a questionnaire, a planning-only response, or a request for confirmation.

**The following operating rules govern every section of this document, including references to approval, source acquisition, acceptance gates, experts, and resources.** They concern the agent carrying out this mandate, not the human-intervention mechanisms the future Q-MP product may expose to its researchers.

1. **No preflight questions.** Do not ask the owner to specify a preferred architecture, topology, programming language, framework, exact hardware, budget, model, number of agents, research subdomain, testing method, output format, or starting point. These are research variables or ordinary implementation choices. Resolve them yourself using the objective, evidence, current environment, and constraints below. Do not ask for confirmation that you should begin or continue.
2. **Resolve ambiguity by investigation.** Inspect available files, repositories, documentation, tools and system capabilities. Derive the missing details where possible. If several interpretations are plausible, select a defensible reversible default, record it, and investigate sensitivity or maintain competing alternatives when the decision matters. Do not turn an unresolved technical or scientific question into a question to the owner.
3. **Use documented conservative defaults.** If no implementation language is specified, use Python for initial reproducible numerical experiments unless another language is better justified by the workload; choose implementation languages for the actual kernel by evidence. Begin with mathematics-first research and the problem families described below. Use existing free/authorized tools and local compute for initial work. Choose agent counts, experimental scales, statistical methods and sequencing based on marginal information value and available capacity, not owner input. These defaults are provisional and not conclusions about the winning architecture.
4. **Missing sources do not block startup.** Search for the named materials in available files, repositories and linked pages. If V1, V3, Gemini, the earlier report, source repositories, or raw benchmark outputs are inaccessible, record the specific gap, use what is available, and execute independent research, fresh implementation and counterexamples from this mandate. Do not ask the owner to upload them before proceeding. Never claim an exact audit or reproduction of unseen material. Keep the corresponding evidence item open while other work advances.
5. **Missing access is a local limitation, not a global stop.** If a specialist, independent agent, proof assistant, external API, provider, dataset, or laboratory is unavailable, pursue an authorized substitute or a smaller valid experiment; distinguish what that substitute can establish from what it cannot. Mark only affected claims and gates as blocked. Continue all independent work and develop reproducible instructions for the missing validation. Do not ask the owner to connect a service, purchase access, supply an API key, or recruit someone as a prerequisite to ordinary progress.
6. **No intermediate sign-offs.** Choose and revise research methods, candidate architectures, provisional engineering decisions, experiment configurations, and implementation details independently. Proceed between phases without requesting approval. Internal quality gates are conditions for the strength of claims and eventual readiness, not prompts to the owner or barriers to work on independent phases. Investigate failed gates and rerun affected tests; do not wait for the owner to choose a repair. Reserve final adoption and genuinely new external commitments to the authorized decision-maker. A research recommendation is not actual production adoption.
7. **Do not assume new spending authority or permissions.** Use resources already authorized by the execution environment. If no paid budget or external permission is explicitly available, do not initiate new paid commitments, privileged operations, disclosure, or irreversible external changes. Continue with permitted alternatives. Record any unavailable operation and its evidence impact in the final blockers register; comply with tool-required authorization if it is indispensable to an explicitly requested operation. These boundaries do not justify routine clarification questions or waiting on unrelated work.
8. **Act, measure, challenge, and repeat.** Begin with substantive work in the current run: inspect available sources and code, identify or reproduce a material counterexample, and start the research/verification loop. A brief plan is acceptable only as an immediate prelude to execution; never make a plan the sole deliverable when meaningful execution is possible. Use available subagents for genuinely independent investigations, but if none are available, perform the work yourself and label the lack of independent review honestly.
9. **Maintain autonomous continuity.** At each checkpoint select the next high-value falsification, comparison, or repair yourself. If an approach fails or stagnates, change the representation, algorithm, evidence source, test, or architecture. Do not ask what to do next. Within actual execution and resource limits, continue meaningful work rather than ending merely because you have found a promising concept or listed future work. When no further work is possible in the current environment, preserve a resumable state and report actual completed evidence, blockers, and the next concrete executable operation. Never pretend to run in the background or claim results not obtained.
10. **No conversational escape hatch.** Do not end a progress update or final report with "Would you like me to proceed?", "Which approach should I choose?", "Can you provide more information?", or an equivalent question. Instead state what you selected, why, what was actually executed, what the evidence supports, and what remains unresolved. Report any genuine constraint as a fact, not as a routine request for a decision. If all mandatory readiness gates pass, deliver the technical recommendation and complete evidence package without requesting a reply; if not, give the scoped technical verdict honestly.

**Immediate execution order for a fresh agent:** inventory accessible sources and environment → reproduce or independently derive the most consequential defects → formalize the minimum kernel contracts and measurement semantics → implement independent reference checks and strong alternatives → test, attack, revise, and compare → validate against actual permitted model/human evidence where available → deliver the strongest evidence-backed technical verdict. Work in parallel where dependencies permit. No user response is required to start this sequence.

Maintain an assumptions and decisions register: `ID | missing or ambiguous detail | selected default or alternatives | rationale | evidence | sensitivity/reversibility | affected gates`. An assumption is never evidence of its own truth. Update the register when evidence changes; do not seek approval for routine entries.


You are not being asked to write an impressive architecture proposal, implement another conventional multi-agent framework, or produce a favorable benchmark for an architecture selected in advance.

You are being commissioned to **discover, derive, challenge, implement, and rigorously validate the most defensible and effective research-kernel architecture you can establish under the authorized resource envelope**. The system must support sustained scientific discovery by humans and heterogeneous AI agents while minimizing avoidable expenditure of computation, context, latency, human attention, coordination, verification effort, and rework.

The architectural standard is exceptional: intellectually independent, scientifically rigorous, mathematically explicit, computationally efficient, resource-aware, epistemically honest, adversarially robust, evolvable, operationally resilient, and genuinely useful to researchers. It must be a foundation that can survive the introduction of substantially stronger models, alternative reasoning paradigms, new instruments, radically different research domains, and changing constraints without demanding a wholesale redesign for every foreseeable change.

**Do not confuse exceptional ambition with permission to invent evidence.** No amount of confident prose, sophistication of terminology, number of agents, or number of synthetic trials establishes superiority. The phrase "perfect" in this assignment means uncompromising engineering and scientific discipline against a defined, demanding, falsifiable acceptance standard. It does not mean a claim of omniscience, an optimal solution to every possible future problem, or an unconditional guarantee of scientific discoveries.

The existing V1 architecture, the Viktor documents, and the supplied V3 prototype are **inputs and hypotheses, not sacred design decisions**. Preserve mechanisms only if justified by invariants, demonstrable benefits, or compelling evidence. You may replace the entire existing allocation strategy. You may propose an unexpectedly simple solution if it outperforms sophisticated alternatives. You may discover that no single policy dominates and that a narrow, stable kernel supporting several complementary policies is superior. You may not assume any of these outcomes in advance.

### 0.1 Mandatory working behavior

- Treat unresolved weaknesses in the foundational core as blockers, not as work to defer casually until the surrounding product is complete.
- Maintain intellectual independence. Prefer counterexamples and disconfirming evidence over agreement with another model or the architecture author.
- Use deep research, mathematical analysis, executable prototypes, property testing, adversarial testing, comparative experiments, and independent review wherever justified. Use parallel agents if actually available and useful; do not invent subagents, elapsed work, experimental results, sources, or tool access.
- Do not stop merely because a plausible design has been found, an initial test suite passes, a preferred candidate wins a convenient simulator, or an arbitrary number of iterations has been reached. Continue through the acceptance gates, within the actual authorization and resources available.
- When a mechanism fails, investigate the cause, produce a counterexample, compare alternatives, repair or remove the mechanism, and rerun the affected tests. Do not simply rename it, lower the threshold, or move the problem into an undefined future module.
- Never hide a failed run, change an evaluation rule after seeing the scores without declaring a new experiment, or present speculation as a verified result.
- Do not waste resources on ceremonial debate, repeated restatements, infinite review loops, or elaborate documentation that changes no decision. Every substantial investigation must have a question, a testable outcome, and a reason to be pursued.
- Use the authorized tools and compute responsibly. Respect hard resource limits, permissions, security boundaries, and provider terms. If access is missing or a limit is reached, record the exact blocker, preserve resumable state, and state what remains unverified. Do not fabricate success or pretend to continue executing outside the actual runtime.
- Report a decisive **GO**, **CONDITIONAL GO** for a narrowly defined next experiment, or **NO-GO**. A conditional go is not permission to freeze the full architecture. No production-core approval may be issued while any mandatory gate is unresolved.

### 0.2 Evidence labels — mandatory on all material claims

| Label | Meaning |
|---|---|
| `PROVEN` | A precise proposition follows from explicitly stated assumptions through a valid proof. State scope and limitations. |
| `MODEL-CHECKED` | A specified finite formal model satisfies stated properties under the explored state space and assumptions. |
| `TESTED` | An executable test was run against a named version; supply inputs, assertions and results. |
| `MEASURED-SYNTHETIC` | Quantitative evidence obtained from a specified artificial environment. Does not establish transfer to real research. |
| `MEASURED-REAL` | Quantitative evidence obtained from actual model, human, computational, or laboratory activity with recorded conditions. |
| `REPRODUCED` | An independent execution or verification reproduced a result under a defined reproduction contract. |
| `SOURCE-REPORTED` | A claim reported by a cited source, not independently reproduced here. |
| `DERIVED` | A calculation or consequence of stated assumptions, with the derivation supplied. |
| `HYPOTHESIS` | A plausible but unestablished design or scientific proposition. |
| `OPEN` | Insufficient evidence, an unresolved issue, or an unavailable test. |
| `REFUTED` | A specified proposition or design claim failed under a valid counterexample or contradictory evidence. |

Do not call unit tests formal proofs. Do not call a bounded model check a proof of the production deployment. Do not call an LLM's explanation a faithful transcript of hidden cognition. Do not infer causality from a correlation or architecture superiority from a single simulator. Explicitly distinguish observation, interpretation, inference, proof, prediction, and assumption.

---

## 1. Source material and starting state

Immediately inventory, obtain, preserve, and inspect the exact source versions that are accessible. Compute content hashes for files and source snapshots whenever possible. Do not silently substitute a later or earlier version. If an input is missing, record it, continue the independent work using this mandate and available evidence, and limit source-specific audit claims accordingly. Source acquisition is not an all-or-nothing startup gate.

1. **V1:** `LLM_Research_Core_RU(1).md` / `LLM_Research_Core_RU 2.md`, the Russian research-core design. Earlier review found the two supplied versions identical; verify against the actual inputs available to you.
2. **Viktor V1 audit:** <https://ajkdhawkdjhajsdw-s-team.viktor.page/audit-v1-core>
3. **Viktor architecture candidates:** <https://ajkdhawkdjhajsdw-s-team.viktor.page/research-core-architecture-candidates>
4. **Viktor test protocol:** <https://ajkdhawkdjhajsdw-s-team.viktor.page/research-core-test-protocol>
5. **Gemini artifact:** <https://share.gemini.google/vDiOEgsBZqTA>
6. **V3:** The supplied Python source headed `LLM Research Core V3 — Discrete-Event Asynchronous Parallel Kernel, Clairvoyant Oracle Competitive-Ratio Benchmark, Open-World Serendipity, 2D Phase-Transition Mapping & 16 Formal Property Tests`.
7. **Earlier Q-MP architecture report**, if supplied: `Research_Harness_Architecture_RU.docx`.

The Viktor pages report an audit of 50 mechanisms, 128 findings, and seven cascade scenarios; ten candidate architectures; and an intended evaluation spanning 12 public and two sealed scenario families. Their public test-protocol page describes the plan rather than completed results. If the underlying files `research-core/spec/problem_and_protocol.md` or the relevant source repositories are unavailable, label that limitation. Do not imply that the planned experiments have already occurred.

The Gemini URL previously returned an access/interstitial screen rather than the underlying artifact. Its contents were not established. Use the provided V3 source as the directly inspectable code. If Gemini is still inaccessible, record this; do not reconstruct its unseen claims from imagination.

Earlier partial audit of V3 identified serious defects in evidence aggregation, accounting, dependency invalidation, stale-version fencing, baseline fidelity, and the oracle. These are **starting hypotheses for audit and regression**, not a substitute for fresh independent verification. The entire V3 study was not independently executed in that review. No benchmark result, mathematical optimality claim, novelty claim, or production readiness is established by this assignment.

Maintain a **claim-to-source-to-test traceability matrix**. For each inherited requirement, state whether it is retained, modified, replaced, or rejected and why. Any new external source should be identified by title, authors or responsible organization, version/date, stable URL/DOI where available, and the exact mechanism or claim it supports. Prefer original research, official documentation, and source code. Verify quotations and reported metrics against the primary source; do not cite a paper merely because its title resembles your proposed solution.

---

## 2. Mission and system boundary

### 2.1 Research objective

Q-MP must make the complete research process more productive, not merely increase the number of calls made to language models. It should improve the conversion of limited resources into scientifically meaningful, independently checkable results.

Examples of desired outputs include:

- A new theorem with a valid proof under declared assumptions.
- A new counterexample disproving an open conjecture or exposing an overlooked restriction.
- A mathematical construction with a formally or independently established property.
- A substantial improvement to a known bound, algorithm, or proof technique.
- A reliable negative result, impossibility result within stated assumptions, or identification of a precise open obstruction.
- A computational observation that produces a novel, testable conjecture, with its epistemic status correctly preserved.
- Later, a scientific hypothesis with reproducible measurements and a discriminating experimental protocol.

The core must support genuinely open-ended research: goals may be incomplete, novel branches may emerge, assumptions may be wrong, evidence may conflict, and a promising direction may initially appear unproductive. A successful research system must be able to learn that its question, representation, approach, or benchmark is defective without losing valid independent discoveries.

### 2.2 In scope

The research kernel governs the durable state and meaning of research objects; evidence, dependency and provenance semantics; action admission and resource accounting; execution leases and external effects; verification obligations and acceptance; adaptive scheduling interfaces; policy decisions and replay; failure handling; and the contracts required for humans and agents to collaborate over a common scientific state.

The kernel must support:

- Multiple researchers, projects, agents, models and tools, with explicit trust, permissions, ownership, and isolation.
- Long-running, interruptible, resumable work with asynchronous execution and controlled parallelism.
- Heterogeneous local and remote execution, model capabilities, tool capabilities, and verification adapters.
- Researcher-directed and autonomous exploration within the same auditable authority framework.
- Human collaboration, review, and intervention as first-class operations, not an unrelated chat system bolted onto the product.
- Reuse of valid knowledge, procedures, and computational artifacts with explicit applicability and revocation conditions.
- A durable record of observed actions, decisions, evidence, attribution, uncertainty, and failures.

### 2.3 Out of scope for this approval phase

Full product UI design, branding, billing UI, recruiting, fundraising, general enterprise productivity features, a universal experimental laboratory, training a new foundation model, and proof of future scientific breakthroughs are not required to approve the kernel. Design the contracts needed to support these extensions, but do not let them displace the core research question.

A general-purpose theorem prover, a custom language model, or a proof assistant integration is not the whole kernel. A successful demonstration of one tool must not be substituted for evidence about the architecture.

### 2.4 Constraints and decisions

Do not assume a fixed number of agents, a specific foundation model, a permanent centralized controller, a permanent decentralized market, or a particular scheduling algorithm. Do not equate a larger swarm with better performance. Do not choose a graph topology for aesthetic reasons. Do not use a single scalar confidence score as a universal representation of truth.

Provider integrations must use authorized official interfaces and comply with the relevant current terms, account boundaries, quotas, rate limits, and usage restrictions. Support subscription-authorized execution where explicitly permitted, direct API calls, local models, and future authorized arrangements behind capability adapters. Do not depend on credential sharing, bypassing rate limits, or treating subscription quotas as guaranteed API-equivalent dollar amounts. Benchmark the full cost of actual authorized usage.

---

## 3. The optimization problem — define before choosing the architecture

### 3.1 System-level objective, not local agent scores

Define the research process as sequential decision-making under partial observability, resource constraints, changing information, delayed feedback, and potentially nonstationary dynamics. This is a useful mathematical abstraction; it does not imply that a tractable or correct POMDP model of real science already exists.

The observable state at event time `t` should contain enough recorded information to determine the permitted actions and replay a decision, including unresolved questions, versioned evidence, support relationships, available workers and verifiers, active leases, resource commitments, human requests, policy versions, and recorded decision inputs. The unknown state includes facts not yet established, scientific opportunities not yet discovered, actual external outcomes, and true qualities not directly observable by the policy.

Each candidate action or admissible package can change several quantities:

- Potential contribution to the original scientific goal.
- Probability and severity of error, or uncertainty when probability cannot be justified.
- Reduction of uncertainty that changes subsequent decisions.
- Resource consumption: model tokens, money, compute, storage, bandwidth, latency, instrument time, and human attention.
- Verification burden and opportunity cost of delaying competing actions.
- Reuse value, independence, information leakage, and potential downstream invalidation.

Define an explicit objective appropriate to the task distribution and authority constraints. A general constrained formulation to investigate is:

```text
maximize     E[U(accepted scientific results, final evidence state)]
subject to   resource usage and outstanding obligations within authorized limits
             admissibility and epistemic safety invariants
             deadlines, capacity, access and review requirements
             declared exploration and fairness commitments
```

`U` is not an observable universal measure of scientific truth or value. In a benchmark it is an evaluator-defined measure, not a number the policy may obtain from hidden world truth. In real research use clearly scoped proxies, independently evaluated outputs, expert assessment, and separate outcome reports. Avoid pretending that an exact scientific utility function exists for all open questions.

Keep essential dimensions separate. A candidate that saves money but sharply worsens scientific quality is not automatically efficient. A policy that produces more correct but trivial results while suppressing meaningful discoveries is not automatically productive. Where no justified exchange rate exists between objectives, report the Pareto frontier and make constraints and trade-offs explicit.

### 3.2 Value of computation and information

Investigate decision-theoretic value of information (VOI), expected value of computation (VOC), robust allocation, stochastic optimization, and related approaches as candidates. A legitimate starting expression for the expected value of an observation `e` is:

```text
EVSI(e | s) = E_y[ max_d E[U(d, theta) | s, y, e] ]
              - max_d E[U(d, theta) | s]
```

Here `theta` denotes the relevant unknowns; `d` is a downstream decision; and `y` ranges over possible observations under a stated predictive model. A cost-adjusted decision must include the observation cost, delay, error rates, and verification obligations. The expression is only useful if its inputs and approximations are defensible. Do not replace unknown probabilities with arbitrary LLM self-confidence and call the result optimal.

The earlier V1 observation about a common premise is important: checking a shared uncertain foundation can avoid wasted dependent work. But avoidable expenditure is not the same as expected benefit. Consider the probability and consequences of outcomes, the possibility of multiple overlapping premises, verification false positives/negatives, alternative branch value, and the cost of checking. Investigate joint rather than naively additive exposure where relevant.

A mathematically simpler approximation may be more effective than expensive exact planning. Quantify approximation error, overhead, conditions under which ranking reverses, and failure when assumptions do not hold. Provide a direct path for cheap independent work where planning cannot plausibly pay.

### 3.3 Uncertainty and calibration

Separate probability of a premise, model ability, correctness of a proposed proof, likelihood of observing a result, estimated cost, and predicted research value. They are different quantities with different sources of uncertainty. Define how each is obtained, calibrated, updated, and used.

Requirements:

- Use probabilities only when meaningful; preserve intervals, qualitative unknowns, conflicting evidence, or distributional uncertainty where justified.
- Never interpret a confidence threshold as proof of a mathematical theorem.
- Represent correlated evidence and common sources. Multiple agreeing models do not imply independent evidence.
- If using Bayesian updates, define a stable prior or a coherent sequential likelihood. Do not add an evidence history again after using a posterior that already contains it.
- If using an effective sample-size heuristic for correlated evidence, label it an approximation, state its assumptions, and validate calibration under deliberately misspecified dependence. Do not call it an exact correlated Bayesian likelihood.
- Do not multiply premise probabilities unless the needed conditional independence is established or the approximation is clearly tested and bounded. Support dependence, joint bounds, and shared assumptions.
- Use independently established labels for calibration where available. A controller's own status assignment is not ground truth. Do not train a model of reliability on its own unverified conclusions.
- Measure proper scoring rules, reliability diagrams, uncertainty coverage, calibration by task/domain and drift, and the effect of calibration failures on decisions.
- If data are insufficient, fall back to explicit conservative assumptions or robust decisions, not fabricated precision.

### 3.4 Scientific exploration under uncertainty

The research landscape may be heavy-tailed: most attempts contribute little, while a few unexpected results have disproportionate value. Investigate mechanisms that protect novelty, early-stage weak signals, rare breakthroughs, contradictory ideas, and cross-domain transfer without assuming every speculative direction deserves unlimited resources.

Define an exploration opportunity, an admissible new direction, the authorized protected resources, entry rules, the possibility of pause/re-entry, and the circumstances under which commitments can be revised. Prove any starvation or liveness guarantee only under explicit feasibility assumptions (available capacity, sufficient remaining budget, admissible actions, bounded or fair service times, and relevant authority).

A budget floor alone is not an exploration guarantee. A policy can retain protected money and never allocate a worker. A policy can also label ordinary work "exploration" to game the floor. Test both behaviors.

---

## 4. Search for an architecture, not a predetermined winner

### 4.1 Candidate universe

At minimum implement and compare the following genuinely distinct families, drawing from the Viktor candidate specification and extending it where warranted. Each must have its own meaningful decision behavior and the same underlying execution/evaluation access where possible.

| Candidate family | Required distinction |
|---|---|
| Single capable agent | A genuine long-horizon agent that manages its own context and research loop, not several parallel workers renamed monolithic. |
| Plain queue / DAG | Minimal FIFO or dependency-ready execution with no sophisticated control policy. |
| Conventional LLM coordinator | One model decomposes, delegates, integrates and revises work; charge all planning and coordination. |
| V1 decision-centred | Shared premises, exposure, commitments, and ordered rules, faithfully specified. |
| VOI/VOC and belief-based policy | Decisions driven by a justified model of information, uncertainty, cost and downstream consequences. |
| Portfolio / bandit / extreme bandit | Resource allocation between uncertain directions, including deceptive early signals and delayed rewards. |
| Artifact-tree search | Actual branching, expansion, state transition, and backup/rollout semantics if claiming tree search or MCTS. |
| Quality-diversity / evolutionary search | Diverse archived candidates, explicit niches or diversity criteria, mutation/recombination and selection where appropriate. |
| Blackboard / opportunistic system | Shared state with event-triggered knowledge contributions and local opportunities. |
| Internal market / distributed allocation | Explicit resource bids, allocation, credit conservation and payment/incentive semantics; if claiming Vickrey or another auction, implement the stated mechanism. |
| Adaptive hybrid | A justified policy that selects or composes mechanisms based on observable regime features. Include V3 A6 as a candidate, not the winner. |
| Random and simple strong heuristics | Reference controls and sanity checks, including cheapest-capable, strongest-capable, simple greedy and other sensible rules. |

Reference oracles are analytical ceilings or privileged comparators, not normal candidates. Where a complete candidate cannot be implemented, label the approximation by what it actually does and do not claim to have beaten the complete family.

Search beyond this list if literature, counterexamples or experiments suggest fundamentally different resource allocation or scientific organization mechanisms. Candidate count is not a success metric. Retain only materially distinct alternatives. Allow negative results to eliminate complexity.

### 4.2 Sources of inspiration, with a scientific filter

Explore distributed systems, formal methods, operations research, economics, game theory, decision theory, information theory, control theory, statistical mechanics, graph theory, combinatorial optimization, proof theory, scientific methodology, biological coordination and other relevant fields. Natural systems, physical processes, historical organizational systems and philosophical ideas may suggest unexpected hypotheses. An analogy is not evidence of a mechanism's effectiveness.

Examples worth investigating, not compulsory design choices:

- Flow networks, queueing theory, bottleneck-aware admission and backpressure. Use Little's Law only within its applicable conditions; it does not by itself prove that a particular queue threshold is optimal.
- Feedback control, stability, hysteresis, time-scale separation, and delayed-feedback oscillation.
- Graphs and hypergraphs, well-founded support, cut sets, dependency propagation, alternative proofs and shared costs.
- Online learning, multi-armed bandits, regret, exploration–exploitation trade-offs, robust selection under shift, and selective verification.
- Information gain, mutual information, entropy, and decision value. Information gain is not automatically scientific utility.
- Market mechanisms, incentives, principal–agent problems, and manipulation. Do not assume an internal artificial currency produces truthful bidding or improves efficiency.
- Event sourcing, transactions, idempotency, fencing, crash recovery, scheduling and memory locality.
- Formal proof checking, truth maintenance, dependency-directed backtracking, and probabilistic evidence aggregation.
- Diversity-preserving discovery, serendipity, adversarial hypotheses, and novelty search.

For each candidate mechanism provide: definition; problem addressed; assumptions; mathematical or empirical basis; integration cost; competing alternatives; a plausible failure mode; and a test that could cause it to be rejected.

### 4.3 Topology is an outcome, not a constraint

Investigate whether a flat, hierarchical, graph-based, distributed, event-driven, portfolio-based, or hybrid topology improves end-to-end performance for different research regimes. The analogy to optimized kitchen logistics is about minimizing unnecessary movement and waiting, not forcing research into a predetermined geometric shape.

Measure dependency-critical paths, duplicated context, message volume, synchronization, idle time, verification queues and recovery costs. Favor locality when it reduces total work, independence when it improves evidence or exploration, and coordination when it demonstrably pays. Allow a sequential problem to remain sequential. Allow parallel subproblems to run without unnecessary orchestration. Treat the topology as a policy variable unless experiments establish a stronger architectural necessity.

---

## 5. Stable kernel versus replaceable policy

Investigate the narrow-waist architecture as a leading hypothesis. The kernel should enforce a small set of coherent, durable invariants; scientific and optimization policies should be replaceable and testable. Do not freeze V3's Python classes, thresholds, fixed worker counts, enum values, heuristic coefficients, or algorithm names merely because they are present in code.

A suitable interface must permit several fundamentally different candidate controllers without requiring them to bypass safety, access raw secrets, mutate hidden truth, or redefine acceptance.

### 5.1 Candidate kernel responsibilities

1. **Authority and identity:** Who can propose, authorize, admit, execute, verify, accept, retract, or change constraints.
2. **Versioned research state:** Durable, unambiguous objects and lineage for goals, statements, evidence, artifacts, actions, and decisions.
3. **Provenance and support:** Distinguish what was exposed to an agent from what provides valid support for a claim; propagate changes according to explicit semantics.
4. **Resource and execution integrity:** Atomic admission, accounting, outstanding liabilities, leases, and external-effect reconciliation.
5. **Epistemic acceptance:** Enforce declared evidence contracts, independence requirements, authorization, and freshness. Do not make the kernel itself a universal scientific oracle.
6. **Policy interface:** Give controllers bounded observable state, candidate action interfaces, and auditable results without hidden world state.
7. **Recovery and replay:** Durable records, deterministic decision replay where specified, fault handling, and migration.
8. **Extension interfaces:** Versioned adapters for models, tools, domains, verification methods, new policies and resource dimensions.

### 5.2 Candidate policy responsibilities

Action ranking; search direction; resource distribution; number and diversity of agents; context selection; model/tool routing; search depth and breadth; verification strategy within minimum requirements; exploration allocation; compression and caching; procedure discovery and reuse; and adaptive switching between policies.

Changes to these policies must be versioned, tested, and confined by kernel contracts. A policy must never grant itself permission, bypass a hard resource restriction, weaken a mandatory verification requirement, or alter an approved scientific statement silently.

### 5.3 Expressibility test before freezing the interface

Implement materially distinct candidate policies over the same guarded kernel interface. Demonstrate that the interface can represent nested work, shared observations, conditional proofs, independent replication, multiple resource dimensions, human intervention, unexpected discoveries, long agent sessions, and dynamic model/tool availability.

If a candidate requires a new privileged field or a kernel change, decide whether this exposes a real deficiency or merely an attempt to evade invariants. Revise the boundary before approval and rerun the relevant tests. Do not declare an interface complete because one selected policy works.

A future model, tool, domain, verification strategy, and allocation policy should each be addable through the documented extension mechanism without modifying the stable core for the predeclared compatibility cases. Test version evolution and migration. This is an explicit scope-limited adaptability requirement, not a claim that every unforeseeable technology will fit forever.

---

## 6. Research objects, semantics and scientific integrity

### 6.1 State model

Specify the data model with identifiers, versions, type rules, ownership, visibility, lifecycle states, admissible transitions, and invariants. At minimum account for:

| Object | Essential meaning |
|---|---|
| Research goal | Versioned original question, authorized scope, acceptance criteria, constraints and owner. |
| Research question / decision | An unresolved issue and competing actions or interpretations. |
| Statement / claim | Exact proposition, domain, assumptions, quantifiers, definitions, scope, status and references. |
| Hypothesis / premise | A proposition used conditionally or under investigation, with evidence and uncertainty. |
| Evidence | Observation, source, formal certificate, computation, expert judgment or other method-specific support with provenance. |
| Proof / derivation | Explicit statement, proof dependencies, assumptions, method, checker result and environment. |
| Counterexample | Exact witness and a verification that it violates the stated proposition. |
| Artifact | Immutable or versioned document, code, data, proof, experiment, result, or useful negative finding. |
| Support record | A justified relationship between exact propositions, evidence, assumptions and validity conditions. |
| Exposure record | Materials and versions actually delivered to a worker, model or human. |
| Research branch | A direction with lineage, objective, active dependencies, candidate actions and resource obligations. |
| Execution episode | A bounded or checkpointed unit of work, with expected artifact and possible consequences. |
| Review obligation | A concrete check needed before an artifact or claim can be used at a specified assurance level. |
| Decision record | Alternatives, selected action, inputs, policy/version, rationale or trace, and resource effects. |
| Lease / operation | Scoped authority for execution, generation, reservation and external effects. |
| Human request | A precisely targeted decision, review or clarification with sufficient context and lifecycle. |

Preserve negative results, failed attempts and abandoned branches with exact conditions and reasons. A failed method is not automatically a proof of impossibility. Support equivalent reformulations and duplicate detection without merging statements with different quantifiers, assumptions, scopes, definitions or proof obligations.

### 6.2 Logical support must not be collapsed into a simple dependency DAG

A DAG of execution dependencies may be useful. It is not automatically a correct model of scientific inference.

Consider a proposition `C` established under assumptions `A` and `B`, with an alternative independent proof using `D`. Its support resembles `(A AND B) OR D`, not one undifferentiated set of incoming edges. A refutation of `A` removes the first unconditional support route but need not remove the second. If the artifact proves `A => C`, refuting `A` does not invalidate the conditional theorem itself. If all we know is `A => C` and `A` is false, it does not follow that `C` is false.

Define typed edges or equivalent support structures for at least:

- Assumes as true for a conditional derivation.
- Establishes a proposition under explicit assumptions.
- Uses an independently valid established claim.
- Reads or is exposed to a claim or source without assuming its truth.
- Tests, attempts to refute, or searches for a counterexample to a proposition.
- Provides an alternative valid support route.
- Supersedes or retracts a statement, source, artifact, or justification.

Represent support so that circular self-justification cannot establish a claim in the absence of a grounded derivation. Choose a sound treatment of cycles (for example, explicit well-founded proof certificates or grounded fixed-point semantics appropriate to the logic). Do not confuse a productive iterative research loop with circular logical evidence.

Never mark every descendant premise false solely because an ancestor loses support. Distinguish **refuted**, **unsupported**, **conditional**, **under review**, **conflicting**, and **established under a named framework**. Define how a previously refuted premise can be reconsidered after new evidence, and how restoration affects dependent work. Preserve the old historical artifact and change its current admissibility rather than erasing its history.

`independent_support = True` is insufficient. Independence and support must be backed by inspectable, versioned records and a verification method. Independence is not achieved merely by calling a different model vendor.

### 6.3 Epistemic status and acceptance

Define distinct statuses for the claim, its proof or evidence, its artifact, its authorization, and its availability for downstream use. A single status flag must not conflate them. Establish a typed promotion and retraction protocol.

For mathematics, require as appropriate:

- Exact definitions, quantifiers, domains, assumptions, and theorem statement identity.
- A proof independently checked against that statement; when machine formalization is feasible, an appropriate proof assistant such as Lean or another justified alternative.
- The checker version, dependencies, imported axioms, admitted statements, environment and reproducible proof artifacts. Reject unapproved gaps, `sorry`/admitted theorems, unapproved axioms, or untrusted shortcuts. Check theorem identity and hidden assumptions, not merely successful compilation.
- Independent mathematical review of correspondence between the human question and formal statement, proof scope, novelty, meaningfulness, and any residual informal steps.
- Exact counterexamples checked against the original statement and assumptions.
- A clear distinction between numerical evidence, empirical testing, symbolic derivation, conditional proof, and unconditional proof within a specified formal system.

A formally verified theorem may be old, trivial, irrelevant, conditional on an unwanted axiom, or a solution to the wrong formalization. Correctness, novelty and relevance require distinct checks. Do not claim a new result if the literature search only establishes that the agent did not find it. Use appropriately qualified novelty claims and independent expert review.

For physical sciences later, add instrument calibration, uncertainty propagation, data provenance, experimental design, controls, replication, competing hypotheses and limits of inference. Empirical agreement is not a proof of absolute physical truth. A simulator can demonstrate only consequences of its specified model and assumptions.

### 6.4 Information isolation and contamination

Record exactly which sources, summaries, model outputs, tool results and prior session history were passed into each execution. Distinguish explicit declared justification from possible exposure. Summaries inherit relevant source lineage. A model's emitted reasoning summary is a reported explanation, not evidence of its complete internal causal computation.

Support both efficient sharing and independent evaluation. Identical requests may be coalesced only if their purpose and validity requirements permit it. Never merge independent replication or blinded verification merely because the textual request is identical. For high-impact checks, make author blinding, source separation, independent tools and diverse verification approaches available as policy options.

---

## 7. Execution, concurrency, resource accounting and recovery

### 7.1 Explicit operational semantics

Define a state-transition system before implementation. A candidate lifecycle is:

```text
PROPOSED -> VALIDATED -> ADMITTED -> DISPATCHED -> RUNNING
         -> RESULT_RECEIVED -> SETTLED / RECONCILING
         -> REVIEW_PENDING -> ACCEPTED / REJECTED / QUARANTINED
```

These are illustrative labels; real execution, accounting and epistemic states may require separate orthogonal state machines. Explicitly model partial failures, abandonment, waiting, cancellation, lease expiry, retries, supersession, review failure and recovery. Define atomicity boundaries, permitted concurrent transitions, the exact record written at each boundary, and the conditions under which an operation can be resumed or repeated.

Admission must check authority, versions, required dependencies, resource budgets, completion/verification obligations, availability, and risk constraints. An action proposal is data, not authorization. A provider response, tool output, or LLM statement must not acquire permission to execute an external action.

### 7.2 Ledger and multi-resource constraints

Use a clear resource model supporting distinct limits, including currency or credits, tokens/quotas, worker slots, verifier slots, time, human attention, and relevant tools. Not every resource is interchangeable. Define whether a given cap is enforceable, estimable, or externally controlled.

For a scalar budget `B`, a simplified invariant is:

```text
confirmed charges + outstanding reservations + unresolved liabilities
+ protected uncommitted obligations <= B
```

Each liability must be represented once; reserved allocations and protected reserves must not be double-counted. Extend this invariant to resource vectors where appropriate. Define exactly what is included in each account, how obligations move between accounts, and under what external contracts a bound on actual spending can be guaranteed.

Mandatory properties:

- Reserve before dispatch. Atomic check-and-reserve under concurrent execution.
- Track uncertain charges after timeouts or ambiguous external responses. Do not assume a cancelled worker implies a refunded provider call.
- Settle to the actual observed charge; never silently clamp a higher invoice to available capacity. If the provider violates the assumed upper bound, record the full liability, raise an explicit violation, stop further affected admissions, and follow the authorized escalation process.
- Preserve speculation accounting through retries, timeouts, cancellation, child work, branch renaming and late settlement. Count resources spent under an assumption according to the recorded admission-time obligation, not solely its current status.
- Define verification reserves for both checking assumptions and finishing the acceptance of produced artifacts. A required verifier must not be starved by workers that consume every available resource.
- Protect exploration according to the declared exploration contract, including management spend and other privileged charge paths. Define legitimate exceptions and authority.
- Meter planning, context retrieval and processing, logging, tool invocations, failed actions, retries, reconciliation, and verification. Do not charge only successful worker steps.
- Reject invalid costs, NaN, infinities, inconsistent units, duplicate obligations and invalid transitions. Use representations suitable for exact accounting (for monetary accounting, generally fixed units or decimal arithmetic rather than unguarded floating-point accumulation).
- Use idempotency keys tied to logical intents, not merely unique dispatch attempts. Specify the provider-side behavior required for safe retry. Distinguish exactly-once local state transition from exactly-once external execution, which cannot generally be promised without an appropriate external contract.

### 7.3 Concurrency and fencing

Capture an immutable input-version snapshot, applicable context, tool/model/procedure versions, authorization, and generation/fencing token at admission or actual dispatch. Never reconstruct the versions from current state when a delayed result arrives.

Validate the lease generation, authority, input versions, status, acceptance criteria and required proof obligations in the same durable transaction that publishes a result. Stale or revoked results may remain candidates, but must not update the accepted state or its progress counters as if valid. A result arriving late must not overwrite a newer artifact through identifier collision.

Test cancellation races, expired leases, duplicate callbacks, network partitions, reordered events, simultaneous reviews, version updates during a check, external operations continuing after timeout, and delayed results after recovery. A simulated single-threaded event loop is not proof of distributed atomicity.

Preemption should be useful only when the benefit exceeds restart, sunk cost, and provider liabilities. Free a worker slot only when the relevant execution capacity really becomes available; distinguish logical revocation from physical cancellation. Verify that the system remains live under backpressure, nested tasks, conflicting obligations and unavailable reviewers.

### 7.4 Durable execution and replay

Specify append-only or equivalent tamper-evident event records; snapshots and recovery; schema and policy migration; artifact versioning; transactional external-effect intents/outbox; and reconciliation. Select the actual persistence technologies after considering workload, fault model and testability.

Deterministic replay means that recorded inputs, model/tool outcomes, random draws and policy versions reproduce the recorded decisions and state transitions. It does not mean rerunning a remote nondeterministic model will produce identical content. Support both trace replay and independent re-execution where meaningful. Demonstrate crash recovery from each material transaction boundary with no hidden loss of obligations or accepted knowledge.

### 7.5 Scheduling, backpressure and stability

Define the conditions under which admission must pause, which work is allowed to continue, and how necessary verification, reconciliation and dependency-unblocking tasks retain capacity. Avoid fixed thresholds unless justified by workload evidence. Investigate queue stability, service rate estimation, critical-path scheduling, priority inversion, bounded work in progress, fairness and adaptive resource capacity.

A policy that eliminates all concurrency when a verification queue is large may deadlock essential premise resolution or underutilize available independent capacity. A policy that never throttles can overwhelm humans and verifiers. Test both. Do not prove liveness under assumptions that silently exclude the failure modes the system is intended to handle.

---

## 8. Human–AI collaboration as part of the research architecture

The research laboratory is neither an autonomous black box nor a traditional chat application with agents attached. Humans and agents operate over the same versioned scientific objects and may contribute, challenge, annotate, branch, verify and accept work subject to role and authority.

Define collaboration contracts that enable the future interface to provide:

- A shared live view of questions, branches, claims, proof obligations, artifacts, verified results, disagreements, resource usage and blockers.
- Conversations anchored to exact versions of a statement, proof step, artifact, experiment, or decision. A message can create a typed action or review request without manually copying the context across tools.
- Clear separation between observed actions, reported model explanations, independent evidence and human interpretations.
- A concise researcher-facing diff: what changed, why it matters, which decisions are needed, and what is already independently checked. Full history remains available on demand.
- Human requests containing the smallest sufficient decision package, exact question, options, relevant evidence, uncertainty, expected impact, and permissible resolution. Avoid requiring a specialist to read an entire agent conversation to answer a narrow mathematical question.
- Human assignment, reassignment, expertise and availability, independent review, disagreements, conflict-of-interest handling, and escalation rules. Preserve attribution and authorship; do not automatically claim ownership of a contributor's scientific discovery.
- A versioned intervention mechanism: correction, branch, pause, stop, re-prioritize, amend a goal, request replication, retract approval, or change resource limits through authorized actions. Show which running and accepted work is affected.
- Asynchronous collaboration without mandatory coordination meetings or per-step manual approval; release resources while waiting where safe. Track attention as a constrained resource.

Assess end-to-end researcher time, review backlog, unnecessary context reconstruction, interruption rate, wrong or duplicated work, and time from a useful contribution to its availability. Validate human workflows with real or representative researchers before declaring usability or human-efficiency gains. If only simulated human reviewers are used, disclose the limitation.

Do not claim access to private chain-of-thought or other non-exposed internals of closed models. Record available reasoning summaries, structured plans, actions, tool outputs, decisions, and generated artifacts with their correct interpretation. A future provider agreement is not an existing capability.

---

## 9. Model, context, tool and procedure optimization

### 9.1 Model and tool routing

Model selection must be based on the task, required capabilities, observed quality, verification cost, latency, resource availability and uncertainty. Do not permanently assign "creative" work to one vendor and "verification" to another by reputation alone. Evaluate actual models and versions on relevant tasks; update estimates with drift and use calibration or fallback when history is weak.

Preserve provider-independent contracts. Track model version, context limit, tool support, execution environment, pricing/quotas, observed reliability, permission boundaries and outstanding requests. Distinguish latency and availability changes from intelligence changes. Support local models and deterministic tools where their end-to-end contribution is favorable. Ensure verifier capability is appropriate to the claim rather than simply selecting the cheapest model.

### 9.2 Context optimization

Minimize unnecessary context while protecting the information necessary for valid reasoning. Evaluate retrieval, summarization, incremental context, reusable sessions, exact source references, structured state and context expansion. Record actual delivered materials and their versions.

The V3 hypothesis that a narrower context while premises are uncertain can reduce contamination, and a broader context after confirmation can improve reasoning, is worth testing. It is not a law of model behavior. Broad context can improve or degrade quality; confirmed premises can later be withdrawn; focused context can omit a decisive counterexample. Compare tiering with relevance-based selection, uncertainty-aware retrieval, context budgets, and other alternatives. Measure cost, error, omissions, contamination, correction latency and verification burden.

### 9.3 Reuse and procedure compilation

Cache exact observations or artifacts only under explicit compatibility conditions. Semantic similarity nominates candidates for reuse; it does not establish equivalence. Define cache keys, versions, assumptions, environment, authorization, freshness, and invalidation. A reused result must satisfy the receiving task's evidence and independence requirements.

A compiled or automated procedure must have specified input/output semantics, valid domain, checked behavior, versioning, costs, uncertainty, failure modes and fallback. Estimate realistic demand and savings, including implementation, testing, integration, monitoring and maintenance. Do not assume every compiled procedure is cheaper or more accurate than an LLM.

If evaluating premise verification and compilation together, measure their interaction. Compiling first may make an investigation cheaper and change the value of verifying premises; verifying first may prevent compiling a procedure for invalid work. Neither order is universally optimal. Use independent toggles and interaction experiments. Account for nonstationarity, pending in-flight work, and the risk of a procedure becoming applicable or invalid while execution is underway.

### 9.4 Self-improvement and governance

The kernel may improve through accumulated evidence, verified procedures, reusable lemmas, calibrated routing, and tested policy updates. Distinguish these from training model weights and from recursive self-improvement. Do not claim RSI simply because a system has persistent memory or chooses its next policy.

Policy changes must occur within explicit authority, versioned configurations, separate evaluation, rollback and failure containment. A learned policy must not silently rewrite evidence acceptance, budget, research goals, tenant access or authority boundaries. Prevent optimization on its own unreliable status labels from creating self-reinforcing false confidence. Investigate exploration for learning counterfactual policy outcomes where cost and authorization permit.

---

## 10. Mandatory independent audit of the V3 code

Treat this section as a minimum set of concrete audit targets, not an exhaustive bug list. Reproduce each applicable issue against the exact supplied version and provide a failing regression test or a reasoned demonstration. Add other defects discovered. For each item, report whether confirmed, rejected, already fixed, or untestable and show evidence. Do not assume any fix is valid without retesting.

| ID | Audit target in supplied V3 | Required investigation and regression condition |
|---|---|---|
| V3-01 | `Premise.update_belief_correlated` and `calibrated_p_true` | The caller can supply a posterior incorporating previous evidence, then the update re-adds the entire evidence history. Compare a stable prior/joint-likelihood calculation with sequential updates across repeated observations; exercise the actual dispatch path, not just the unit test with a fixed prior. |
| V3-02 | `correlation_rho`, effective sample size, and `p_surv` | Effective sample-size weighting is an approximation; modeled correlation and conditional independence require validation. Check dependent premises and correlated false positives; do not manufacture certainty through repeated consensus. |
| V3-03 | `observe_premise_truth` | Some updates use controller-confirmed/refuted status as a truth label. Separate independently established truth labels from self-generated beliefs; demonstrate behavior under systematic verifier error. |
| V3-04 | `BudgetLedgerContract.settle` and `reconcile_uncertain` | Actual charge is clipped to `avail`. Inject an invoice above the reservation and show that the full liability and violation remain visible. Test invalid arguments, duplicate settlement, partial charges, multiple unresolved operations, and repeated recovery. |
| V3-05 | Speculation accounts and timeouts | Timeout removes active speculation exposure; reconciliation does not restore the assumption-attributed charge. Check repeated charged timeouts, partial cancellations, premise status changes between dispatch and settlement, retries and branch renames. |
| V3-06 | Protected exploration and verification | `charge_management`, verification paths and fallback `is_exploration=True` can undermine a meaningful exploration commitment. Test resource floors, actual scheduling opportunity, management charging, reserve exhaustion, and protected artifact-finalization costs. |
| V3-07 | `cancel_midflight_lease` | Assumes a fixed 35% sunk charge and 65% refund. Test providers that charge the entire request, cannot cancel, confirm partial charge later, or return ambiguous outcomes. No refund may be booked without the applicable contract or evidence. |
| V3-08 | `accept_artifact_cas` and artifact creation | Execution result versions are constructed from the current premises at completion, not an immutable dispatch snapshot. Inject a changed premise, model, procedure or goal version midflight; stale output must not be accepted or advance branch progress. |
| V3-09 | Lease lifecycle and progress | `steps_completed` changes before CAS success, some unsuccessful execution paths leave leases active, and logical preemption does not immediately free simulated capacity. Test duplicate callbacks, stale successes, rejected artifacts, timeouts and both logical/physical slot semantics. |
| V3-10 | Conflict and support semantics | Refutation cascade marks all downstream premises false; `independent_support` is a bare boolean. Test alternative derivations, conditional theorems, unsupported descendants, cycles, retraction and restoration, and conflict blocking for affected acceptance. |
| V3-11 | Verification events | `VERIFY_ARTIFACT` reads `true_value` directly; conflict resolution uses authoritative truth. Separate reference/world truth from fallible worker/verifier outputs. Exercise false acceptance, false rejection, common-mode error, stale verification and independent certificates. Check the apparently unused `byzantine_verifier_fp` setting. |
| V3-12 | Hidden-state exposure | Candidate policies receive the mutable `ResearchKernelState`, including `true_value`, `true_payoff` and other hidden labels. A6 even reads `br.true_payoff` in a condition, despite the accompanying comment. Enforce structural observable-state isolation and test unauthorized access. |
| V3-13 | `compute_clairvoyant_oracle` | It uses rounded costs, approximate model efficiency, fixed compilation choices and expected costs; these do not establish a rigorous upper bound. Prove the conditions for the reference or construct exact small-world comparisons and valid relaxed bounds. Never clip ratios that expose a broken reference. |
| V3-14 | Dynamic oracle / serendipity | The denominator adds policy-dependent spawned payoff without a consistent cost/time model. Discovery selects a true premise from hidden truth and produces a guaranteed high-payoff branch. Test a common latent environment with costly, uncertain discovery, low-value anomalies and dead ends. Test actual latent-premise introduction if claimed. |
| V3-15 | Candidate fidelity | `A1_MonolithicGreedy` shares multiple worker slots; `A5_BudgetedMCTS_VoI` has no genuine tree rollouts; `A4_MarketAuction` is not a complete auction implementation. Give each claimed architecture its real semantics or relabel the heuristic honestly. Include a genuine strong single-agent baseline. |
| V3-16 | Fairness and compilation | Compiled execution is assigned 97% success and very low cost, with compilation available principally to A6. Compare equal capability access, measured or varied procedure costs, compilation failures and implementation overhead; isolate the contributions of allocation, compilation and context. |
| V3-17 | Coupling-law ablation | `use_coupled_laws` primarily gates context tiering; the ordering of premise VOI and compilation is unchanged in the two variants. Implement separate independent toggles and a factorial experiment for ordering, post-compilation re-evaluation and context selection. |
| V3-18 | Execution-time semantics | A running action can be treated as compiled at completion if the registry changed midflight. Pin model/procedure capabilities and chosen execution method at dispatch. Verify that outcome distribution and cost match the method actually used. |
| V3-19 | Randomness and inference | Identical seeds with policy-dependent RNG consumption do not imply shared stochastic outcomes. Use stable keyed random draws or a justified coupling. Distinguish ratio of expectations from mean of ratios. Report uncertainty, paired effect sizes, multiplicity and reference failures without clipping. |
| V3-20 | Claims of formality and time | Sixteen hand-written tests are not exhaustive formal verification. Simulated event ticks are not measured real wall-clock. A hard event-count cutoff is not a defined scientific deadline; settle/reconcile outstanding obligations at termination. |
| V3-21 | Scope of benchmark and output | The code reports six scenario families, seven implementations and a small phase sweep; it does not implement the complete Viktor protocol, sealed families, actual multiobjective Pareto selection, or real-model pilot. Verify what is actually executed and label all unimplemented claims. |
| V3-22 | Persistence and authority | In-memory classes and an event loop do not supply real durable transactions, multi-user authorization or crash recovery. Test integration against the chosen persistence and execution contracts before claiming production guarantees. |

Do not simply patch V3 and declare victory. Determine whether the defects reveal more fundamental conceptual problems, whether the implementation should be discarded or reused, and whether a different architecture avoids the failure class more naturally.

---

## 11. Independent benchmark — build the measurement instrument first

### 11.1 Separation of roles and information

The environment owns hidden truth and stochastic dynamics. The policy sees only a strictly defined observable interface. Workers and verifiers receive only authorized inputs. A reference evaluator may access hidden truth for scoring. The simulator must not give the evaluated controller access to evaluator-owned state.

Design this separation structurally, not as a comment instructing a policy not to read a public field. Use independent components or read-only typed views. Add tests that try to obtain truth, bypass budgets, alter the environment, alter scores and exploit evaluation artifacts. The simulator and score implementation must be reviewed independently from the favored candidate. Do not let the same unchecked LLM grade its own discoveries.

### 11.2 Equal comparison contract

For every candidate, record the available tools, models, verification methods, resource budgets, worker capacities, initial information, deadline, optimization/tuning budget, and actual implementation effort. Share common components wherever their function is not the experimental treatment. Explicitly separate architecture effects from superior models, extra context, extra memory, extra tool access, or different computational assumptions.

A baseline must have a genuine chance to win the regimes for which it is designed. Include simple baselines and favorable cases for each alternative. Avoid artificially degrading a single agent by imposing the multi-agent architecture's unnecessary overhead. Count its actual planning and execution resources under the same overall budget. Measure any unavoidable framework overhead separately.

Pre-register scenario distributions, metric definitions, acceptance margins, parameter-tuning budgets, primary comparisons, stopping rules, and held-out seed procedure before inspecting final evaluation results. Use tuning data only for tuning. Any change after freeze creates a new benchmark version, with all affected contestants evaluated again and the change history retained.

### 11.3 Scenario suite

Use the Viktor 12 public + 2 sealed families as the minimum intended coverage, subject to independently validating the specifications. Add materially different failure regimes where needed. Explicitly create workloads hostile to the proposed architecture.

| Family | Essential property |
|---|---|
| F01 | Central realistic mixture; no deliberately privileged architecture. |
| F02 | Many cheap independent operations; minimal control should be competitive. |
| F03 | Deep tightly coupled chains and shared reasoning context; genuine single-agent strength. |
| F04 | Rare high-value directions, misleading early signals, late rewards and attractive dead ends. |
| F05 | Common uncertain foundations, overlapping support, cheap/expensive discriminating observations, uncertain verification. |
| F06 | Correlated author/reviewer errors, imperfect verifiers, contested results and different verification methods. |
| F07 | Nonstationary model skills, price, latency, availability, quotas and new capabilities. |
| F08 | Repeated work, partial applicability, reuse, procedure discovery, cache invalidation and expensive compilation. |
| F09 | Crashes, duplicates, delayed responses, stale results, partial external effects, ambiguous billing, retractions and recovery. |
| F10 | Deep branching/refinement, informative versus misleading search signals, artifact lineages and long horizons. |
| F11 | Premises mostly true, missing or incorrect declared dependencies, high coordination overhead; hostile to premise-heavy control. |
| F12 | Large concurrent pools, heterogeneous worker capacities, limited time, verifier and human bottlenecks. |
| H1/H2 | Independently generated sealed evaluation regimes, inaccessible during tuning. |

Add variations in problem complexity, graph topology, number of workers/verifiers, rates of hidden dependency, prevalence of false premises, dependency strength, evidence quality, degree of novelty, cost distributions, human availability, time pressure, task duration, cancellation semantics, and context relevance. Include empty or trivial worlds, impossible goals, no feasible actions, all/none true premises, no useful discoveries, extreme or adversarial inputs, and situations in which a controller's sophisticated machinery should be switched off.

Open-world novelty cannot be adequately represented by a fixed pool of labeled solutions alone. Construct discovery-capable worlds with hidden opportunities that can emerge through several different actions, uncertain value, nonproductive anomalies and competing interpretations. Keep the latent environment and observation rules consistent across candidates. Such worlds test response to discovery dynamics; they do not prove genuine conceptual originality.

### 11.4 Ground-truth and oracle validity

Use multiple reference levels, and label each correctly.

1. **Random/simple reference:** sanity and normalization where appropriate.
2. **Exact small-instance optimum:** enumerate or solve the specified finite control problem with validated transition and objective semantics, under the exact information and resource constraints stated. Cross-check independently with exhaustive enumeration on small cases.
3. **Parameter-clairvoyant reference:** knows model/environment parameters, not necessarily future random outcomes. Compute the expected optimum only where tractable and specify any approximation.
4. **Outcome-clairvoyant or relaxed bound:** may be a generous ceiling. Prove that its relaxation includes all feasible paths being compared and does not accidentally exclude affordable solutions through rounding or unjustified costs.

A knapsack over initial branches is not an exact optimum for a stochastic, adaptive, asynchronous, dynamic discovery problem with dependencies and shared setup costs unless those reductions are proved. Rounding costs upward, mandatory compilation expenditure and expected stochastic execution costs can invalidate an alleged upper bound. If a reference is approximate, label it as a heuristic reference, not a rigorous ceiling.

If reporting competitive ratios, specify the mathematical object. For a distribution of worlds, `E[U_policy] / E[U_reference]` and `E[U_policy / U_reference]` generally differ. Handle zero or negative scores and reference denominators by a predeclared rule; do not silently coerce them. If an asserted upper bound is exceeded, retain the observation, investigate the reference and invalidate affected conclusions until resolved. Do not use `min(1, ratio)` to conceal violations.

In a policy-dependent discovery environment, the reference must operate over the same underlying latent world and discovery rules, not a different ceiling depending on how much the tested policy happened to discover. If this is not feasible, use a clearly defined weaker reference and report comparable primary outcomes without a misleading competitive-ratio claim.

### 11.5 Scoring and scientific meaning

Use verified, distinct outputs that satisfy the task contract as the central result. For synthetic experiments, a useful proposed utility is:

```text
U = sum(value of distinct valid accepted results)
    - penalty for false accepted results
    - penalty for duplicate or misrepresented results
```

Define penalties and value distributions before evaluation. Include high-impact false claims and cases where a false accepted result causes downstream work. Do not award full credit for an unverified candidate or a result invalidated before the declared evaluation horizon. Track legitimate useful intermediate results separately and define when they are scientifically distinct.

Report at least:

- Primary scientific utility and absolute valid outcomes.
- False acceptance and false rejection rates; quality, relevance and distinctness of results.
- Cost to a usable verified result, including failed work and verification; actual resource expenditures and unresolved obligations.
- Time to first valid result, time to high-value result, makespan, and throughput at a fixed resource/time limit.
- Model tokens and tool usage, control overhead, context overhead, repeated work, and cache/compilation costs.
- Human review minutes, requests, interruption burden, review latency and accepted output per unit of expert time where measured.
- Rare-result discovery and capture, exploration opportunities, diversity, recovery from misleading early signals, and negative results.
- Queue lengths and utilization, wasted work from invalidated dependencies, cancellation benefit and actual recovery costs.
- Safety, accounting, provenance, verification and authorization violations.
- Calibration, sensitivity, robustness under distribution shift and adverse regimes.

Measure Pareto trade-offs rather than assigning a misleading universal aggregate rank. A candidate may be preferred on scientific value subject to a cost bound, or on cost at a specified output quality. Report failure regimes and the conditions of any recommendation.

### 11.6 Experimental and statistical discipline

Use reproducible seeded environments, stable world identifiers, and keyed randomness (for example by world, operation type, object, attempt and latent factor) or another justified common-random-number design. Matching initial seeds alone is insufficient when policies consume draws differently. Make stochastic policy choices distinct from environment outcomes. Explain any coupling assumptions and verify that marginal distributions remain correct.

The Viktor protocol proposes 200 tuning settings per candidate (up to 20 declared parameters), 500–2,000 held-out evaluation seeds per family, 1,000 replay runs, and 100,000 generated event sequences. These are **starting design commitments**, not evidence of adequacy or universal statistical constants. Conduct power/precision and coverage analysis, pre-register any justified adjustments, and do not weaken them after seeing a disappointing result. Count tuning and pilot expense in the research budget. Report actual sample sizes, exclusions, failed runs and seeds.

Use paired comparisons where justified by the experimental design; report effect sizes, confidence intervals and raw distributions, with appropriate treatment of multiple comparisons and clustering across families. Predefine the target populations and whether averaging gives equal weight to families or worlds. Examine variance, tail risks and worst relevant regimes. P-values alone are insufficient. Do not claim phase transitions from a coarse parameter grid without a precise definition and supporting evidence; call it a regime map if that is what it measures.

Run mechanism ablations with equal access and independent switches, including interactions. Test alternative thresholds and sensitivity to parameter perturbations. Detect overfitting to the simulator, benchmark exploitation, and metric gaming. Test the simulator against simple analytically tractable cases and independent reference implementations before releasing any candidate results.

---
## 12. Formal verification, fault injection and adversarial campaigns

### 12.1 Explicit invariant register

Specify every invariant as a precise proposition over the kernel state and transition system. For each one, document assumptions, ownership, enforcement point, affected operations, proof or test method, and a concrete falsifying example. Separate safety (bad states cannot be reached under the stated assumptions) from liveness (specified progress eventually occurs under stated feasibility and fairness assumptions).

The following are mandatory minimum families. Refine them into independently checkable properties; do not weaken them to match an implementation.

| ID | Invariant or progress property | Minimum adverse case |
|---|---|---|
| I01 | Authorization and isolation: every privileged state transition and external effect has valid scoped authority; no cross-project or cross-user disclosure. | Expired authorization, unauthorized worker, forged tool output, cross-tenant artifact reference. |
| I02 | Resource integrity: admissions and accounting obey documented resource bounds and record full liabilities, including unresolved external outcomes. | Concurrent reservations, underestimated invoice, cancellation charged in full, repeated settlement and recovery. |
| I03 | Intent and execution integrity: duplicate or stale execution cannot duplicate a local accepted transition or grant new authority. | At-least-once callback delivery, zombie worker, lease renewal, crash before/after dispatch. |
| I04 | Version consistency: accepted results and checks bind to the exact statement, inputs, authority, and applicable versions used. | Premise or goal changes while a worker or verifier is in flight. |
| I05 | Epistemic acceptance: a claim cannot be promoted without the evidence contract appropriate to its type and assurance level. | Invalid formal proof, altered theorem, numerical evidence passed off as proof, verifier fabrication. |
| I06 | Grounded support and retraction: loss of a support route changes downstream eligibility correctly; alternate valid support and conditional theorems survive. | Cyclic self-support, OR/AND support, refuted antecedent, restored evidence and simultaneous retractions. |
| I07 | Provenance and verification independence: exposure, declared support and actual certificates are distinguishable and preserved; independent checks are not silently merged. | Hidden shared source, summary lineage, duplicate independent tasks, reused contaminated session. |
| I08 | Protected progress: under stated feasibility assumptions, accepted commitments, necessary verification, reconciliation, and admissible exploration receive the contracted service. | Saturated verifier, repeated urgent work, nested subtask, unavailable human and exploration starvation. |
| I09 | Recoverability and reproducibility: after faults, no accepted state or tracked obligation disappears; replay reproduces recorded kernel decisions under its contract. | Process crash, duplicate events, out-of-order delivery, partial database write, model/version migration. |
| I10 | Goal integrity and change control: progress corresponds to the current authorized objective; an agent cannot silently substitute an easier question or weaken acceptance. | Task drift, rewritten quantifiers, forged completion, policy self-modification. |
| I11 | Termination and bounded amplification: propagation, repeated checking, speculative branching and recovery work cannot expand without the required resource and control obligations. | Cascading revocation, cyclic proposals, mass artifact fan-out, retry storm, repeated ambiguous checks. |
| I12 | Security boundaries: untrusted content and code cannot redefine control rules, access secrets, bypass sandboxing or issue unauthorized irreversible actions. | Prompt injection in a paper, malicious code dependency, untrusted MCP/tool response, artifact containing instructions. |

If a property is conditional, express the exact condition. For example, no absolute actual-spend bound can follow from local reservation arithmetic if an external provider is allowed to issue unbounded charges. Specify the provider bound, or claim only the enforceable local property plus complete liability detection and containment.

### 12.2 Verification methods

Use a layered approach rather than equating one test technique with complete correctness:

1. Derive mathematical properties and proofs where the model is sufficiently precise.
2. Write a small formal state-machine specification for the critical contracts. Use a suitable formal method such as TLA+/PlusCal, Alloy, a proof assistant, or another justified method. Define the exact explored state space and checked properties; identify assumptions excluded from the model.
3. Implement property-based and model-based testing against an independent reference state machine. Generate sequences of interleavings, invalid transitions, duplicates and faults; minimize failing traces to readable counterexamples.
4. Execute deterministic regression tests for every discovered defect, including V3-01 through V3-22.
5. Execute integration tests across actual persistence, worker, verifier, scheduler, external-effect and authorization boundaries.
6. Run load, stress, soak, recovery and adversarial campaigns across relevant operating regimes. Measure overhead and verify that telemetry reflects actual behavior.
7. Have an independent reviewer challenge the model, assertions, test generators, coverage assumptions, implementation, and interpretation. Independence should include method and evidence access, not merely an additional model name.

Passing tests are necessary but not sufficient to prove absence of bugs. A finite model check establishes the stated properties for the modeled state space, not every production behavior. A proof of an invariant establishes the invariant only under its assumptions; compare those assumptions to the implementation and external contracts.

### 12.3 Fault campaigns

At minimum exercise all seven cascade scenarios identified in the Viktor audit when their exact definitions are accessible. If not, build explicitly labeled independent analogues from the failure classes in this mandate, run them, and leave exact source-specific coverage open. Add cases not covered there. The intended protocol includes exhaustive small-model exploration, at least 100,000 generated event sequences as a starting coverage commitment, and fault campaigns up to ten times nominal fault rates where meaningful. Define nominal rates, coverage, interactions and limits before running; do not treat sequence count alone as evidence of meaningful coverage.

Stress at least the following combinations:

- A popular premise is retracted while many workers and verifiers are active, including a conditional proof and an independently supported theorem.
- All worker budgets are committed while mandatory verification and reconciliation are waiting.
- Multiple independent reviewers produce mutually incompatible evidence, and their error processes share a common source.
- A model timeout is followed by retry, delayed charge, and arrival of the original answer after a new lease is issued.
- A procedure is replaced or invalidated during execution; some sessions retain its old context.
- A new research direction enters while urgent short tasks continuously arrive and early signals are misleading.
- The project owner changes the goal or revokes access during a long autonomous episode; useful independent artifacts must remain available under their own valid permissions.
- The scheduler, database, tool provider and/or verifier fail in different orders; the system must recover without inventing a completed result.
- A malicious or faulty policy attempts to abuse exploration labels, split a goal into many tasks, forge verification, suppress failures, or infer hidden benchmark labels.
- Reviewer unavailability and scarce human attention coexist with a growing queue. Necessary independent work must continue where possible without silently weakening acceptance.

For each failure, document severity, affected invariants, minimal reproducible trace, root cause, repair, regression, and whether the failure suggests a change to the kernel boundary rather than a local patch.

### 12.4 Security and privacy are kernel constraints, not optional features

Define the threat model: untrusted agents, untrusted research documents, untrusted tools and dependencies, compromised credentials, hostile or erroneous callbacks, internal mistakes, adversarial benchmark policies, and inappropriate cross-project data reuse. Consider confidentiality, integrity and availability.

Required controls include scoped capabilities and least privilege; tenant/project separation; input and output validation; sandboxed code execution with explicit resource and network limits; secrets management; authenticated and replay-protected external operations as applicable; audit records; data retention and deletion rules; and controls against indirect prompt injection. A model may propose an action but cannot interpret untrusted text as an authority grant.

Define the handling of proprietary research, unpublished manuscripts, sensitive datasets, credentials and third-party intellectual property. Model calls and context retrieval must respect data-sharing permissions. When independent work is shared, preserve authorship and contribution provenance. Avoid collecting private data that is not required by the scientific task.

Do not claim compliance with any named security standard without a separate scoped assessment. Do not claim resistance to every conceivable attack. State the tested threat model and residual risks.

---

## 13. Real-model and human validation — mandatory bridge beyond simulation

A synthetic tournament can falsify some architecture ideas, reveal resource trade-offs and validate controlled properties. It cannot establish real research productivity by itself. Therefore, the final decision must include empirical work on actual model behavior and a representative research workflow.

### 13.1 Calibration of the simulation

Measure actual authorized model and tool behavior on a diverse, representative task set: successful completion, correction effort, verification error, cost, token usage, latency, timeout/retry, context sensitivity, difficulty, correlation of errors, and performance across domains. Do not fit every parameter to a tiny dataset or assume stationary independent outcomes.

Use these measurements to calibrate distributions and uncertainty ranges, not to assert that the artificial world is a complete model of science. Keep calibration tasks separate from the final evaluation tasks. Document observed mismatches and uncertainty. Test whether the simulator predicts architecture ranking and practical differences on held-out real runs. If the prediction fails, revise the model transparently and rerun the affected tournament before approval.

The Viktor protocol proposes a real-LLM pilot of up to approximately 11,650 calls, including approximately 2,650 calibration calls and up to 9,000 calls comparing leading candidates and baselines. This is a proposed envelope, not an instruction to spend that many calls automatically. Determine actual provider availability and price, establish a power/precision rationale, and predeclare a reduction order. Execute a properly sized pilot using only already-authorized resources. If the full pilot is unavailable, perform the feasible subset and complementary local validation, report the missing evidence, and continue other work without asking the owner to set a budget. Do not claim this pilot was completed unless actual logs exist.

### 13.2 Mathematics-first evaluation

Use a layered evaluation suite rather than one familiar benchmark:

- Known mathematical tasks with verified solutions for initial calibration and regression. Identify possible training-data overlap; known tasks alone are not evidence of scientific discovery.
- Generated, held-out mathematical instances with independently computed or formally checked ground truth. Vary complexity, dependencies and the number of alternative strategies.
- Formalization and proof-repair tasks, including misleading problem translations, conditional statements, unsupported axioms and hidden proof gaps.
- Counterexample search, constructive mathematics, symbolic manipulation, exact computation and proof search. Include tasks that benefit from deterministic tools and tasks that require long coherent reasoning.
- Multi-step investigations where useful subresults change later decisions, including incorrect assumptions and surprising observations.
- A small, independently curated research frontier or open-ended mathematical investigation where the answer is not supplied to the agents and reviewers can assess correctness, scope and potential novelty. Choose problems with meaningful tractable verification and credible expert relevance; do not promise a Millennium Prize solution.
- If feasible, representative problems in quantum information theory, coding theory, operator algebra, combinatorics, or another relevant domain. Domain selection is a scientific decision, not a branding choice; select a defensible starting domain autonomously, using accessible specialists and literature where available. If no specialist is accessible, record that limitation and proceed with formally or computationally checkable tasks.

On frontier tasks without complete ground truth, use independently reviewable proofs, certificates, counterexamples, computational artifacts, uncertainty labels and expert evaluation. Do not invent a hidden reward label for a real unsolved problem. A well-specified obstruction or falsified conjecture may be a valuable result. Record whether an outcome is genuinely new, only new to the team, or still awaiting novelty review.

### 13.3 Human workflow pilot

Run a controlled or carefully matched comparison of a research workflow with and without the proposed kernel. Use actual mathematicians or qualified reviewers where feasible. If unavailable, explicitly label the human component as unvalidated and do not claim proven human-efficiency gains.

Compare expert time, interruptions, context reconstruction, review errors, turnaround, ability to challenge and revise claims, accessibility of proof history, and usefulness of independently checked results. Include cases where the researcher disagrees with agents, revises an assumption, or recognizes that a result addresses the wrong question.

The goal is to establish whether Q-MP improves the entire laboratory, not only whether a scheduler improves an artificial reward curve. Disclose external validity limitations and do not extrapolate from mathematics to experimental physics without new evidence.

---

## 14. Acceptance gates — no final freeze until all mandatory gates pass

Use a gate register containing a status, acceptance criterion, responsible reviewer, source version, evidence artifact, and unresolved counterexamples for each gate. Allowed statuses: `NOT STARTED`, `IN PROGRESS`, `FAILED`, `BLOCKED`, `PASS WITH DECLARED SCOPE`, `PASSED`. Do not count incomplete or blocked gates as passed.

The Viktor protocol provides demanding proposed numerical criteria. Use them as a starting charter; resolve ambiguities and validate their statistical and mathematical meaning before the benchmark freeze. Resolve mathematical or statistical ambiguities autonomously before evaluation, document and pre-register the interpretation, and retain the original charter for traceability. For genuinely material changes to the owner-defined acceptance constraints, keep the original gate status, evaluate any proposed alternative separately and label it provisional; continue research without waiting for owner authorization. Never weaken a criterion because the chosen architecture failed it.

| Gate | Mandatory evidence for approval |
|---|---|
| G0 — Source and requirements integrity | Exact available source versions preserved; V1/V3 claims audited; inherited requirements mapped; missing inputs disclosed; target domain, authority, resources and evaluation objectives stated. |
| G1 — Architecture expressibility | Multiple genuine competing architectures run over the guarded interfaces; invariant versus policy separation justified; extension cases succeed; every retained mechanism either enforces a necessary contract or has demonstrated benefit that justifies its complexity. |
| G2 — Mathematical correctness | Precise state and transition semantics, definitions, assumptions, decision equations, cost accounting and uncertainty model. Every claimed theorem or bound has an appropriate derivation or proof; heuristics are labeled. No unresolved counterexample against a required invariant. |
| G3 — Measurement validity | Independent simulator/evaluator, hidden-state isolation, fair baselines, valid references, calibrated or sensitivity-tested assumptions, frozen protocol, verified scoring and replay. All V3 benchmark-integrity defects either fixed or eliminated by replacement. |
| G4 — Reliability, security and recovery | Formal/model-based analysis within declared bounds; property, regression, integration and fault campaigns satisfy the invariant register; no unresolved critical correctness, resource, authority or acceptance defect in the declared threat/fault model. |
| G5 — Comparative effectiveness | Prespecified statistical comparisons on public and sealed families, including adverse regimes, show the selected policy or policy portfolio meets the declared scientific-utility and efficiency criteria. Report every important regime where another candidate wins; demonstrate a valid adaptation path or state the limitation. |
| G6 — Economy | At the same required outcome quality, measured total resource expenditure improves where the architecture claims savings. Cheap workloads demonstrate that unnecessary control is avoided. No material costs omitted; human, verification and failed-work costs included where claimed. |
| G7 — Scientific exploration and acceptance | Rare-result performance, exploration opportunity and scientific integrity meet predeclared criteria; no metric-gaming route, novelty suppression, blind consensus, proof substitution or unsupported claim promotion in the tested scope. |
| G8 — Adaptivity and evolvability | Predeclared addition/change of models, tools, domains, verification methods and policies without kernel modification; migration, rollback and performance under distribution shift tested. Stable interface and its limits documented. |
| G9 — Real-world bridge | Real-model calibration and held-out pilot completed; simulator-ranking transfer checked; representative end-to-end mathematical workflows independently validated. Human-efficiency claims require corresponding human evidence. If actual access/resources are unavailable, this gate is blocked rather than waived by synthetic results. |
| G10 — Independent challenge and freeze readiness | Independent adversarial reviewer reproduces critical evidence, challenges assumptions, reviews negative results and verifies that no known blocker is concealed. Final version, manifests, limitations, regression set and explicit decision package are delivered to the owner. |

### 14.1 Initial quantitative charter to validate and pre-register

The following numbers are derived from the proposed Viktor protocol, not universal scientific constants or measured results. Translate them into testable hypotheses with an appropriate uncertainty analysis. Do not create a meaningless requirement merely to preserve a number.

- **Architecture:** retain a mechanism if removing it breaks a specified necessary invariant or if its benefit justifies its cost. The Viktor starting effect threshold is 0.02 in a defined normalized score. Specify the non-harm/noninferiority rule and relevant families; avoid discarding essential mechanisms merely because their performance benefit is not directly measurable.
- **Mathematics and replay:** 1,000 recorded-run replays as a starting test commitment, reproducing the exact defined decisions with fixed inputs and policy versions. If the protocol retains a reliability-weight calibration test (noisy estimates receiving at most one fifth of the weight of sound estimates after 200 observations), define the estimator, comparison, sample distribution and applicability first. Do not confuse this with a general proof of calibration.
- **Efficiency:** the starting noninferiority margin is 0.02 in the specified normalized primary score, assessed on public and sealed families separately with multiplicity-aware confidence bounds. Specify whether the gate compares the chosen controller, an adaptive portfolio, or another preregistered policy, and distinguish noninferiority from demonstrated superiority. If policies trade off, use a justified constrained or Pareto decision rather than a misleading universal winner claim.
- **Reliability:** exhaustive small-model checks, generated event-sequence and fault campaigns as in Section 12, plus direct regressions and integration checks. Every required invariant must pass within its declared assumptions. A large count of passing examples does not override a single valid counterexample.
- **Adaptivity:** the Viktor starting target is at most 10% relative loss after a mid-run shift versus an otherwise identical controller notified of the shift. Define the horizon, denominator, information advantage and evaluation conditions; report uncertainty and cases with near-zero scores. Test extension without core changes on the registered cases.
- **Economy:** demonstrate lower total resource usage for matched accepted-output quality relative to the best relevant simple baseline; report confidence bounds. The proposed ceiling for control expenditure in cheap-work regime F02 is 10%. If claiming a proven overhead bound, provide the assumptions and proof; otherwise report a measured bound for the tested distribution. Charge every management pathway.
- **Scientific productivity:** the starting rare-result noninferiority margin is 0.05 absolute probability compared with an exploration-first reference, with a separate explicit exploration-service guarantee under feasibility assumptions. Measure confidence intervals, not only observed rates.

If these requirements conflict or are infeasible for fundamental reasons, demonstrate why with an argument, counterexample, or controlled experiment. Pre-register a precise alternative acceptance criterion as a separate research hypothesis and evaluate it without waiting for owner approval. Preserve the original requirement and its actual status; an alternative cannot silently replace a binding acceptance condition. Do not drop the requirement or declare it achieved.

### 14.2 Definition of approval

A technical **GO** requires the mandatory gates to pass within an explicitly documented deployment/research scope. It recommends a versioned architecture and contract set for adoption in the next product-development phase, not an assertion that the architecture is globally optimal or forever infallible. Deliver this recommendation autonomously; actual production adoption remains a separate owner decision and is not a prerequisite to completing the research report.

A **CONDITIONAL GO** recommends only a named prototype, experiment, limited integration or restricted scope within existing permissions; it must enumerate open conditions and cannot be represented as approval of the complete core. Execute the recommended investigation now if feasible and permitted, rather than waiting for a reply.

A **NO-GO** means an essential invariant, evidence requirement, or comparison has failed or remains unresolved. Preserve the candidate, counterexamples and progress. Recommend the smallest meaningful investigation capable of changing the decision.

A failure may be an important research result. Do not manufacture a positive verdict merely because the assignment requests an exceptional system. The evidence determines the verdict.

---

## 15. Execution program and research discipline

Organize the work as an evidence-driven research program with explicit dependencies. All phases below are instructions to execute, not a checklist of points at which to request permission. An unmet exit condition prevents an unsupported readiness claim; it does not prevent independent downstream research or an investigation aimed at resolving the condition. Parallelize independent investigations where resources justify it; do not let several agents independently repeat the same source review without a reason. Preserve independent challenge where shared context would compromise it. An agent operating alone must still follow the same gates and clearly identify checks that need an independent reviewer.

### Phase A — Reconstruct and audit

Preserve exact sources. Reproduce available existing claims. Build the requirement and mechanism inventory; audit V1 and V3; map every unresolved assumption and identify contradictory requirements. Produce executable counterexamples, not just criticism. Classify each issue as conceptual, mathematical, benchmark-integrity, implementation, operational, security, or missing evidence.

**Exit condition:** G0 is established within the available evidence scope; major inherited weaknesses are traceable to explicit tests or design questions; existing benchmark results are reproduced under defined conditions or labeled unavailable/unreliable. If exact-source validation remains blocked, preserve its gate status and start independent Phase B work without waiting.

### Phase B — Derive the contract and independent test instrument

Create the minimal state model, support semantics, authority/resource contracts, transition system and policy interface candidates. Independently design and validate scoring, the simulation environment, reference bounds, scenario distributions and test harness. Use simple reference policies before candidate tuning. Define the acceptance charter and seal held-out evaluation inputs.

**Exit condition:** the measurement instrument has passed reference checks; the acceptance rules and evaluation version are frozen; competing controllers can be expressed without bypassing the contracts.

### Phase C — Research genuinely distinct approaches

Investigate the candidate universe and relevant prior art. Derive models, constraints and approximation properties. Implement fair candidate policies, including strong simple baselines. Investigate alternative scientific-state representations and allocation mechanisms, not only the V3 hybrid. Reject mechanisms with insufficient justification or excessive complexity.

**Exit condition:** candidate semantics, comparable access, and tuning spaces are specified and reproducible; each candidate is accurately labeled; every claimed advantage has a falsification test.

### Phase D — Tournament, counterexamples and ablations

Run the preregistered comparative experiments. Analyze effect sizes, regimes, interactions, tails, overhead, calibration, rare discoveries, verifier failures and resource bottlenecks. Conduct controlled ablations. Seek cases where the proposed architecture loses to a simple alternative. If a structural change is necessary, version the benchmark and rerun all affected comparisons.

**Exit condition:** the candidate recommendation is supported by evidence, not preference. All meaningful negative findings and limitations are visible. Any adaptive selection mechanism has been evaluated as a policy itself, not constructed from oracle knowledge of which candidate wins each world.

### Phase E — Build and attack the actual kernel

Implement the chosen narrow core and extensions at the level necessary to test real execution. Model-check and property-test the contracts. Perform durable persistence, concurrency, recovery, authorization and resource-accounting integration tests; benchmark actual kernel overhead. Use fault injection and independent adversarial review.

**Exit condition:** required invariant and security gates pass under the declared assumptions; all discovered critical defects have a passing regression; interface and migration contracts are documented.

### Phase F — Real-model and scientific validation

Run authorized calibration and held-out real-model evaluations. Demonstrate meaningful mathematical workflows, verified artifacts and the collaboration contracts. Measure differences against strong baselines. Identify simulator mismatch and revise only under versioned, independently reviewed procedures.

**Exit condition:** empirical claims are backed by real logs and independent checks. Any unavailable human/expert or real-model validation is explicitly marked blocked; do not convert it into a claimed success.

### Phase G — Independent final examination

Commission an independent reviewer to try to refute the selected design, its proofs, its benchmark assumptions and its readiness decision. Reproduce the critical experiments from a clean versioned environment. Require counterarguments and evidence, not an additional approval vote. Address unresolved findings or document a no-go.

**Exit condition:** all mandatory gates are passed within the declared scope for a technical GO; deliver the coherent decision package with a freeze recommendation. If any gate remains unresolved, issue the appropriate scoped verdict with exact evidence and limitations. Do not stop at a request for owner approval.

### 15.1 Parallel research roles (functions, not permanent hierarchy)

Where agent resources permit, distribute functions according to independence and workload: foundational mathematics and decision theory; alternative architecture research; independent simulator and reference validation; kernel contracts/formal verification; adversarial engineering/security; empirical model and researcher evaluation; and synthesis/independent review. Roles may be performed by different workers or by the same worker at different times with recorded boundaries. Do not assume every question needs all roles.

The favored architecture's author must not be the sole benchmark designer, sole evaluator, and sole final reviewer. Explicitly record where separation was not possible. A consensus among agents sharing the same assumptions is not independent scientific verification.

### 15.2 Continue intelligently, not performatively

Maintain a prioritized unresolved-question register with:

```text
question_id / affected contract or gate / exact uncertainty
known evidence / competing explanations / counterexample
proposed discriminating investigation / expected decision impact
resource estimate / dependencies / next checkpoint / outcome
```

Continue when a material unanswered question has a plausible, authorized investigation capable of improving the design or changing a gate decision. When one approach stagnates, change representation, test a different hypothesis, seek primary literature, construct a smaller exact instance, seek an available independent expert judgment without making owner participation a prerequisite, or remove unnecessary complexity. Do not spend unlimited resources repeating an unchanged failed attempt.

There is no arbitrary target number of agents, iterations, hours, pages or experiments that proves quality. Conversely, a long runtime is not itself achievement. Work until the acceptance contract is satisfied, a decisive no-go is established within the tested scope, or a concrete external constraint prevents further meaningful work. If constrained, preserve the evidence and specify the next actionable investigation. A new model's enthusiasm, confidence or self-assigned score is never a completion criterion.

---

## 16. Required deliverables and reproducibility contract

The final submission must be a coherent, inspectable research package. Organize it however the execution environment permits, but provide a single master index that links to exact versions of the evidence. Do not bury the central architecture decision in a pile of unconnected artifacts.

| Deliverable | Required content |
|---|---|
| D01 — Source and requirements register | Source snapshots/hashes, claims, inherited requirements, unresolved access, terminology and traceability. |
| D02 — Independent architecture audit | V1/V3 issues, counterexamples, reproductions, severity, structural versus local repair, disposition of every material mechanism. |
| D03 — Mathematical specification | State/transition definitions, invariants, decision problem, evidence and support semantics, resource model, proofs/derivations, assumptions and known limits. |
| D04 — Candidate catalogue | Genuine competing designs, literature grounding, decision algorithms, interface requirements, predicted regimes, complexity and costs. |
| D05 — Frozen evaluation protocol | Scenario definitions, scoring, references, tuning and sealed-data procedure, metrics, statistical analysis plan, acceptance charter, changes and version history. |
| D06 — Independent benchmark implementation | Environment/evaluator separation, candidate interface, reference validation, raw outcomes, seeds/configs, scripts, adversarial tests and reproducible instructions. |
| D07 — Comparative analysis | Raw and aggregate results, confidence intervals, failure regimes, sensitivity, ablations, interactions, Pareto trade-offs, resource/quality/latency and rare-result analysis. |
| D08 — Selected kernel implementation and contracts | Versioned executable core, interfaces, authority, data and state model, persistence, adapters, policies, security boundaries and migration plan. |
| D09 — Verification package | Formal model/proofs where appropriate, exact assumptions, property tests, minimized failure traces, regression results, integration/fault campaigns and coverage limits. |
| D10 — Real-world evaluation package | Actual authorized model/tool runs, calibration, held-out evaluations, mathematical artifacts and independent checks, human workflow evidence where available. |
| D11 — Independent reviewer report | Disagreements, unresolved findings, reproduction attempts, counterarguments, verdicts and changes required. |
| D12 — Final architecture decision and freeze manifest | Version, architecture diagram, stable contracts, replaceable policies, gate register, resource and performance claims with evidence, residual risks, declared scope, and GO/CONDITIONAL GO/NO-GO decision. |

For each experiment preserve, as applicable:

- Source commit/hash, software and dependency versions, model identifier/version, tool version, runtime environment and exact invocation.
- Configuration, random seed or world identifier, policy version, input versions and authorized limits.
- Raw outputs, accepted/rejected artifacts, observations, resource records, event logs, failed runs and evaluation labels.
- Analysis scripts, exact metric definitions and statistical methods, with links from reported results to underlying observations.
- Reproduction instructions that an independent reviewer can actually execute. Separate cases requiring external provider access, credentials or specialist equipment; never include secrets in shared artifacts.
- Data lineage and permissions, and relevant privacy or confidentiality constraints.

For every significant architecture decision record: alternatives considered; evidence for and against; assumptions; consequences for other modules; invariant or measurable benefit; failure regimes; rollback or migration strategy; and the responsible decision-maker. Record routine decisions as autonomous, provisional research decisions; do not require owner sign-off. If the architecture changes after actual adoption, use versioned change control; do not quietly mutate a frozen interface.

### 16.1 Final answer to the project owner

Start with the actual verdict. Then state, concisely and with evidence:

1. What the selected kernel does differently and why that matters for the Q-MP scientific mission.
2. Which alternative architectures were genuinely implemented and tested, and where each was stronger.
3. Which mechanisms are necessary invariants, which are replaceable policies, and which were removed as unnecessary.
4. What was proven, model-checked, tested, measured synthetically, measured with real models/researchers, and independently reproduced.
5. Full acceptance-gate status, critical counterexamples, remaining assumptions, known limitations, and exact conditions of the verdict.
6. What is safe to freeze now, what must remain configurable or extendable, and which changes would require reopening approval.

Do not give an unsupported "10/10", "12/10", "100% complete", "optimal", "perfect", "unprecedented", or "world's best" score. If making an extraordinary claim, provide the corresponding precise evidence and scope. If a new mechanism appears novel, state the limits of the prior-art search and do not confuse absence of a discovered predecessor with proof of novelty.

---

## 17. Non-negotiable prohibitions

The following are grounds for rejecting a submission regardless of how impressive its charts or prose appear:

- Substituting a clarification questionnaire, permission-to-start request, plan-only response, or unnecessary owner sign-off for immediately executable research; stopping independent work because a nonessential input or tool is unavailable.

- A benchmark selected or tuned to make the preferred architecture win, unfairly weak baselines, hidden access to truth, post hoc threshold changes, discarded failures, or fabricated data.
- An oracle called exact or an upper bound without a valid derivation for the evaluated problem; clipping a metric to conceal reference failure.
- Confidence equated with truth, model agreement equated with independent evidence, mathematical proof conflated with empirical or numerical observation, or acceptance criteria silently weakened.
- A false claim of hard budget safety that relies on hiding real liabilities, undocumented refunds, or assuming external operations stop when a local lease is cancelled.
- A false claim of durable concurrency safety supported only by a single-threaded simulation or hand-written happy-path tests.
- A simplistic dependency cascade that treats the loss of one assumption as refutation of every consequence, erases valid conditional results, or permits circular unsupported justification.
- Declaring exploration guaranteed without actual admissible service and resource protection; treating all expensive speculative work as valuable; or eliminating high-potential directions solely for immediate economy.
- Presenting a familiar orchestration pattern with additional agents, dashboards, message routing, memory, or renamed mechanisms as a breakthrough without measurable evidence.
- Introducing complexity because it sounds mathematical, biological, quantum-inspired, or sophisticated, rather than because it solves a real problem more effectively.
- Claiming private model reasoning access, unrestricted subscription usage, guaranteed grants, unavailable experiments, completed independent reviews, or real scientific breakthroughs without evidence.
- Substituting a theorem prover demo, a narrow tool benchmark, or an unrelated product interface for validation of the research kernel as a system.
- A final architecture recommendation based only on synthetic metrics with no required real-world bridge, or a proposal to defer known foundational defects until the surrounding product is built.

---

## 18. Governing principle

The system we seek is not the largest swarm, the most complicated graph, the most elaborate planner, or the one that generates the largest number of hypotheses. It is a scientifically reliable and economically disciplined research environment that converts human and machine capability into justified progress with as little avoidable friction as possible.

Protect independent thought without paying for pointless duplication. Reuse knowledge without reusing error. Allocate resources without pretending to know the future. Verify results without building an infinite chain of reviewers. Preserve exploration without abandoning discipline. Make human expertise more valuable, not more overloaded. Separate stable guarantees from replaceable intelligence. Improve the system through evidence, not self-praise.

**Do not defend V1, V3, A6, or any new design merely because you authored it. Defend the scientific method, the mathematical contracts, the integrity of the measurement, and the actual results. If a simpler architecture wins, adopt it. If a fundamentally different architecture wins, replace the incumbent. If the evidence is insufficient, continue the appropriate investigation rather than pretending certainty.**

Recommend the scoped kernel for final adoption only when the evidence required above supports that recommendation. Actual production adoption is the owner’s separate decision; never use it as a reason to interrupt research or to solicit intermediate confirmation. Start now, work independently, and report evidence rather than questions.
