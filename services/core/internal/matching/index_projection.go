package matching

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"

	"github.com/google/uuid"

	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

const (
	projectionPrefix     = "pm_catalog_v2_gen_"
	legacyPrefix         = "pm_catalog_v1_gen_"
	maxProjectionDeletes = 32
)

func compactID(id string) string {
	return strings.ToLower(strings.ReplaceAll(id, "-", ""))
}

func catalogCollectionPrefix(generationID string) string {
	return projectionPrefix + compactID(generationID) + "_"
}

func catalogCollectionName(generationID string, fenceToken int64) string {
	return catalogCollectionPrefix(generationID) + strconv.FormatInt(fenceToken, 10)
}

func lockCatalogProjection(ctx context.Context, tx *db.TenantTx) error {
	return tx.Queries().LockKey(ctx, "catalog-projection:"+tx.ID())
}

type catalogProjectionPlan struct {
	active             string
	ownedLegacy        map[string]bool
	ownedFencedIDs     map[string]bool
	pruneLegacy        map[string]bool
	pruneFencedThrough map[string]int64
	retain             map[string]bool
}

func makeCatalogProjectionPlan(rows []q.ListCatalogProjectionGenerationsRow) catalogProjectionPlan {
	plan := catalogProjectionPlan{
		ownedLegacy:        map[string]bool{},
		ownedFencedIDs:     map[string]bool{},
		pruneLegacy:        map[string]bool{},
		pruneFencedThrough: map[string]int64{},
		retain:             map[string]bool{},
	}
	previous := 0
	for _, row := range rows {
		if uuid.Validate(row.ID) != nil {
			continue
		}
		id := compactID(row.ID)
		plan.ownedFencedIDs[id] = true
		isLegacy := row.CollectionName == legacyPrefix+id[:12]
		if isLegacy {
			plan.ownedLegacy[row.CollectionName] = true
		}
		switch row.Status {
		case "ACTIVE":
			if isLegacy || belongsToProjection(row.CollectionName, id) {
				plan.active = row.CollectionName
				plan.retain[row.CollectionName] = true
			}
		case "SUPERSEDED":
			if previous < 2 {
				plan.retain[row.CollectionName] = true
				previous++
			}
		}
		if (row.Status == "FAILED" || row.Status == "SUPERSEDED") && isLegacy && !plan.retain[row.CollectionName] {
			plan.pruneLegacy[row.CollectionName] = true
		}
		through := row.FenceToken - 1
		switch row.JobState {
		case "SUCCEEDED", "DEAD_LETTER", "CANCELLED":
			through = row.FenceToken
		}
		if through > 0 {
			plan.pruneFencedThrough[id] = through
		}
	}
	return plan
}

func fencedProjection(name string) (string, int64) {
	suffix, ok := strings.CutPrefix(name, projectionPrefix)
	id, fence, found := strings.Cut(suffix, "_")
	token, err := strconv.ParseInt(fence, 10, 64)
	if !ok || !found || len(id) != 32 || err != nil || token < 1 || strconv.FormatInt(token, 10) != fence {
		return "", 0
	}
	return id, token
}

func fencedProjectionID(name string) string {
	id, _ := fencedProjection(name)
	return id
}

func belongsToProjection(name, compactGenerationID string) bool {
	return fencedProjectionID(name) == compactGenerationID
}

type CatalogProjectionClient struct {
	baseURL string
	http    *http.Client
}

func NewCatalogProjectionClient(baseURL string) (*CatalogProjectionClient, error) {
	parsed, err := url.Parse(baseURL)
	if err != nil || parsed.Host == "" || parsed.User != nil || parsed.RawQuery != "" || parsed.Fragment != "" ||
		parsed.Scheme != "http" && parsed.Scheme != "https" {
		return nil, errors.New("invalid Qdrant URL")
	}
	return &CatalogProjectionClient{
		baseURL: strings.TrimRight(baseURL, "/"),
		http: &http.Client{
			Timeout:       3 * time.Second,
			Transport:     &http.Transport{MaxIdleConnsPerHost: 2, IdleConnTimeout: time.Minute},
			CheckRedirect: func(_ *http.Request, _ []*http.Request) error { return http.ErrUseLastResponse },
		},
	}, nil
}

func (c *CatalogProjectionClient) Reconcile(ctx context.Context, store *db.Store, tenantID string) error {
	var plan catalogProjectionPlan
	var aliases map[string]string
	aliasCtx, cancel := context.WithTimeout(ctx, 4*time.Second)
	defer cancel()
	err := store.InSystemTenant(aliasCtx, tenantID, func(tx *db.TenantTx) error {
		// Serialize the alias read and write with promotions and other dispatcher replicas.
		if err := lockCatalogProjection(aliasCtx, tx); err != nil {
			return err
		}
		rows, err := tx.Queries().ListCatalogProjectionGenerations(aliasCtx)
		if err != nil {
			return err
		}
		plan = makeCatalogProjectionPlan(rows)
		aliases, err = c.repairAlias(aliasCtx, tenantID, plan)
		return err
	})
	if err != nil {
		return err
	}

	gcCtx, cancelGC := context.WithTimeout(ctx, 4*time.Second)
	defer cancelGC()
	return c.prune(gcCtx, plan, aliases)
}

