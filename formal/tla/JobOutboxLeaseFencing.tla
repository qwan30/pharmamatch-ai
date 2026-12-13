---- MODULE JobOutboxLeaseFencing ----
EXTENDS Naturals, FiniteSets

CONSTANTS Jobs, Workers, MaxAttempts, LeaseDuration, GraceWindow, MaxClock

VARIABLES
  jobState,      \* [j \in Jobs -> {"PENDING","RUNNING","RETRY_WAIT","SUCCEEDED","DEAD_LETTER","CANCELLED"}]
  fenceToken,    \* [j \in Jobs -> Nat]
  attemptCount,  \* [j \in Jobs -> 0..MaxAttempts]
  leaseOwner,    \* [j \in Jobs -> Workers \cup {"NONE"}]
  leaseUntil,    \* [j \in Jobs -> Nat]
  outboxStatus,  \* [j \in Jobs -> {"UNPUBLISHED","CLAIMED","PUBLISHED"}]
  dispatchedAt,  \* [j \in Jobs -> Nat]
  brokerQueue,   \* SUBSET [job: Jobs, seq: Nat]
  workerView,    \* [w \in Workers -> [active: BOOLEAN, job: Jobs \cup {"NONE"}, fence: Nat]]
  committed,     \* [j \in Jobs -> SUBSET [fence: Nat, commitClock: Nat, leaseUntil: Nat, leaseValid: BOOLEAN]]
  clock          \* Nat logical clock modeling live PostgreSQL clock_timestamp()

vars == <<jobState, fenceToken, attemptCount, leaseOwner, leaseUntil, outboxStatus, dispatchedAt, brokerQueue, workerView, committed, clock>>

Init ==
  /\ jobState     = [j \in Jobs |-> "PENDING"]
  /\ fenceToken   = [j \in Jobs |-> 0]
  /\ attemptCount = [j \in Jobs |-> 0]
  /\ leaseOwner   = [j \in Jobs |-> "NONE"]
  /\ leaseUntil   = [j \in Jobs |-> 0]
  /\ outboxStatus = [j \in Jobs |-> "UNPUBLISHED"]
  /\ dispatchedAt = [j \in Jobs |-> 0]
  /\ brokerQueue  = {}
  /\ workerView   = [w \in Workers |-> [active |-> FALSE, job |-> "NONE", fence |-> 0]]
  /\ committed    = [j \in Jobs |-> {}]
  /\ clock        = 0

TypeOK ==
  /\ \A j \in Jobs : jobState[j] \in {"PENDING","RUNNING","RETRY_WAIT","SUCCEEDED","DEAD_LETTER","CANCELLED"}
  /\ \A j \in Jobs : fenceToken[j] \in Nat
  /\ \A j \in Jobs : attemptCount[j] \in 0..MaxAttempts
  /\ \A j \in Jobs : leaseOwner[j] \in Workers \cup {"NONE"}
  /\ \A j \in Jobs : outboxStatus[j] \in {"UNPUBLISHED","CLAIMED","PUBLISHED"}
  /\ clock \in 0..MaxClock

DispatcherClaim(j) ==
  /\ outboxStatus[j] = "UNPUBLISHED"
  /\ jobState[j] = "PENDING"
  /\ outboxStatus' = [outboxStatus EXCEPT ![j] = "CLAIMED"]
  /\ UNCHANGED <<jobState, fenceToken, attemptCount, leaseOwner, leaseUntil, dispatchedAt, brokerQueue, workerView, committed, clock>>

DispatcherPublish(j) ==
  /\ outboxStatus[j] = "CLAIMED"
  /\ outboxStatus' = [outboxStatus EXCEPT ![j] = "PUBLISHED"]
  /\ dispatchedAt' = [dispatchedAt EXCEPT ![j] = clock]
  /\ brokerQueue' = brokerQueue \cup {[job |-> j, seq |-> fenceToken[j]]}
  /\ UNCHANGED <<jobState, fenceToken, attemptCount, leaseOwner, leaseUntil, workerView, committed, clock>>

DropBrokerMessage(msg) ==
  /\ msg \in brokerQueue
  /\ brokerQueue' = brokerQueue \ {msg}
  /\ UNCHANGED <<jobState, fenceToken, attemptCount, leaseOwner, leaseUntil, outboxStatus, dispatchedAt, workerView, committed, clock>>

