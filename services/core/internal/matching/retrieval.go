package matching

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"unicode"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"

	"pharmamatch/core/internal/jobs"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
	"pharmamatch/core/internal/platform/identity"
)

const (
	matchLookupPage   = 100
	maxMatchHydration = 5000
)

type MatchCandidateLookupInput struct {
	WorkerID   string   `json:"workerId"`
	FenceToken int64    `json:"fenceToken"`
	RowOffset  *int     `json:"rowOffset"`
	SkuIDs     []string `json:"skuIds"`
}

type MatchCandidateLookupRow struct {
	RowID         string   `json:"rowId"`
	ExactSkuID    *string  `json:"exactSkuId"`
	ExactConflict bool     `json:"exactConflict"`
	FuzzySkuIDs   []string `json:"fuzzySkuIds"`
}

type MatchCandidateLookup struct {
	ActiveGenerationID *string                   `json:"activeGenerationId"`
	CollectionName     *string                   `json:"collectionName"`
	Rows               []MatchCandidateLookupRow `json:"rows"`
	Items              []CatalogIndexSkuItem     `json:"items"`
}

type matchLookupRow struct {
	RowID       string `json:"rowId"`
	RawName     string `json:"rawName"`
	Brand       string `json:"brand"`
	SupplierSku string `json:"supplierSku"`
	Barcode     string `json:"barcode"`
}

type exactKey struct{ code, kind string }

func (r matchLookupRow) identifiers() []exactKey {
	keys := make([]exactKey, 0, 2)
	if code := strings.TrimSpace(r.SupplierSku); identity.Known(code) {
		keys = append(keys, exactKey{strings.ToUpper(code), "S"})
	}
	if code := strings.TrimSpace(r.Barcode); identity.Known(code) {
		keys = append(keys, exactKey{strings.ToUpper(code), "B"})
	}
	return keys
}

func (key exactKey) lookupKey() string {
	return key.kind + ":" + key.code
}

func uniqueMatchTarget(keys []exactKey, exact map[exactKey][]string) (string, bool) {
	var selected string
	for _, key := range keys {
		hits := exact[key]
		switch {
		case len(hits) == 0:
		case len(hits) > 1 || selected != "" && selected != hits[0]:
			return "", true
		default:
			selected = hits[0]
		}
	}
	return selected, false
}

func (r matchLookupRow) fuzzyTerm() string {
	for _, name := range []string{r.Brand, observedBrand(r.RawName), r.RawName} {
		chars := []rune(strings.ToLower(normalizeRowText(name)))
		term := string(chars[:min(len(chars), 160)])
		if strings.IndexFunc(term, func(c rune) bool { return unicode.IsLetter(c) || unicode.IsNumber(c) }) >= 0 {
			return term
		}
	}
	return ""
}

