package matching

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"

	"pharmamatch/core/internal/events"
	"pharmamatch/core/internal/jobs"
	"pharmamatch/core/internal/outbox"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/identity"
)

const (
	StageCatalogIndexRebuild = "CATALOG_INDEX_REBUILD"
	QueueIndex               = "index"
	DefaultEmbeddingModel    = "BAAI/bge-m3"
	DefaultSparseModel       = "bm25-vi-en-v2-qdrant-idf"
	DefaultRerankerModel     = "BAAI/bge-reranker-v2-m3"
)

type CatalogIndexStatusView struct {
	ActiveGenerationID *string `json:"activeGenerationId"`
	ActiveGeneration   *string `json:"activeGeneration"`
	CollectionName     *string `json:"collectionName"`
	Status             string  `json:"status"`
	IndexedSkuCount    int32   `json:"indexedSkuCount"`
	ActiveSkuCount     int32   `json:"activeSkuCount"`
	LagCount           int32   `json:"lagCount"`
	Stale              bool    `json:"stale"`
	LastPromotedAt     *string `json:"lastPromotedAt"`
	EmbeddingModel     string  `json:"embeddingModel"`
	SparseModel        string  `json:"sparseModel"`
	RerankerModel      string  `json:"rerankerModel"`
}

type IndexRebuildInput struct {
	Reason string `json:"reason"`
}

type CatalogIndexComponent struct {
	identity.Component
	IngredientNames []string `json:"ingredientNames,omitempty"`
}

type CatalogIndexSkuItem struct {
	SkuID                     string                  `json:"skuId"`
	SkuRevisionID             string                  `json:"skuRevisionId"`
	SkuRevisionNo             int64                   `json:"skuRevisionNo"`
	SkuCode                   string                  `json:"skuCode"`
	Brand                     string                  `json:"brand"`
	GenericName               string                  `json:"genericName"`
	DosageForm                string                  `json:"dosageForm"`
	Route                     string                  `json:"route"`
	ReleaseType               string                  `json:"releaseType"`
	ManufacturerCode          string                  `json:"manufacturerCode"`
	PackOrderUnit             string                  `json:"packOrderUnit"`
	PackBaseUnit              string                  `json:"packBaseUnit"`
	PackBaseUnitsPerOrderPack int64                   `json:"packBaseUnitsPerOrderPack"`
	Status                    string                  `json:"status"`
	IdentitySignature         string                  `json:"identitySignature"`
	Components                []CatalogIndexComponent `json:"components"`
	VerifiedIdentifiers       []string                `json:"verifiedIdentifiers"`
	VerifiedAliases           []string                `json:"verifiedAliases"`
}

type CatalogIndexSnapshotView struct {
	TenantID         string                `json:"tenantId"`
	ActiveSkuCount   int32                 `json:"activeSkuCount"`
	ArchivedSkuCount int32                 `json:"archivedSkuCount"`
	Checksum         string                `json:"checksum"`
	WatermarkAt      string                `json:"watermarkAt"`
	Items            []CatalogIndexSkuItem `json:"items"`
}

type IndexGenerationPromoteInput struct {
	TenantID            string `json:"tenantId"`
	JobID               string `json:"jobId"`
	WorkerID            string `json:"workerId"`
	FenceToken          int64  `json:"fenceToken"`
	CollectionName      string `json:"collectionName"`
	ExpectedActiveCount int32  `json:"expectedActiveCount"`
	IndexedCount        int32  `json:"indexedCount"`
	Checksum            string `json:"checksum"`
	EmbeddingModel      string `json:"embeddingModel"`
	SparseModel         string `json:"sparseModel"`
	RerankerModel       string `json:"rerankerModel"`
}

type IndexGenerationPromotedView struct {
	GenerationID      string  `json:"generationId"`
	Status            string  `json:"status"`
	ActiveGeneration  *string `json:"activeGeneration"`
	PreservedPrevious bool    `json:"preservedPrevious"`
	Reason            *string `json:"reason"`
}

