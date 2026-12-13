--------------------------- MODULE ProcurementStockLedger ---------------------------
EXTENDS Integers, Sequences

CONSTANTS OrderedPacks, UnitsPerPack, MaxSteps

VARIABLES
  poStatus,          \* "DISPATCHED" | "PARTIALLY_RECEIVED" | "RECEIVED" | "CLOSED"
  receivedPacks,     \* 0..OrderedPacks
  returnedPacks,     \* physically returned against these receipts
  billedPacks,       \* 0..OrderedPacks
  physicalUnits,     \* >= 0
  movementSum,       \* SUM(delta_base_units)
  pendingReturns,    \* >= 0
  openInvoices,      \* >= 0
  steps

vars == <<poStatus, receivedPacks, returnedPacks, billedPacks, physicalUnits, movementSum, pendingReturns, openInvoices, steps>>

Init ==
  /\ poStatus = "DISPATCHED"
  /\ receivedPacks = 0
  /\ returnedPacks = 0
  /\ billedPacks = 0
  /\ physicalUnits = 0
  /\ movementSum = 0
  /\ pendingReturns = 0
  /\ openInvoices = 0
  /\ steps = 0

PostReceipt(q) ==
  /\ steps < MaxSteps
  /\ poStatus \in {"DISPATCHED", "PARTIALLY_RECEIVED"}
  /\ q \in 1..OrderedPacks
  /\ receivedPacks + q <= OrderedPacks
  /\ receivedPacks' = receivedPacks + q
  /\ physicalUnits' = physicalUnits + (q * UnitsPerPack)
  /\ movementSum' = movementSum + (q * UnitsPerPack)
  /\ poStatus' = IF receivedPacks + q = OrderedPacks THEN "RECEIVED" ELSE "PARTIALLY_RECEIVED"
  /\ UNCHANGED <<returnedPacks, billedPacks, pendingReturns, openInvoices>>
  /\ steps' = steps + 1

ApproveAdjustment(delta) ==
  /\ steps < MaxSteps
  /\ delta \in {-UnitsPerPack, UnitsPerPack}
  /\ physicalUnits + delta >= 0
  /\ physicalUnits' = physicalUnits + delta
  /\ movementSum' = movementSum + delta
  /\ UNCHANGED <<poStatus, receivedPacks, returnedPacks, billedPacks, pendingReturns, openInvoices>>
  /\ steps' = steps + 1

RequestReturn ==
  /\ steps < MaxSteps
  /\ poStatus # "CLOSED"
  /\ receivedPacks > returnedPacks + pendingReturns
  /\ pendingReturns' = pendingReturns + 1
  /\ UNCHANGED <<poStatus, receivedPacks, returnedPacks, billedPacks, physicalUnits, movementSum, openInvoices>>
  /\ steps' = steps + 1

ResolveReturn(approved) ==
  /\ steps < MaxSteps
  /\ pendingReturns > 0
  /\ IF approved
       THEN /\ physicalUnits >= UnitsPerPack
            /\ returnedPacks' = returnedPacks + 1
            /\ physicalUnits' = physicalUnits - UnitsPerPack
            /\ movementSum' = movementSum - UnitsPerPack
       ELSE UNCHANGED <<returnedPacks, physicalUnits, movementSum>>
  /\ pendingReturns' = pendingReturns - 1
  /\ UNCHANGED <<poStatus, receivedPacks, billedPacks, openInvoices>>
  /\ steps' = steps + 1

DraftInvoice ==
  /\ steps < MaxSteps
  /\ poStatus # "CLOSED"
  /\ openInvoices' = openInvoices + 1
  /\ UNCHANGED <<poStatus, receivedPacks, returnedPacks, billedPacks, physicalUnits, movementSum, pendingReturns>>
  /\ steps' = steps + 1

AcceptInvoice(q) ==
  /\ steps < MaxSteps
  /\ openInvoices > 0
  /\ pendingReturns = 0
  /\ q \in 1..OrderedPacks
  /\ billedPacks + q <= receivedPacks - returnedPacks
  /\ billedPacks' = billedPacks + q
  /\ openInvoices' = openInvoices - 1
  /\ UNCHANGED <<poStatus, receivedPacks, returnedPacks, physicalUnits, movementSum, pendingReturns>>
  /\ steps' = steps + 1

ClosePO ==
  /\ steps < MaxSteps
  /\ poStatus = "RECEIVED"
  /\ pendingReturns = 0
  /\ openInvoices = 0
  /\ billedPacks > 0
  /\ billedPacks = receivedPacks - returnedPacks
  /\ poStatus' = "CLOSED"
  /\ UNCHANGED <<receivedPacks, returnedPacks, billedPacks, physicalUnits, movementSum, pendingReturns, openInvoices>>
  /\ steps' = steps + 1

Next ==
  \/ \E q \in 1..OrderedPacks : PostReceipt(q)
  \/ \E d \in {-UnitsPerPack, UnitsPerPack} : ApproveAdjustment(d)
  \/ RequestReturn
  \/ \E approved \in BOOLEAN : ResolveReturn(approved)
  \/ DraftInvoice
  \/ \E q \in 1..OrderedPacks : AcceptInvoice(q)
  \/ ClosePO
  \/ /\ steps = MaxSteps \/ poStatus = "CLOSED"
     /\ UNCHANGED vars

NoOverReceipt == returnedPacks <= receivedPacks /\ receivedPacks <= OrderedPacks
NoNegativeStock == physicalUnits >= 0
LedgerMatchesBalance == movementSum = physicalUnits
NoDoubleBilling == billedPacks <= receivedPacks
ClosedOnlyWhenReconciled == (poStatus = "CLOSED") => (receivedPacks = OrderedPacks /\ billedPacks > 0 /\ billedPacks = receivedPacks - returnedPacks /\ pendingReturns = 0 /\ openInvoices = 0)

Spec == Init /\ [][Next]_vars
====================================================================================
