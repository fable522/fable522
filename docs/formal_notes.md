# Finite-model check of the kernel ledger and leases

The model in [KernelLedger.tla](../formal/KernelLedger.tla) covers K3, K4 and
I02/I03/I04/I08 in the [kernel contract](spec/kernel_contract.md). It models
one budget dimension, one project and one logical work intent: `w1` is its
first attempt, `w2` its one retry, and `v` verifies the resulting artifact.
The trusted design closes the work intent after the first publication.
The verifier costs exactly 1 and has no downstream verifier of its own.

## Model and checks

- **Admission, invoices and retry.** Admission atomically tests headroom and
  installs a reservation. Each work attempt has its own maximum of 2,
  reservation or liability, and eventual invoice, even if the other attempt
  starts before its invoice arrives. At most one work attempt is logically
  live. Cancelling or expiring dispatched work revokes the lease but leaves
  its provider reservation intact. A final invoice releases the reservation
  and books the full charge. Ambiguity instead moves the maximum to liability;
  reconciling that attempt replaces the liability with the final charge.
  Identical repeat invoices do nothing; a conflicting repeat records a
  conflict, not a second charge.
- **Fault accounting.** An observed charge above the declared maximum is
  booked in full and permanently freezes this model's project admissions.
  The bounded retry provider can also lose its previously declared cap when
  billing becomes ambiguous. This records an explicit `UNBOUNDED` obligation
  and freezes immediately; a provider with no declared maximum is not given
  ordinary admission. Existing reservations may still dispatch, results may
  still arrive, and known or unbounded bills can still settle/reconcile.
  Raising limits and authorised unfreezing are outside the model.
- **Budget and money conservation.** Before a freeze, `BudgetSafe` requires
  no unbounded liability and
  `direct confirmed + reconciled + reserved + bounded liability + protected <= B`.
  After a freeze the inequality is deliberately not asserted: debts and
  remaining obligations are still recorded, even if the exact total exceeds
  the budget or a liability has no finite cap. `FreezeRecorded` checks that
  any booked above-cap invoice caused a freeze. For `NoLostLiability`, the
  provider's oracle records the real nonnegative charge at the first bill or
  ambiguity notice. Its per-attempt sum must equal the sum of the direct
  booked amounts, the reconciled booked amounts and the oracle's real amounts
  for unresolved obligations. Those real amounts are **not** the ledger's
  liability caps and are not observable by the kernel until reconciliation.
  The check also compares every final booking with its own oracle charge.
- **Fencing and publication.** Dispatch captures the current input version;
  expiration can be followed by another lease with a larger generation and
  a fresh immutable snapshot. Re-leasing the same attempt keeps the same
  provider reservation and idempotency key; the retry is a new billable
  attempt. A delayed callback may be received for any previously issued
  generation. Its receipt is retained without publication unless the
  generation is current, the lease is active, and the snapshot still
  matches. One fixed result hash per generation suffices to model identical
  duplicates as stuttering. History preserves the version and lease facts at
  publication, so a later input bump does not retroactively invalidate an
  earlier publication. `AtMostOnePublished` counts distinct publications
  per version of this one task; `NoStalePublish` tests snapshot equality;
  `LeaseFencedAtPublication` separately tests the generation and lease.
- **Finishing.** Work admission optionally protects 1 in addition to the work
  reservation. A current publication keeps the protected amount until
  verifier admission atomically converts it to the verifier reservation.
  Revocation or a result discarded before publication releases only the
  unused, unsent verifier hold, not the provider reservation; re-leasing
  checks for fresh headroom for that hold. `NoVerificationDeadlock` tests
  whether a published artifact's unadmitted verifier has budget headroom
  whenever no action is in flight. Admitted or dispatched actions and
  cancelled or expired actions with no closure evidence count as in flight;
  this model's result receipt or ambiguity notice is evidence that physical
  execution ended, even if billing has not. The stronger
  `FinishingHoldHonored` checks that while unfrozen, an artifact waiting for
  admission has its hold and can admit the verifier immediately.