func ResolveMatchCandidates(ctx context.Context, tx *db.TenantTx, jobID string, in MatchCandidateLookupInput) (MatchCandidateLookup, error) {
	view := MatchCandidateLookup{
		Rows:  []MatchCandidateLookupRow{},
		Items: []CatalogIndexSkuItem{},
	}
	if !identity.Text(in.WorkerID) || in.FenceToken < 1 ||
		(in.RowOffset == nil) == (len(in.SkuIDs) == 0) ||
		(in.RowOffset != nil && *in.RowOffset < 0) || len(in.SkuIDs) > maxMatchHydration {
		return view, command.Problem("INVALID", 422)
	}
	for _, id := range in.SkuIDs {
		if len(id) != 36 || uuid.Validate(id) != nil {
			return view, command.Problem("INVALID", 422)
		}
	}
	job, err := tx.Queries().LookupMatchJob(ctx, jobID)
	if err != nil {
		return view, err
	}
	if job.Stage != StageMatchRows {
		return view, command.Problem("NOT_FOUND", 404)
	}
	if bad := jobs.ValidateActiveLease(job.State, job.LeaseOwner.String, in.WorkerID, job.FenceToken, in.FenceToken, job.LeaseValid); bad != nil {
		return view, bad
	}
	gen, err := tx.Queries().GetActiveCatalogIndexGeneration(ctx)
	switch {
	case err == nil:
		view.ActiveGenerationID, view.CollectionName = &gen.ID, &gen.CollectionName
	case !errors.Is(err, pgx.ErrNoRows):
		return view, err
	}
	skuIDs := in.SkuIDs
	if in.RowOffset != nil {
		view.Rows, skuIDs, err = lookupMatchRows(ctx, tx, job.EntityID, job.Payload, *in.RowOffset)
		if err != nil {
			return view, err
		}
	}
	if len(skuIDs) > 0 {
		current, err := tx.Queries().ListCurrentMatchSkus(ctx, skuIDs)
		if err != nil {
			return view, err
		}
		skus := make([]q.ListCatalogSnapshotSkusRow, len(current))
		for i, sku := range current {
			skus[i] = q.ListCatalogSnapshotSkusRow(sku)
		}
		view.Items, err = hydrateCatalogIndexItems(ctx, tx, skus)
		if err != nil {
			return view, err
		}
	}
	return view, nil
}

func lookupMatchRows(ctx context.Context, tx *db.TenantTx, docID string, body []byte, offset int) ([]MatchCandidateLookupRow, []string, error) {
	var payload struct {
		Rows []matchLookupRow `json:"rows"`
	}
	if err := json.Unmarshal(body, &payload); err != nil {
		return nil, nil, err
	}
	if offset > len(payload.Rows) {
		return nil, nil, command.Problem("INVALID", 422)
	}
	rows := payload.Rows[offset:min(offset+matchLookupPage, len(payload.Rows))]
	terms := make([]string, len(rows))
	keys := []string{}
	seen := map[exactKey]struct{}{}
	for i, row := range rows {
		terms[i] = row.fuzzyTerm()
		for _, key := range row.identifiers() {
			if _, ok := seen[key]; !ok {
				seen[key] = struct{}{}
				keys = append(keys, key.lookupKey())
			}
		}
	}
	doc, err := tx.Queries().GetDocument(ctx, docID)
	if err != nil {
		return nil, nil, err
	}
	supplierID := doc.SupplierID.String()
	exact := map[exactKey][]string{}
	if len(keys) > 0 {
		hits, err := tx.Queries().LookupMatchExact(ctx, q.LookupMatchExactParams{
			TenantID: tx.ID(), SupplierID: supplierID, Keys: keys,
		})
		if err != nil {
			return nil, nil, err
		}
		for _, hit := range hits {
			key := exactKey{hit.Code, hit.Kind}
			exact[key] = append(exact[key], hit.SkuID)
		}
	}
	fuzzy, err := tx.Queries().LookupMatchFuzzy(ctx, q.LookupMatchFuzzyParams{
		TenantID: tx.ID(), SupplierID: supplierID, Terms: terms,
	})
	if err != nil {
		return nil, nil, err
	}
	resolved := make([]MatchCandidateLookupRow, len(rows))
	unique := []string{}
	for i, row := range rows {
		resolved[i] = MatchCandidateLookupRow{RowID: row.RowID, FuzzySkuIDs: []string{}}
		target, conflict := uniqueMatchTarget(row.identifiers(), exact)
		resolved[i].ExactConflict = conflict
		if target != "" {
			resolved[i].ExactSkuID = &target
			unique = append(unique, target)
		}
	}
	for _, hit := range fuzzy {
		if hit.Ordinal < 1 || int(hit.Ordinal) > len(resolved) {
			return nil, nil, fmt.Errorf("invalid fuzzy lookup ordinal %d", hit.Ordinal)
		}
		r := &resolved[hit.Ordinal-1]
		r.FuzzySkuIDs = append(r.FuzzySkuIDs, hit.SkuID)
	}
	return resolved, unique, nil
}
