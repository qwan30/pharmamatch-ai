----------------------- MODULE CopilotActionProposal -----------------------
EXTENDS Naturals, TLC

CONSTANT TTL
VARIABLES elapsed, state, authorized, offerFresh, drafts, draftIsAuthorized

vars == <<elapsed, state, authorized, offerFresh, drafts, draftIsAuthorized>>

Init ==
    /\ elapsed = 0
    /\ state = "pending"
    /\ authorized = TRUE
    /\ offerFresh = TRUE
    /\ drafts = 0
    /\ draftIsAuthorized = TRUE

Tick ==
    /\ elapsed < TTL
    /\ elapsed' = elapsed + 1
    /\ UNCHANGED <<state, authorized, offerFresh, drafts, draftIsAuthorized>>

Revoke ==
    /\ authorized
    /\ authorized' = FALSE
    /\ UNCHANGED <<elapsed, state, offerFresh, drafts, draftIsAuthorized>>

ReplaceOffer ==
    /\ offerFresh
    /\ offerFresh' = FALSE
    /\ UNCHANGED <<elapsed, state, authorized, drafts, draftIsAuthorized>>

Cancel ==
    /\ state = "pending"
    /\ authorized
    /\ elapsed < TTL
    /\ state' = "cancelled"
    /\ UNCHANGED <<elapsed, authorized, offerFresh, drafts, draftIsAuthorized>>

Confirm ==
    /\ state = "pending"
    /\ authorized
    /\ offerFresh
    /\ elapsed < TTL
    /\ state' = "consumed"
    /\ drafts' = drafts + 1
    /\ draftIsAuthorized' = authorized /\ offerFresh /\ elapsed < TTL
    /\ UNCHANGED <<elapsed, authorized, offerFresh>>

ReplayOrDenied == UNCHANGED vars

Spec == Init /\ [][Tick \/ Revoke \/ ReplaceOffer \/ Cancel \/ Confirm \/ ReplayOrDenied]_vars

AtMostOneDraft == drafts <= 1
ConfirmationAndDraftAreAtomic == (state = "consumed") <=> (drafts = 1)
AuthorizedFreshConfirmation == drafts = 0 \/ draftIsAuthorized

=============================================================================