func getCatalogIndexStatus(ctx context.Context, tx *db.TenantTx) (command.Result, error) {
	counts, err := tx.Queries().CountCatalogSkusByStatus(ctx)
	if err != nil {
		return command.Result{}, err
	}
	out := CatalogIndexStatusView{
		Status:         "UNINITIALIZED",
		ActiveSkuCount: int32(counts.ActiveCount),
		LagCount:       int32(counts.ActiveCount),
		Stale:          counts.ActiveCount > 0,
		EmbeddingModel: DefaultEmbeddingModel,
		SparseModel:    DefaultSparseModel,
		RerankerModel:  DefaultRerankerModel,
	}
	activeGen, err := tx.Queries().GetActiveCatalogIndexGeneration(ctx)
	if err == nil {
		id := activeGen.ID
		genLabel := fmt.Sprintf("gen-%d", activeGen.GenerationNo)
		col := activeGen.CollectionName
		lag := int32(counts.ActiveCount) - activeGen.IndexedCount
		if lag < 0 {
			lag = -lag
		}
		stale := int64(activeGen.IndexedCount) != counts.ActiveCount
		st := "ACTIVE"
		if stale {
			st = "STALE"
		}
		var promotedAt *string
		if activeGen.ActivatedAt.Valid {
			s := activeGen.ActivatedAt.Time.UTC().Format(time.RFC3339)
			promotedAt = &s
		}
		out = CatalogIndexStatusView{
			ActiveGenerationID: &id,
			ActiveGeneration:   &genLabel,
			CollectionName:     &col,
			Status:             st,
			IndexedSkuCount:    activeGen.IndexedCount,
			ActiveSkuCount:     int32(counts.ActiveCount),
			LagCount:           lag,
			Stale:              stale,
			LastPromotedAt:     promotedAt,
			EmbeddingModel:     activeGen.EmbeddingModel,
			SparseModel:        activeGen.SparseModel,
			RerankerModel:      activeGen.RerankerModel,
		}
		return command.Item(activeGen.ID, activeGen.Version, out)
	}
	if !errors.Is(err, pgx.ErrNoRows) {
		return command.Result{}, err
	}
	if latest, lerr := tx.Queries().GetLatestCatalogIndexGeneration(ctx); lerr == nil {
		if latest.Status == "BUILDING" || latest.Status == "FAILED" {
			out.Status = latest.Status
			out.EmbeddingModel = latest.EmbeddingModel
			out.SparseModel = latest.SparseModel
			out.RerankerModel = latest.RerankerModel
		}
	}
	return command.Item(tx.ID(), 1, out)
}

func rebuildCatalogIndex(ctx context.Context, tx *db.TenantTx, req command.Request, traceID, traceparent string) (command.Result, error) {
	var in IndexRebuildInput
	if err := command.Decode(req.Body, &in); err != nil {
		return command.Result{}, err
	}
	reason := strings.TrimSpace(in.Reason)
	if reason == "" || len(reason) > 240 {
		return command.Result{}, command.Problem("INVALID", 422)
	}
	counts, err := tx.Queries().CountCatalogSkusByStatus(ctx)
	if err != nil {
		return command.Result{}, err
	}
	nextGenNo, err := tx.Queries().NextCatalogIndexGenerationNo(ctx)
	if err != nil {
		return command.Result{}, err
	}
	genID := uuid.NewString()
	collectionName := catalogCollectionPrefix(genID) + "pending"
	_, err = tx.Queries().InsertCatalogIndexGeneration(ctx, q.InsertCatalogIndexGenerationParams{
		ID:             genID,
		TenantID:       tx.ID(),
		GenerationNo:   nextGenNo,
		CollectionName: collectionName,
		ExpectedCount:  int32(counts.ActiveCount),
		EmbeddingModel: DefaultEmbeddingModel,
		SparseModel:    DefaultSparseModel,
		RerankerModel:  DefaultRerankerModel,
	})
	if err != nil {
		return command.Result{}, err
	}
	tp := outbox.NormalizeTraceparent(traceparent)
	h := sha256.Sum256([]byte(fmt.Sprintf("index:v1:%s:%s:%d", tx.ID(), genID, nextGenNo)))
	payload, _ := json.Marshal(map[string]any{
		"tenant_id":       tx.ID(),
		"generation_id":   genID,
		"generation_no":   nextGenNo,
		"collection_name": collectionName,
		"expected_count":  counts.ActiveCount,
		"reason":          reason,
	})
	jobRow, err := tx.Queries().InsertJob(ctx, q.InsertJobParams{
		TenantID:    tx.ID(),
		EntityType:  "CATALOG_INDEX",
		EntityID:    genID,
		RunID:       genID,
		Stage:       StageCatalogIndexRebuild,
		ChunkID:     "0",
		Queue:       QueueIndex,
		Generation:  nextGenNo,
		MaxAttempts: jobs.DefaultMaxAttempts,
		DueAt:       pgtype.Timestamptz{Time: time.Now().UTC(), Valid: true},
		InputHash:   hex.EncodeToString(h[:]),
		Payload:     payload,
		TraceID:     traceID,
		Traceparent: tp,
		RequestedBy: req.Actor,
	})
	if err != nil {
		return command.Result{}, err
	}
	jid := jobRow.ID
	qu := QueueIndex
	if _, err := outbox.Enqueue(ctx, tx, "job.dispatch.requested.v1", "CATALOG_INDEX", genID, 1, &jid, &qu, tp, map[string]any{
		"generation_id":   genID,
		"collection_name": collectionName,
		"job_id":          jobRow.ID,
		"stage":           StageCatalogIndexRebuild,
		"queue":           QueueIndex,
		"generation":      nextGenNo,
	}); err != nil {
		return command.Result{}, err
	}
	return command.Item(jobRow.ID, jobRow.Version, jobs.ViewFromInsertRow(jobRow))
}

