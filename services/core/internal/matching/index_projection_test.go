package matching

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"testing"

	q "pharmamatch/core/internal/platform/db/queries"
)

func TestCatalogProjectionRepairAndPrune(t *testing.T) {
	const tenant = "10000000-0000-4000-8000-000000000000"
	const dead = "10000000-0000-4000-8000-000000000011"
	const building = "10000000-0000-4000-8000-000000000010"
	const active = "10000000-0000-4000-8000-000000000009"
	const previous = "10000000-0000-4000-8000-000000000008"
	const retained = "10000000-0000-4000-8000-000000000007"
	const retired = "10000000-0000-4000-8000-000000000006"
	const foreign = "20000000-0000-4000-8000-000000000007"
	current := catalogCollectionName(active, 2)
	plan := makeCatalogProjectionPlan([]q.ListCatalogProjectionGenerationsRow{
		{ID: dead, Status: "BUILDING", FenceToken: 2, JobState: "DEAD_LETTER"},
		{ID: building, Status: "BUILDING", FenceToken: 2, JobState: "RUNNING"},
		{ID: active, Status: "ACTIVE", FenceToken: 2, JobState: "SUCCEEDED", CollectionName: current},
		{ID: previous, Status: "SUPERSEDED", FenceToken: 1, JobState: "SUCCEEDED", CollectionName: catalogCollectionName(previous, 1)},
		{ID: retained, Status: "SUPERSEDED", FenceToken: 1, JobState: "SUCCEEDED", CollectionName: catalogCollectionName(retained, 1)},
		{ID: retired, Status: "SUPERSEDED", FenceToken: 2, JobState: "SUCCEEDED", CollectionName: catalogCollectionName(retired, 2)},
	})
	aliasName := "pm_catalog_v2_active_" + compactID(tenant)
	aliases := []collectionAlias{{Name: aliasName, Collection: catalogCollectionName(previous, 1)}}
	var deleted []string
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var result any
		switch {
		case r.Method == http.MethodGet && r.URL.Path == "/aliases":
			result = map[string]any{"aliases": aliases}
		case r.Method == http.MethodPost && r.URL.Path == "/collections/aliases":
			var update struct {
				Actions []map[string]collectionAlias `json:"actions"`
			}
			if err := json.NewDecoder(r.Body).Decode(&update); err != nil || len(update.Actions) != 2 ||
				update.Actions[0]["delete_alias"].Name != aliasName || update.Actions[1]["create_alias"].Collection != current {
				t.Errorf("unexpected alias update %#v, %v", update, err)
				w.WriteHeader(http.StatusBadRequest)
				return
			}
			aliases[0].Collection = current
			result = true
		case r.Method == http.MethodGet && r.URL.Path == "/collections":
			var items []map[string]string
			for _, name := range []string{
				catalogCollectionName(dead, 2), catalogCollectionName(building, 1), catalogCollectionName(building, 2),
				catalogCollectionName(active, 1), current, catalogCollectionName(previous, 1),
				catalogCollectionName(retained, 1), catalogCollectionName(retired, 2), catalogCollectionName(foreign, 1),
			} {
				items = append(items, map[string]string{"name": name})
			}
			result = map[string]any{"collections": items}
		case r.Method == http.MethodDelete && strings.HasPrefix(r.URL.Path, "/collections/"):
			deleted = append(deleted, strings.TrimPrefix(r.URL.Path, "/collections/"))
			result = true
		default:
			t.Errorf("unexpected Qdrant request %s %s", r.Method, r.URL.Path)
			w.WriteHeader(http.StatusNotFound)
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"result": result})
	}))
	defer server.Close()
	client, err := NewCatalogProjectionClient(server.URL)
	if err != nil {
		t.Fatal(err)
	}
	aliasMap, err := client.repairAlias(context.Background(), tenant, plan)
	if err != nil {
		t.Fatal(err)
	}
	if err := client.prune(context.Background(), plan, aliasMap); err != nil {
		t.Fatal(err)
	}
	want := []string{catalogCollectionName(dead, 2), catalogCollectionName(building, 1), catalogCollectionName(active, 1), catalogCollectionName(retired, 2)}
	if !slices.Equal(deleted, want) {
		t.Fatalf("deleted %v, want %v", deleted, want)
	}
}
