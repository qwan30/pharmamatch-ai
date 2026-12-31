package matching

import (
	"testing"

	q "pharmamatch/core/internal/platform/db/queries"
)

func TestRematchKeepsLeaseAfterSeparateCorrection(t *testing.T) {
	prior := q.LockMatchReviewTasksRow{RowID: "line", RowRevisionID: "stale", TaskRevisionID: "edited", Decision: "REJECTED_CONFLICT", LeaseActive: true}
	id := "new"
	row := RowMatchResultView{RowID: "line", RowRevisionID: "edited", Decision: "AUTO_MATCHED", SelectedSkuID: &id, SelectedSkuRevisionID: &id}
	kept, ok := preserveReview(row, prior)
	if !ok || kept.Decision != "NEEDS_REVIEW" || kept.SelectedSkuID != nil || kept.SelectedSkuRevisionID != nil || kept.RowRevisionID != "edited" {
		t.Fatalf("lost correction or lease: %+v %t", kept, ok)
	}
	prior.LeaseActive = false
	if _, ok := preserveReview(row, prior); ok {
		t.Error("held expired lease")
	}
}