func GetCatalogIndexSnapshot(ctx context.Context, tx *db.TenantTx, limit int32, afterID string) (CatalogIndexSnapshotView, error) {
	if limit <= 0 || limit > 200 {
		limit = 100
	}
	if afterID == "" {
		afterID = uuid.Nil.String()
	}
	counts, err := tx.Queries().CatalogSnapshotSummary(ctx)
	if err != nil {
		return CatalogIndexSnapshotView{}, err
	}
	skus, err := tx.Queries().ListCatalogSnapshotSkus(ctx, q.ListCatalogSnapshotSkusParams{
		AfterID:  afterID,
		PageSize: limit,
	})
	if err != nil {
		return CatalogIndexSnapshotView{}, err
	}
	items, err := hydrateCatalogIndexItems(ctx, tx, skus)
	if err != nil {
		return CatalogIndexSnapshotView{}, err
	}
	return CatalogIndexSnapshotView{
		TenantID:         tx.ID(),
		ActiveSkuCount:   int32(counts.ActiveCount),
		ArchivedSkuCount: int32(counts.ArchivedCount),
		Checksum:         counts.Checksum,
		WatermarkAt:      time.Now().UTC().Format(time.RFC3339),
		Items:            items,
	}, nil
}

func hydrateCatalogIndexItems(ctx context.Context, tx *db.TenantTx, skus []q.ListCatalogSnapshotSkusRow) ([]CatalogIndexSkuItem, error) {
	revIDs := make([]string, 0, len(skus))
	skuIDs := make([]string, 0, len(skus))
	for _, s := range skus {
		revIDs = append(revIDs, s.SkuRevisionID)
		skuIDs = append(skuIDs, s.SkuID)
	}
	compsByRev := map[string][]CatalogIndexComponent{}
	idsBySku := map[string][]string{}
	aliasesBySku := map[string][]string{}
	if len(revIDs) > 0 {
		compRows, cerr := tx.Queries().ListSkuComponentsForRevisions(ctx, revIDs)
		if cerr != nil {
			return nil, cerr
		}
		for _, c := range compRows {
			compsByRev[c.RevisionID] = append(compsByRev[c.RevisionID], CatalogIndexComponent{IngredientNames: c.IngredientNames, Component: identity.Component{
				IngredientCode:    c.IngredientCode,
				Amount:            c.Amount,
				Unit:              c.Unit,
				DenominatorAmount: c.DenominatorAmount,
				DenominatorUnit:   c.DenominatorUnit,
			}})
		}
		idRows, ierr := tx.Queries().ListVerifiedIdentifiersForSkus(ctx, skuIDs)
		if ierr != nil {
			return nil, ierr
		}
		for _, r := range idRows {
			idsBySku[r.SkuID] = append(idsBySku[r.SkuID], r.Value)
		}
		aliasRows, aerr := tx.Queries().ListVerifiedAliasesForSkus(ctx, skuIDs)
		if aerr != nil {
			return nil, aerr
		}
		for _, a := range aliasRows {
			aliasesBySku[a.SkuID] = append(aliasesBySku[a.SkuID], a.RawAlias)
		}
	}
	items := make([]CatalogIndexSkuItem, 0, len(skus))
	for _, s := range skus {
		comps := compsByRev[s.SkuRevisionID]
		if comps == nil {
			comps = []CatalogIndexComponent{}
		}
		vids := idsBySku[s.SkuID]
		if vids == nil {
			vids = []string{}
		}
		aliases := aliasesBySku[s.SkuID]
		if aliases == nil {
			aliases = []string{}
		}
		items = append(items, CatalogIndexSkuItem{
			SkuID:                     s.SkuID,
			SkuRevisionID:             s.SkuRevisionID,
			SkuRevisionNo:             s.SkuRevisionNo,
			SkuCode:                   s.SkuCode,
			Brand:                     s.Brand,
			GenericName:               s.GenericName,
			DosageForm:                s.DosageForm,
			Route:                     s.Route,
			ReleaseType:               s.ReleaseType,
			ManufacturerCode:          s.ManufacturerCode,
			PackOrderUnit:             s.OrderUnit,
			PackBaseUnit:              s.BaseUnit,
			PackBaseUnitsPerOrderPack: s.BaseUnitsPerOrderPack,
			Status:                    s.Status,
			IdentitySignature:         s.IdentitySignature,
			Components:                comps,
			VerifiedIdentifiers:       vids,
			VerifiedAliases:           aliases,
		})
	}
	return items, nil
}