## TLC runs

Source: the [v1.8.0 release asset](https://github.com/tlaplus/tlaplus/releases/download/v1.8.0/tla2tools.jar),
downloaded to `formal/tools/tla2tools.jar` (repository-ignored). The asset
SHA-256, also reported by the release API, is
`05d7411488abe0abaa2a9f6c8cbb2a1cfa5003e25775b3b8e4c80999bb32f63e`.
The jar reports **TLC2 Version 2026.12.03.193208 (rev: 5073dc5)**;
its manifest labels it TLA+ Tools **2.0 2026-12-03**. Runs used Java 17,
one breadth-first worker and fingerprint index 0, without state or action
constraints. TLC's generic terminal-state deadlock check is disabled:
a finished run may legitimately stop. The specific budget-deadlock
invariant is independent of that flag.

Every config uses `B=4`, `WORK_MAX=2`, `VERIFY_COST=1`,
`MAX_GENERATION=2` (first attempt only; retry and verifier get one lease
each) and `MAX_VERSION=1` (initial version 0, at most one bump).
Work charges are 0 or 2; the over-invoice switch lets `w1` also incur 5.
The bound-loss switch lets `w2` become unbounded at ambiguity.

| Config | FINISHING_RESERVE | ALLOW_OVER_INVOICE | ALLOW_BOUND_LOSS | CLIP_OVER_INVOICE | FENCE_GENERATIONS |
| --- | --- | --- | --- | --- | --- |
| FinishingReserve | TRUE | FALSE | FALSE | FALSE | TRUE |
| NoFinishingReserve | FALSE | FALSE | FALSE | FALSE | TRUE |
| ProviderFaults | TRUE | TRUE | TRUE | FALSE | TRUE |
| ClipOverInvoice | TRUE | TRUE | TRUE | TRUE | TRUE |
| NoGenerationFence | TRUE | FALSE | FALSE | FALSE | FALSE |

| Config | Generated | Distinct | TLC depth (initial state is level 1) | Wall time | Expected failure observed |
| --- | ---: | ---: | ---: | ---: | --- |
| FinishingReserve | 261,619 | 35,888 | 22 | 4.64 s | None |
| NoFinishingReserve | 578,697 | 80,966 | 22 | 8.76 s | `NoVerificationDeadlock` |
| ProviderFaults | 465,741 | 56,456 | 22 | 5.32 s | `NoVerificationDeadlock`, despite a hold |
| ClipOverInvoice | 483,481 | 58,532 | 22 | 6.75 s | `NoLostLiability` |
| NoGenerationFence | 1,406,169 | 181,684 | 23 | 10.17 s | `AtMostOnePublished` and `LeaseFencedAtPublication` in focused runs |

`TypeOK`, `BudgetSafe`, `FreezeRecorded`, `OneLiveAttempt`,
`NoUntrackedDispatch` and `NoStalePublish` passed in all profiles.
`NoLostLiability`, `AtMostOnePublished` and `LeaseFencedAtPublication`
passed except under their respective mutations. `FinishingHoldHonored`
passed in `FinishingReserve`, `ProviderFaults` and `ClipOverInvoice`; it was
not selected elsewhere. `NoVerificationDeadlock` passed in `FinishingReserve`,
failed in `NoFinishingReserve` and `ProviderFaults`, and was not selected in
the two mutation profiles.

All five full searches emptied the state queue. The displayed depth is
TLC's BFS depth; the maximum distances from the initial state are 21
transitions for the four fenced profiles and 22 for `NoGenerationFence`.
`NoFinishingReserve`, `ProviderFaults` and `ClipOverInvoice` use
`-continue -difftrace`. Each puts its expected failure last so the earlier
invariants are checked on every state. TLC can print “No error has been
found” and exit 0 *after* printing violations; the invariant errors, not
that footer, determine the property result.

For `NoGenerationFence`, the full search checks the invariants other than
the two known fencing failures. Separate `-difftrace -inv <property>`
runs on the same model stop at the first violation: `AtMostOnePublished`
found it at depth 7 (249 distinct states, 0.58 s); `LeaseFencedAtPublication`
found it at depth 5 (23 distinct states, 0.52 s). Both exited 12. These are
counterexample runs, not full state counts. Full logs and selected plain-text
TLC counterexamples are in [formal/out](../formal/out).

To reproduce from the repository root (add `-continue -difftrace` for the
three continuing runs, or `-difftrace -inv <property>` for the two focused
checks of `NoGenerationFence`):

```sh
profile=FinishingReserve
/usr/bin/time -f 'Wall time: %e s\nProcess exit: %x' \
  java -Xmx800m -XX:+UseParallelGC -cp formal/tools/tla2tools.jar tlc2.TLC \
  -workers 1 -fp 0 -noGenerateSpecTE -metadir "formal/states/$profile" \
  -config "formal/$profile.cfg" formal/KernelLedger.tla
```

## Counterexamples

- **[No finishing reserve](../formal/out/NoFinishingReserve.trace.txt).**
  The first attempt is cancelled after dispatch and still bills 2. The
  retry reserves 2, publishes, and also bills 2. Both bills are closed, so
  there is no action in flight, but the verifier needs 1 and all 4 units
  are spent. With a finishing reserve the retry admission would need 3
  units and would be refused before creating an unfinishable artifact.
- **Provider faults with the finishing reserve.** In the
  [over-invoice trace](../formal/out/ProviderFaults-OverInvoice.trace.txt),
  work publishes, then bills 5 against a maximum of 2. The full 5 is booked,
  the verifier's hold remains visible, and the project freezes. The hold
  cannot make the verifier affordable without exceeding the budget. In the
  [bound-loss trace](../formal/out/ProviderFaults-Unbounded.trace.txt),
  the retry publishes and its subsequent ambiguous billing notice withdraws
  the bound. The unbounded liability freezes admission even though the
  verifier's hold remains. Thus I08's budget guarantee needs an unfrozen
  ledger; reserved funds are not a guarantee against a provider fault.
- **[Clipped bill](../formal/out/ClipOverInvoice.trace.txt).** Cancelled
  work incurs 5. The mutant books only the remaining 4 after releasing the
  work reservation. It still freezes, but the charge of 5 is no longer
  matched by a booking or liability: one unit disappears from the ledger.
- **[Missing generation fence](../formal/out/NoGenerationFence.trace.txt).**
  Generation 1 expires, generation 2 leases the same attempt on the same
  input version, and both callbacks publish. The first publication records
  that generation 1 was neither current nor active. The snapshot check is
  still intact, so both snapshots match and `NoStalePublish` passes, but
  both published the same task/version. A separate task/version uniqueness
  constraint would be an additional defense; this model does not rely on one.
  The [freshness-only trace](../formal/out/NoGenerationFence-LeaseFencedAtPublication.log)
  also shows a callback publishing after the lease was cancelled.

## Scope and limits

This is a bounded abstract transition system, not a refinement proof or
test of the kernel implementation. It does not model SQLite transactions,
crash/replay or the hash chain; real providers, pricing and callback
transports; repeated physical invocations under the same provider key;
or an unbounded number of attempts, leases, outstanding artifacts, input
versions or charge values. An unbounded liability is a ledger marker,
not enumeration of arbitrarily large real bills. The model does not catch
invoices that the provider never submits; economic incurrence enters the
oracle at the first bill or ambiguity notice. It assumes authorised,
correctly authenticated commands and result reporters; it does not model
lease holders, clocks or physical slot limits, multiple input dimensions,
capability scope, per-provider/project hierarchies, the exploration floor,
units validation, conflicting result hashes, cancellation before dispatch,
verifier failures/retries, or evidence contracts. It makes no scheduling or
delivery fairness assumption and does not prove that verification eventually
runs. TLC searches this finite instance using state fingerprints; passing
checks are not proofs for other bounds or for a production execution.