WorkerClaim(w, msg) ==
  /\ msg \in brokerQueue
  /\ ~workerView[w].active
  /\ LET j == msg.job IN
     /\ jobState[j] = "PENDING"
     /\ attemptCount[j] < MaxAttempts
     /\ jobState'     = [jobState EXCEPT ![j] = "RUNNING"]
     /\ fenceToken'   = [fenceToken EXCEPT ![j] = @ + 1]
     /\ attemptCount' = [attemptCount EXCEPT ![j] = @ + 1]
     /\ leaseOwner'   = [leaseOwner EXCEPT ![j] = w]
     /\ leaseUntil'   = [leaseUntil EXCEPT ![j] = clock + LeaseDuration]
     /\ workerView'   = [workerView EXCEPT ![w] = [active |-> TRUE, job |-> j, fence |-> fenceToken[j] + 1]]
     /\ UNCHANGED <<outboxStatus, dispatchedAt, brokerQueue, committed, clock>>

WorkerHeartbeat(w) ==
  /\ workerView[w].active
  /\ LET j == workerView[w].job IN
     /\ jobState[j] = "RUNNING"
     /\ leaseOwner[j] = w
     /\ workerView[w].fence = fenceToken[j]
     /\ clock < leaseUntil[j]
     /\ leaseUntil' = [leaseUntil EXCEPT ![j] = clock + LeaseDuration]
     /\ UNCHANGED <<jobState, fenceToken, attemptCount, leaseOwner, outboxStatus, dispatchedAt, brokerQueue, workerView, committed, clock>>

WorkerCommit(w) ==
  /\ workerView[w].active
  /\ LET j == workerView[w].job IN
     /\ jobState[j] = "RUNNING"
     /\ leaseOwner[j] = w
     /\ workerView[w].fence = fenceToken[j]
     /\ clock < leaseUntil[j]
     /\ jobState'   = [jobState EXCEPT ![j] = "SUCCEEDED"]
     /\ leaseOwner' = [leaseOwner EXCEPT ![j] = "NONE"]
     /\ committed'  = [committed EXCEPT ![j] = @ \cup {[
          fence |-> workerView[w].fence,
          commitClock |-> clock,
          leaseUntil |-> leaseUntil[j],
          leaseValid |-> (clock < leaseUntil[j])
        ]}]
     /\ workerView' = [workerView EXCEPT ![w] = [active |-> FALSE, job |-> "NONE", fence |-> 0]]
     /\ UNCHANGED <<fenceToken, attemptCount, leaseUntil, outboxStatus, dispatchedAt, brokerQueue, clock>>