func PromoteCatalogIndexGeneration(ctx context.Context, tx *db.TenantTx, genID, requestID, traceparent string, in IndexGenerationPromoteInput) (IndexGenerationPromotedView, int64, []events.Event, *command.Failure) {
	in.WorkerID = strings.TrimSpace(in.WorkerID)
	if uuid.Validate(in.TenantID) != nil || in.TenantID != tx.ID() || uuid.Validate(in.JobID) != nil || in.WorkerID == "" || in.FenceToken < 1 || in.CollectionName != catalogCollectionName(genID, in.FenceToken) || len(in.Checksum) != 64 {
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("INVALID", 422)
	}
	if err := lockCatalogProjection(ctx, tx); err != nil {
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	curJob, err := tx.Queries().LockJobWithClock(ctx, in.JobID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return IndexGenerationPromotedView{}, 0, nil, command.Problem("NOT_FOUND", 404)
		}
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if curJob.EntityID != genID || curJob.Stage != StageCatalogIndexRebuild {
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("CONFLICT", 409)
	}
	if fail := jobs.ValidateActiveLease(curJob.State, textVal(curJob.LeaseOwner), in.WorkerID, curJob.FenceToken, in.FenceToken, curJob.LeaseValid); fail != nil {
		return IndexGenerationPromotedView{}, 0, nil, fail
	}
	gen, err := tx.Queries().LockCatalogIndexGeneration(ctx, genID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return IndexGenerationPromotedView{}, 0, nil, command.Problem("NOT_FOUND", 404)
		}
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if gen.Status == "ACTIVE" || gen.Status == "SUPERSEDED" {
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("CONFLICT", 409)
	}
	var prevActiveCol *string
	prev, prevErr := tx.Queries().GetActiveCatalogIndexGeneration(ctx)
	if prevErr == nil {
		col := prev.CollectionName
		prevActiveCol = &col
	} else if !errors.Is(prevErr, pgx.ErrNoRows) {
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	superseded := prevErr == nil && prev.GenerationNo > gen.GenerationNo
	counts, err := tx.Queries().CatalogSnapshotSummary(ctx)
	if err != nil {
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	countMismatch := in.IndexedCount != in.ExpectedActiveCount || int64(in.IndexedCount) != counts.ActiveCount
	if superseded || countMismatch || in.Checksum != counts.Checksum {
		code, reason := "INDEX_CHECKSUM_MISMATCH", "Active catalog changed during indexing"
		if superseded {
			code, reason = "INDEX_GENERATION_SUPERSEDED", "A newer catalog generation is already active"
		} else if countMismatch {
			code = "INDEX_COUNT_MISMATCH"
			reason = fmt.Sprintf("INDEX_COUNT_MISMATCH: indexed=%d expected=%d active=%d", in.IndexedCount, in.ExpectedActiveCount, counts.ActiveCount)
		}
		failedRow, ferr := tx.Queries().FailCatalogIndexGeneration(ctx, q.FailCatalogIndexGenerationParams{
			ExpectedCount: in.ExpectedActiveCount,
			IndexedCount:  in.IndexedCount,
			Checksum:      pgtype.Text{String: in.Checksum, Valid: true},
			FailureReason: pgtype.Text{String: reason, Valid: true},
			ID:            gen.ID,
		})
		if ferr != nil {
			return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
		}
		_, _, sseEv, jfail := jobs.Fail(ctx, tx, in.JobID, jobs.FailInput{
			WorkerID:     in.WorkerID,
			FenceToken:   in.FenceToken,
			ErrorCode:    code,
			ErrorMessage: reason,
			Retryable:    false,
		}, requestID)
		if jfail != nil {
			return IndexGenerationPromotedView{}, 0, nil, jfail
		}
		var emitted []events.Event
		if sseEv != nil {
			emitted = append(emitted, *sseEv)
		}
		return IndexGenerationPromotedView{
			GenerationID:      gen.ID,
			Status:            "FAILED",
			ActiveGeneration:  prevActiveCol,
			PreservedPrevious: prevActiveCol != nil,
			Reason:            &reason,
		}, failedRow.Version, emitted, nil
	}

	if err := tx.Queries().SupersedeActiveCatalogIndexGenerations(ctx, gen.ID); err != nil {
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	embModel := strings.TrimSpace(in.EmbeddingModel)
	if embModel == "" {
		embModel = DefaultEmbeddingModel
	}
	sparseModel := strings.TrimSpace(in.SparseModel)
	if sparseModel == "" {
		sparseModel = DefaultSparseModel
	}
	rerankModel := strings.TrimSpace(in.RerankerModel)
	if rerankModel == "" {
		rerankModel = DefaultRerankerModel
	}
	act, err := tx.Queries().ActivateCatalogIndexGeneration(ctx, q.ActivateCatalogIndexGenerationParams{
		ExpectedCount:  in.ExpectedActiveCount,
		IndexedCount:   in.IndexedCount,
		Checksum:       pgtype.Text{String: in.Checksum, Valid: true},
		EmbeddingModel: embModel,
		SparseModel:    sparseModel,
		RerankerModel:  rerankModel,
		CollectionName: in.CollectionName,
		ID:             gen.ID,
	})
	if err != nil {
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	resJSON, _ := json.Marshal(map[string]any{"generation_id": gen.ID, "collection_name": act.CollectionName, "indexed_count": act.IndexedCount})
	resDigest := sha256.Sum256(resJSON)
	if _, err := tx.Queries().CompleteJobRow(ctx, q.CompleteJobRowParams{
		ResultDigest: pgtype.Text{String: hex.EncodeToString(resDigest[:]), Valid: true},
		Result:       resJSON,
		ID:           in.JobID,
		LeaseOwner:   pgtype.Text{String: in.WorkerID, Valid: true},
		FenceToken:   in.FenceToken,
	}); err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return IndexGenerationPromotedView{}, 0, nil, command.Problem("STALE_FENCE", 409)
		}
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	if err := tx.Queries().FinishJobAttempt(ctx, q.FinishJobAttemptParams{
		Outcome:    "SUCCEEDED",
		JobID:      in.JobID,
		FenceToken: in.FenceToken,
	}); err != nil {
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	tp := outbox.NormalizeTraceparent(traceparent)
	obRow, err := outbox.Enqueue(ctx, tx, "catalog.index.promoted.v1", "CATALOG_INDEX", gen.ID, act.Version, nil, nil, tp, map[string]any{
		"generation_id":     gen.ID,
		"collection_name":   act.CollectionName,
		"indexed_sku_count": act.IndexedCount,
		"checksum":          in.Checksum,
	})
	if err != nil {
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	diff, _ := json.Marshal(map[string]any{"generation_id": gen.ID, "collection_name": act.CollectionName, "indexed_sku_count": act.IndexedCount})
	if err := tx.RecordSystemAudit(ctx, q.RecordSystemAuditParams{
		TenantID:  tx.ID(),
		ActorID:   curJob.RequestedBy,
		Action:    "promoteCatalogIndexGeneration",
		Entity:    "catalog_index",
		EntityID:  gen.ID,
		Version:   act.Version,
		Reason:    "Catalog index generation promoted",
		Diff:      diff,
		RequestID: requestID,
		TraceID:   curJob.TraceID,
	}); err != nil {
		return IndexGenerationPromotedView{}, 0, nil, command.Problem("UNAVAILABLE", 503)
	}
	col := act.CollectionName
	return IndexGenerationPromotedView{
		GenerationID:      gen.ID,
		Status:            "ACTIVE",
		ActiveGeneration:  &col,
		PreservedPrevious: false,
		Reason:            nil,
	}, act.Version, []events.Event{outbox.ToSSEEvent(obRow)}, nil
}
