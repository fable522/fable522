---------------------------- MODULE KernelLedger ----------------------------
EXTENDS Integers, Sequences, FiniteSets

CONSTANTS B, WORK_MAX, VERIFY_COST, MAX_GENERATION, MAX_VERSION,
          FINISHING_RESERVE, ALLOW_OVER_INVOICE, ALLOW_BOUND_LOSS,
          CLIP_OVER_INVOICE, FENCE_GENERATIONS

Work == {"w1", "w2"}
Verifier == "v"
Actions == Work \cup {Verifier}
Cap(a) == IF a = Verifier THEN VERIFY_COST ELSE WORK_MAX
Live == {"ADMITTED", "DISPATCHED", "RESULT"}
Phases == {"PROPOSED", "ADMITTED", "DISPATCHED", "RESULT", "SETTLED",
           "RECONCILING", "CANCELLED", "EXPIRED"}
Unresolved == {"LIABILITY", "UNBOUNDED"}
Booked == {"CONFIRMED", "RECONCILED"}
BillStates == {"NONE", "RESERVED"} \cup Unresolved \cup Booked
Charges(a) == IF a = Verifier THEN {VERIFY_COST}
  ELSE {0, Cap(a)} \cup (IF ALLOW_OVER_INVOICE /\ a = "w1" THEN {B + 1} ELSE {})
GenerationLimit(a) == IF a = "w1" THEN MAX_GENERATION ELSE 1

ASSUME /\ WORK_MAX \in 1..B
       /\ VERIFY_COST \in 1..B
       /\ MAX_GENERATION \in Nat \ {0}
       /\ MAX_VERSION \in Nat
       /\ {FINISHING_RESERVE, ALLOW_OVER_INVOICE, ALLOW_BOUND_LOSS,
           CLIP_OVER_INVOICE, FENCE_GENERATIONS} \subseteq BOOLEAN

VARIABLES attempts, version, publications, finishHeld, frozen
vars == <<attempts, version, publications, finishHeld, frozen>>

Empty == [phase |-> "PROPOSED", snapshots |-> <<>>, receipts |-> {},
          bill |-> "NONE", actual |-> 0, booked |-> 0, conflict |-> FALSE]

Init ==
  /\ attempts = [a \in Actions |-> Empty]
  /\ version = 0
  /\ publications = {}
  /\ finishHeld = FALSE
  /\ frozen = FALSE

Phase(a) == attempts[a].phase
Bill(a) == attempts[a].bill
Gen(a) == Len(attempts[a].snapshots)
Active(a, g) == Phase(a) = "DISPATCHED" /\ g = Gen(a)
Sum(f) == f["w1"] + f["w2"] + f[Verifier]
Protected == IF finishHeld THEN VERIFY_COST ELSE 0
Extra(a) == IF FINISHING_RESERVE /\ a \in Work THEN VERIFY_COST ELSE 0

Direct == Sum([a \in Actions |-> IF Bill(a) = "CONFIRMED" THEN attempts[a].booked ELSE 0])
Reconciled == Sum([a \in Actions |-> IF Bill(a) = "RECONCILED" THEN attempts[a].booked ELSE 0])
Confirmed == Direct + Reconciled
Reserved == Sum([a \in Actions |-> IF Bill(a) = "RESERVED" THEN Cap(a) ELSE 0])
BoundedLiability == Sum([a \in Actions |-> IF Bill(a) = "LIABILITY" THEN Cap(a) ELSE 0])
Unbounded == \E a \in Actions : Bill(a) = "UNBOUNDED"
Used == Confirmed + Reserved + BoundedLiability + Protected

CanPay(a) ==
  /\ ~Unbounded
  /\ Used + Cap(a) + Extra(a) - (IF a = Verifier THEN Protected ELSE 0) <= B

CanRunWork(a) ==
  /\ publications = {}
  /\ IF a = "w1" THEN Phase("w2") = "PROPOSED"
                ELSE Phase("w1") \in Phases \ (Live \cup {"PROPOSED"})

Admit(a) ==
  /\ Phase(a) = "PROPOSED"
  /\ ~frozen /\ CanPay(a)
  /\ IF a \in Work THEN CanRunWork(a) ELSE publications # {}
  /\ attempts' = [attempts EXCEPT ![a].phase = "ADMITTED", ![a].bill = "RESERVED"]
  /\ finishHeld' = (FINISHING_RESERVE /\ a \in Work)
  /\ UNCHANGED <<version, publications, frozen>>

