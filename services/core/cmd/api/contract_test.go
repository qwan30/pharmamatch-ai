package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"reflect"
	"testing"

	"pharmamatch/core/internal/tenant"
)

func TestProblemEnvelope(t *testing.T) {
	raw, err := os.ReadFile("../../../../contracts/tests/forbidden.json")
	if err != nil {
		t.Fatal(err)
	}
	var want, got map[string]any
	if err = json.Unmarshal(raw, &want); err != nil {
		t.Fatal(err)
	}
	w := httptest.NewRecorder()
	w.Header().Set("X-Request-Id", want["request_id"].(string))
	fail(w, tenant.Problem("FORBIDDEN", http.StatusForbidden))
	if err = json.Unmarshal(w.Body.Bytes(), &got); err != nil {
		t.Fatal(err)
	}
	if w.Code != 403 || w.Header().Get("Content-Type") != "application/problem+json" || !reflect.DeepEqual(got, want) {
		t.Fatalf("problem response %d %v", w.Code, got)
	}
}