StaleOrExpiredCommitRejected(w) ==
  /\ workerView[w].active
  /\ LET j == workerView[w].job IN
     /\ (jobState[j] # "RUNNING" \/ leaseOwner[j] # w \/ workerView[w].fence # fenceToken[j] \/ clock >= leaseUntil[j])
     /\ workerView' = [workerView EXCEPT ![w] = [active |-> FALSE, job |-> "NONE", fence |-> 0]]
     /\ UNCHANGED <<jobState, fenceToken, attemptCount, leaseOwner, leaseUntil, outboxStatus, dispatchedAt, brokerQueue, committed, clock>>

CrashWorkerPreCommit(w) ==
  /\ workerView[w].active
  /\ workerView' = [workerView EXCEPT ![w] = [active |-> FALSE, job |-> "NONE", fence |-> 0]]
  /\ UNCHANGED <<jobState, fenceToken, attemptCount, leaseOwner, leaseUntil, outboxStatus, dispatchedAt, brokerQueue, committed, clock>>

WorkerFailTransient(w) ==
  /\ workerView[w].active
  /\ LET j == workerView[w].job IN
     /\ jobState[j] = "RUNNING"
     /\ leaseOwner[j] = w
     /\ workerView[w].fence = fenceToken[j]
     /\ clock < leaseUntil[j]
     /\ jobState' = [jobState EXCEPT ![j] = IF attemptCount[j] < MaxAttempts THEN "RETRY_WAIT" ELSE "DEAD_LETTER"]
     /\ leaseOwner' = [leaseOwner EXCEPT ![j] = "NONE"]
     /\ workerView' = [workerView EXCEPT ![w] = [active |-> FALSE, job |-> "NONE", fence |-> 0]]
     /\ UNCHANGED <<fenceToken, attemptCount, leaseUntil, outboxStatus, dispatchedAt, brokerQueue, committed, clock>>

ReconcilerReclaimExpired(j) ==
  /\ jobState[j] = "RUNNING"
  /\ clock >= leaseUntil[j]
  /\ fenceToken' = [fenceToken EXCEPT ![j] = @ + 1]
  /\ leaseOwner' = [leaseOwner EXCEPT ![j] = "NONE"]
  /\ jobState'   = [jobState EXCEPT ![j] = IF attemptCount[j] < MaxAttempts THEN "RETRY_WAIT" ELSE "DEAD_LETTER"]
  /\ UNCHANGED <<attemptCount, leaseUntil, outboxStatus, dispatchedAt, brokerQueue, workerView, committed, clock>>

ReconcilerPromoteRetry(j) ==
  /\ jobState[j] = "RETRY_WAIT"
  /\ jobState'     = [jobState EXCEPT ![j] = "PENDING"]
  /\ outboxStatus' = [outboxStatus EXCEPT ![j] = "UNPUBLISHED"]
  /\ UNCHANGED <<fenceToken, attemptCount, leaseOwner, leaseUntil, dispatchedAt, brokerQueue, workerView, committed, clock>>

ReconcilerRedrivePending(j) ==
  /\ jobState[j] = "PENDING"
  /\ outboxStatus[j] = "PUBLISHED"
  /\ clock >= dispatchedAt[j] + GraceWindow
  /\ outboxStatus' = [outboxStatus EXCEPT ![j] = "UNPUBLISHED"]
  /\ UNCHANGED <<jobState, fenceToken, attemptCount, leaseOwner, leaseUntil, dispatchedAt, brokerQueue, workerView, committed, clock>>

CancelJob(j) ==
  /\ jobState[j] \in {"PENDING", "RETRY_WAIT", "RUNNING"}
  /\ jobState'   = [jobState EXCEPT ![j] = "CANCELLED"]
  /\ fenceToken' = [fenceToken EXCEPT ![j] = @ + 1]
  /\ leaseOwner' = [leaseOwner EXCEPT ![j] = "NONE"]
  /\ UNCHANGED <<attemptCount, leaseUntil, outboxStatus, dispatchedAt, brokerQueue, workerView, committed, clock>>

AdvanceClock ==
  /\ clock < MaxClock
  /\ clock' = clock + 1
  /\ UNCHANGED <<jobState, fenceToken, attemptCount, leaseOwner, leaseUntil, outboxStatus, dispatchedAt, brokerQueue, workerView, committed>>

Next ==
  \/ \E j \in Jobs : DispatcherClaim(j)
  \/ \E j \in Jobs : DispatcherPublish(j)
  \/ \E msg \in brokerQueue : DropBrokerMessage(msg)
  \/ \E w \in Workers, msg \in brokerQueue : WorkerClaim(w, msg)
  \/ \E w \in Workers : WorkerHeartbeat(w)
  \/ \E w \in Workers : WorkerCommit(w)
  \/ \E w \in Workers : StaleOrExpiredCommitRejected(w)
  \/ \E w \in Workers : CrashWorkerPreCommit(w)
  \/ \E w \in Workers : WorkerFailTransient(w)
  \/ \E j \in Jobs : ReconcilerReclaimExpired(j)
  \/ \E j \in Jobs : ReconcilerPromoteRetry(j)
  \/ \E j \in Jobs : ReconcilerRedrivePending(j)
  \/ \E j \in Jobs : CancelJob(j)
  \/ AdvanceClock

Fairness ==
  /\ \A j \in Jobs : WF_vars(DispatcherClaim(j))
  /\ \A j \in Jobs : WF_vars(DispatcherPublish(j))
  /\ \A j \in Jobs : WF_vars(ReconcilerReclaimExpired(j))
  /\ \A j \in Jobs : WF_vars(ReconcilerPromoteRetry(j))
  /\ \A j \in Jobs : WF_vars(ReconcilerRedrivePending(j))

Spec == Init /\ [][Next]_vars /\ Fairness

\* SAFETY 1: At most one fenced commit can ever persist business output per logical job key.
UniqueCommittedResult ==
  \A j \in Jobs : Cardinality(committed[j]) <= 1

\* SAFETY 2: A stale worker (old fence OR expired lease, even before reconciler advances fenceToken) can never commit.
NoStaleFenceCommit ==
  \A j \in Jobs, c \in committed[j] :
    /\ jobState[j] = "SUCCEEDED"
    /\ c.fence = fenceToken[j]
    /\ c.leaseValid = (c.commitClock < c.leaseUntil)
    /\ c.commitClock < c.leaseUntil

\* SAFETY 3: Broker queue never contains a job whose SQL outbox row was not claimed/published first.
OutboxAfterSqlCommit ==
  \A msg \in brokerQueue : outboxStatus[msg.job] \in {"CLAIMED", "PUBLISHED"}

\* SAFETY 4: Attempt count never exceeds configured attempt budget.
BoundedAttempts ==
  \A j \in Jobs : attemptCount[j] <= MaxAttempts

\* ACTION PROPERTY: fence_token is monotonically non-decreasing across every transition.
MonotonicFenceToken ==
  [][\A j \in Jobs : fenceToken'[j] >= fenceToken[j]]_vars

\* LIVENESS: Any expired RUNNING lease is eventually reclaimed.
ExpiredLeaseReclaimed ==
  \A j \in Jobs :
    (jobState[j] = "RUNNING" /\ clock >= leaseUntil[j]) ~> (jobState[j] # "RUNNING" \/ leaseUntil[j] > clock)

====