Dispatch(a) ==
  /\ Phase(a) = "ADMITTED"
  /\ attempts' = [attempts EXCEPT ![a].phase = "DISPATCHED", ![a].snapshots = <<version>>]
  /\ UNCHANGED <<version, publications, finishHeld, frozen>>

DropUnusedHold(a) ==
  IF a \in Work /\ Phase(a) \in {"ADMITTED", "DISPATCHED"} /\ publications = {}
  THEN FALSE ELSE finishHeld

Revoke(a, disposition) ==
  /\ attempts' = [attempts EXCEPT ![a].phase = disposition]
  /\ finishHeld' = DropUnusedHold(a)
  /\ UNCHANGED <<version, publications, frozen>>

Cancel(a) ==
  /\ a \in Work /\ Phase(a) = "DISPATCHED"
  /\ Revoke(a, "CANCELLED")

Expire(a) ==
  /\ a \in Work /\ Phase(a) = "DISPATCHED"
  /\ Revoke(a, "EXPIRED")

ReLease(a) ==
  /\ a \in Work /\ Phase(a) = "EXPIRED" /\ Bill(a) = "RESERVED"
  /\ ~frozen /\ CanRunWork(a) /\ Gen(a) < GenerationLimit(a)
  /\ Used + Extra(a) <= B
  /\ attempts' = [attempts EXCEPT ![a].phase = "DISPATCHED",
                                   ![a].snapshots = Append(@, version)]
  /\ finishHeld' = FINISHING_RESERVE
  /\ UNCHANGED <<version, publications, frozen>>

Receipt(a, g) ==
  /\ a \in Work /\ g \in 1..Gen(a) /\ g \notin attempts[a].receipts
  /\ LET current == Active(a, g)
          snapshot == attempts[a].snapshots[g]
          publish == (current \/ ~FENCE_GENERATIONS) /\ snapshot = version
     IN /\ attempts' = [attempts EXCEPT ![a].receipts = @ \cup {g},
                                         ![a].phase = IF current THEN "RESULT" ELSE @]
        /\ publications' = IF publish
              THEN publications \cup {[attempt |-> a, generation |-> g,
                  snapshot |-> snapshot, atVersion |-> version,
                  currentGeneration |-> Gen(a), activeAtPublication |-> current]}
              ELSE publications
        /\ finishHeld' = IF current /\ ~publish THEN DropUnusedHold(a) ELSE finishHeld
  /\ UNCHANGED <<version, frozen>>

DuplicateCallback(a, g) ==
  /\ g \in attempts[a].receipts
  /\ UNCHANGED vars

Verify ==
  /\ Phase(Verifier) = "DISPATCHED"
  /\ attempts' = [attempts EXCEPT ![Verifier].phase = "RESULT"]
  /\ UNCHANGED <<version, publications, finishHeld, frozen>>

Ambiguous(a, c, losesBound) ==
  /\ a \in Work /\ Gen(a) > 0 /\ Bill(a) = "RESERVED"
  /\ losesBound => (ALLOW_BOUND_LOSS /\ a = "w2")
  /\ attempts' = [attempts EXCEPT
         ![a].phase = IF @ \in Live THEN "RECONCILING" ELSE @,
         ![a].bill = IF losesBound THEN "UNBOUNDED" ELSE "LIABILITY",
         ![a].actual = c]
  /\ frozen' = (frozen \/ losesBound)
  /\ finishHeld' = DropUnusedHold(a)
  /\ UNCHANGED <<version, publications>>

\* actual is provider truth; booked is the amount the ledger records.
AmountToBook(a, c, removed) ==
  LET headroom == IF \E other \in Actions \ {a} : Bill(other) = "UNBOUNDED"
                  THEN 0 ELSE B - (Used - removed)
      available == IF headroom < 0 THEN 0 ELSE headroom
  IN IF CLIP_OVER_INVOICE /\ c > available THEN available ELSE c

Book(a, c, bucket, removed) ==
  /\ attempts' = [attempts EXCEPT
         ![a].phase = IF @ \in {"RESULT", "RECONCILING"} THEN "SETTLED" ELSE @,
         ![a].bill = bucket, ![a].actual = c, ![a].booked = AmountToBook(a, c, removed)]
  /\ frozen' = (frozen \/ c > Cap(a))
  /\ UNCHANGED <<version, publications, finishHeld>>