type collectionAlias struct {
	Name       string `json:"alias_name"`
	Collection string `json:"collection_name,omitempty"`
}

func (c *CatalogProjectionClient) repairAlias(ctx context.Context, tenantID string, plan catalogProjectionPlan) (map[string]string, error) {
	if uuid.Validate(tenantID) != nil {
		return nil, errors.New("invalid catalog projection tenant")
	}
	var listed struct {
		Result *struct {
			Aliases []collectionAlias `json:"aliases"`
		} `json:"result"`
	}
	if err := c.request(ctx, http.MethodGet, "/aliases", nil, &listed); err != nil {
		return nil, err
	}
	if listed.Result == nil || listed.Result.Aliases == nil {
		return nil, errors.New("invalid Qdrant aliases response")
	}
	aliases := make(map[string]string, len(listed.Result.Aliases))
	for _, alias := range listed.Result.Aliases {
		if alias.Name == "" || alias.Collection == "" {
			return nil, errors.New("invalid Qdrant alias")
		}
		aliases[alias.Name] = alias.Collection
	}
	tenant := compactID(tenantID)
	names := []string{"pm_catalog_v2_active_" + tenant}
	legacy := "pm_catalog_v1_active_" + tenant[:12]
	if plan.ownedLegacy[aliases[legacy]] || plan.ownedFencedIDs[fencedProjectionID(aliases[legacy])] {
		names = append(names, legacy)
	}
	if plan.active == "" {
		return aliases, nil
	}
	var actions []map[string]collectionAlias
	for _, name := range names {
		if aliases[name] == plan.active {
			continue
		}
		if aliases[name] != "" {
			actions = append(actions, map[string]collectionAlias{"delete_alias": {Name: name}})
		}
		actions = append(actions, map[string]collectionAlias{"create_alias": {Name: name, Collection: plan.active}})
		aliases[name] = plan.active
	}
	if len(actions) > 0 {
		var applied struct {
			Result bool `json:"result"`
		}
		if err := c.request(ctx, http.MethodPost, "/collections/aliases", map[string]any{"actions": actions}, &applied); err != nil {
			return nil, err
		}
		if !applied.Result {
			return nil, errors.New("alias change was not applied by Qdrant")
		}
	}
	return aliases, nil
}

func (c *CatalogProjectionClient) prune(ctx context.Context, plan catalogProjectionPlan, aliases map[string]string) error {
	if len(plan.pruneFencedThrough) == 0 && len(plan.pruneLegacy) == 0 {
		return nil
	}
	protected := map[string]bool{plan.active: true}
	for _, collection := range aliases {
		protected[collection] = true
	}
	var listed struct {
		Result *struct {
			Collections []struct {
				Name string `json:"name"`
			} `json:"collections"`
		} `json:"result"`
	}
	if err := c.request(ctx, http.MethodGet, "/collections", nil, &listed); err != nil {
		return err
	}
	if listed.Result == nil || listed.Result.Collections == nil {
		return errors.New("invalid Qdrant collections response")
	}
	var failures error
	deleted := 0
	for _, collection := range listed.Result.Collections {
		name := collection.Name
		id, fence := fencedProjection(name)
		oldAttempt := fence > 0 && fence <= plan.pruneFencedThrough[id]
		if protected[name] || plan.retain[name] || !oldAttempt && !plan.pruneLegacy[name] {
			continue
		}
		err := c.request(ctx, http.MethodDelete, "/collections/"+name, nil, nil)
		failures = errors.Join(failures, err)
		deleted++
		if deleted == maxProjectionDeletes || ctx.Err() != nil {
			break
		}
	}
	return failures
}

func (c *CatalogProjectionClient) request(ctx context.Context, method, path string, body any, out any) error {
	var reader io.Reader
	if body != nil {
		data, err := json.Marshal(body)
		if err != nil {
			return err
		}
		reader = bytes.NewReader(data)
	}
	req, err := http.NewRequestWithContext(ctx, method, c.baseURL+path, reader)
	if err != nil {
		return err
	}
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	response, err := c.http.Do(req)
	if err != nil {
		return err
	}
	defer func() { _ = response.Body.Close() }()
	if method == http.MethodDelete && response.StatusCode == http.StatusNotFound {
		return nil
	}
	if response.StatusCode != http.StatusOK {
		return fmt.Errorf("unexpected Qdrant status %d for %s", response.StatusCode, method)
	}
	if out != nil {
		return json.NewDecoder(io.LimitReader(response.Body, 4<<20)).Decode(out)
	}
	_, err = io.Copy(io.Discard, io.LimitReader(response.Body, 4096))
	return err
}
