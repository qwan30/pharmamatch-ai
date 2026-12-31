package matching

import (
	"pharmamatch/core/internal/jobs"
	q "pharmamatch/core/internal/platform/db/queries"
)

func matchableStatus(status string) bool {
	return status == "QUEUED_FOR_MATCH" || status == "NEEDS_REVIEW" || status == "READY"
}

func currentMatchInput(status, jobRun, currentRun string, payload []byte, rows []q.ListExtractedRowsByRunRow) bool {
	if !matchableStatus(status) || jobRun != currentRun {
		return false
	}
	return jobs.MatchRevisionsCurrent(payload, rows)
}

func preserveReview(incoming RowMatchResultView, prior q.LockMatchReviewTasksRow) (RowMatchResultView, bool) {
	if prior.LeaseActive && incoming.RowID == prior.RowID && incoming.RowRevisionID == prior.TaskRevisionID && incoming.RowRevisionID != prior.RowRevisionID {
		if incoming.Decision == "AUTO_MATCHED" {
			return RowMatchResultView{
				RowID: incoming.RowID, RowRevisionID: incoming.RowRevisionID, SourceRowKey: incoming.SourceRowKey,
				Decision: "NEEDS_REVIEW", DecisionReason: "HUMAN_REVIEW_REQUIRED",
				ReasonCodes: []string{"HUMAN_REVIEW_REQUIRED"}, Candidates: incoming.Candidates,
			}, true
		}
		return incoming, true
	}
	if incoming.RowID != prior.RowID || incoming.RowRevisionID != prior.RowRevisionID ||
		(!prior.LeaseActive && prior.Decision != "MANUAL_MATCHED" && prior.Decision != "EXCLUDED") {
		return incoming, false
	}
	return RowMatchResultView{
		RowID:                 prior.RowID,
		RowRevisionID:         prior.RowRevisionID,
		SourceRowKey:          incoming.SourceRowKey,
		Decision:              prior.Decision,
		DecisionReason:        prior.DecisionReason,
		SelectedSkuID:         uuidPtr(prior.SelectedSkuID),
		SelectedSkuRevisionID: uuidPtr(prior.SelectedSkuRevisionID),
		ReasonCodes:           prior.ReasonCodes,
		Candidates:            incoming.Candidates,
	}, true
}