Settle(a, c) ==
  /\ Bill(a) = "RESERVED" /\ Gen(a) > 0
  /\ Phase(a) \in {"RESULT", "CANCELLED", "EXPIRED"}
  /\ Book(a, c, "CONFIRMED", Cap(a))

Reconcile(a) ==
  /\ Bill(a) \in Unresolved
  /\ Book(a, attempts[a].actual, "RECONCILED", IF Bill(a) = "LIABILITY" THEN Cap(a) ELSE 0)

RepeatInvoice(a, c) ==
  /\ Bill(a) \in Booked /\ Gen(a) > 0
  /\ IF c = attempts[a].actual THEN UNCHANGED vars
     ELSE /\ attempts' = [attempts EXCEPT ![a].conflict = TRUE]
          /\ UNCHANGED <<version, publications, finishHeld, frozen>>

BumpVersion ==
  /\ version < MAX_VERSION
  /\ version' = version + 1
  /\ UNCHANGED <<attempts, publications, finishHeld, frozen>>

Next ==
  \/ BumpVersion
  \/ Verify
  \/ \E a \in Actions :
       \/ Admit(a) \/ Dispatch(a) \/ Cancel(a) \/ Expire(a) \/ ReLease(a)
       \/ Reconcile(a)
       \/ \E g \in 1..Gen(a) : Receipt(a, g) \/ DuplicateCallback(a, g)
       \/ \E c \in Charges(a) :
            \/ Settle(a, c) \/ RepeatInvoice(a, c)
            \/ \E losesBound \in BOOLEAN : Ambiguous(a, c, losesBound)

Spec == Init /\ [][Next]_vars

TypeOK ==
  /\ version \in 0..MAX_VERSION
  /\ {finishHeld, frozen} \subseteq BOOLEAN
  /\ DOMAIN attempts = Actions
  /\ \A a \in Actions :
        /\ Phase(a) \in Phases /\ Bill(a) \in BillStates
        /\ Gen(a) \in 0..GenerationLimit(a)
        /\ \A g \in 1..Gen(a) : attempts[a].snapshots[g] \in 0..MAX_VERSION
        /\ attempts[a].receipts \subseteq 1..Gen(a)
        /\ attempts[a].actual \in Charges(a) \cup {0}
        /\ attempts[a].booked \in 0..(B + 1)
        /\ attempts[a].conflict \in BOOLEAN
  /\ publications \subseteq [attempt : Work, generation : 1..MAX_GENERATION,
        snapshot : 0..MAX_VERSION, atVersion : 0..MAX_VERSION,
        currentGeneration : 1..MAX_GENERATION, activeAtPublication : BOOLEAN]

BudgetSafe ==
  /\ ~frozen => (~Unbounded /\ Used <= B)
  /\ Unbounded => frozen

FreezeRecorded == (\E a \in Actions : Bill(a) \in Booked /\ attempts[a].actual > Cap(a)) => frozen
OneLiveAttempt == Cardinality({a \in Work : Phase(a) \in Live}) <= 1
NoUntrackedDispatch == \A a \in Actions : Gen(a) > 0 => Bill(a) # "NONE"

TotalActual == Sum([a \in Actions |-> attempts[a].actual])
OutstandingActual == Sum([a \in Actions |->
  IF Bill(a) \in Unresolved THEN attempts[a].actual ELSE 0])
NoLostLiability ==
  /\ TotalActual = Direct + OutstandingActual + Reconciled
  /\ \A a \in Actions : Bill(a) \in Booked => attempts[a].actual = attempts[a].booked

AtMostOnePublished ==
  \A v \in 0..MAX_VERSION : Cardinality({p \in publications : p.atVersion = v}) <= 1
NoStalePublish == \A p \in publications : p.snapshot = p.atVersion
LeaseFencedAtPublication ==
  \A p \in publications : p.activeAtPublication /\ p.generation = p.currentGeneration

InFlight ==
  \E a \in Actions : Phase(a) \in {"ADMITTED", "DISPATCHED"} \/
    (Phase(a) \in {"CANCELLED", "EXPIRED"} /\ Bill(a) = "RESERVED")
AwaitingVerifierAdmission == publications # {} /\ Phase(Verifier) = "PROPOSED"
FinishingHoldHonored == (FINISHING_RESERVE /\ ~frozen /\ AwaitingVerifierAdmission) =>
  (finishHeld /\ ENABLED Admit(Verifier))
NoVerificationDeadlock == (AwaitingVerifierAdmission /\ ~InFlight) => CanPay(Verifier)

=============================================================================
