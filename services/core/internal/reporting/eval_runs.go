package reporting

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	jsonstrict "encoding/json/v2"
	"math"
	"regexp"
	"slices"

	"github.com/google/uuid"

	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

type evaluationPins struct {
	Dataset  string `json:"datasetSha256"`
	Config   string `json:"configSha256"`
	Commit   string `json:"commitSha"`
	Manifest string `json:"manifestSha256"`
}

var shaPattern = regexp.MustCompile("^[a-f0-9]{64}$")
var commitPattern = regexp.MustCompile("^[a-f0-9]{40}$")

func Evaluations(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	switch req.Operation {
	case "listEvalRuns":
		rows, err := tx.Queries().ListEvalRuns(ctx, q.ListEvalRunsParams{AfterID: req.After, PageSize: req.Limit + 1})
		if err != nil {
			return command.Result{}, err
		}
		return command.List(rows)
	case "createEvalRun":
		var pins evaluationPins
		if err := command.Decode(req.Body, &pins); err != nil {
			return command.Result{}, err
		}
		if !shaPattern.MatchString(pins.Dataset) || !shaPattern.MatchString(pins.Config) || !shaPattern.MatchString(pins.Manifest) || !commitPattern.MatchString(pins.Commit) {
			return command.Result{}, command.Problem("INVALID_EVAL_PINS", 422)
		}
		req.ID = uuid.NewString()
		err := tx.Queries().CreateEvalRun(ctx, q.CreateEvalRunParams{ID: req.ID, TenantID: tx.ID(), RequestedBy: req.Actor, DatasetSha256: pins.Dataset, ConfigSha256: pins.Config, CommitSha: pins.Commit, ManifestSha256: pins.Manifest})
		if err != nil {
			return command.Result{}, err
		}
	}
	row, err := tx.Queries().GetEvalRun(ctx, req.ID)
	if err != nil {
		return command.Result{}, err
	}
	version := int64(1)
	view := map[string]any{"id": row.ID, "createdAt": row.CreatedAt.Time, "state": "PENDING", "datasetSha256": row.DatasetSha256, "configSha256": row.ConfigSha256, "commitSha": row.CommitSha, "manifestSha256": row.ManifestSha256}
	if row.ManifestText.Valid {
		version = 2
		view["state"] = "RECORDED"
		view["recordedAt"] = row.RecordedAt.Time
		if validateEvaluation(row.ManifestText.String, row) == nil {
			view["manifest"] = json.RawMessage(row.ManifestText.String)
		}
	}
	view["version"] = version
	return command.Item(row.ID, version, view)
}

type EvalSubmission struct {
	TenantID string `json:"tenantId"`
	RunID    string `json:"runId"`
	Manifest string `json:"manifest"`
}

func RecordEvaluation(ctx context.Context, tx *db.TenantTx, in EvalSubmission, requestID, traceID string) (string, error) {
	if _, err := tx.Queries().OrgLock(ctx, tx.ID()); err != nil {
		return "", err
	}
	run, err := tx.Queries().GetEvalRun(ctx, in.RunID)
	if err != nil {
		return "", err
	}
	member, err := tx.Queries().CheckMember(ctx, run.RequestedBy)
	if err != nil {
		return "", err
	}
	if member.Status != "ACTIVE" || !slices.Contains(db.Permissions(member.Roles), "evaluation.manage") {
		return "", command.Problem("FORBIDDEN", 403)
	}
	if err := validateEvaluation(in.Manifest, run); err != nil {
		return "", err
	}
	count, err := tx.Queries().RecordEvalResult(ctx, q.RecordEvalResultParams{TenantID: tx.ID(), RunID: in.RunID, ManifestSha256: run.ManifestSha256, ManifestText: in.Manifest})
	if err != nil {
		return "", err
	}
	if count == 1 {
		diff, _ := json.Marshal(map[string]string{"manifestSha256": run.ManifestSha256, "workload": "worker-eval"})
		err = tx.RecordAudit(ctx, q.RecordParams{TenantID: tx.ID(), ActorID: run.RequestedBy, Entity: "eval_run", EntityID: run.ID, Version: 2, Action: "recordEvalResult", Reason: "Received pinned development evaluation", Diff: diff, RequestID: requestID, TraceID: traceID})
	}
	return run.ManifestSha256, err
}

type evalVariant struct {
	Overall metrics            `json:"overall"`
	Slices  map[string]metrics `json:"slices"`
}

func validateEvaluation(raw string, run q.GetEvalRunRow) error {
	hash := sha256.Sum256([]byte(raw))
	mismatch := command.Problem("EVAL_PIN_MISMATCH", 409)
	if hex.EncodeToString(hash[:]) != run.ManifestSha256 {
		return mismatch
	}
	var manifest struct {
		Dataset   string                 `json:"dataset_sha256"`
		Config    string                 `json:"config_sha256"`
		Commit    string                 `json:"commit_sha"`
		Profile   string                 `json:"profile"`
		Suite     string                 `json:"suite"`
		Split     string                 `json:"split"`
		Model     string                 `json:"model"`
		Host      string                 `json:"host"`
		Runner    string                 `json:"runner_sha256"`
		Runtime   string                 `json:"runtime_sha256"`
		Gates     string                 `json:"gates_sha256"`
		Lock      string                 `json:"data_lock_sha256"`
		Provider  *int                   `json:"provider_calls"`
		Tokens    *int                   `json:"tokens"`
		TopK      int                    `json:"top_k"`
		Latency   metrics                `json:"compute_latency_ms"`
		Files     map[string]string      `json:"test_files"`
		Paths     map[string]metrics     `json:"decision_paths"`
		Mode      string                 `json:"model_mode"`
		InputMode json.RawMessage        `json:"input_mode"`
		Eligible  *bool                  `json:"release_eligible"`
		Auto      *bool                  `json:"calibrated_auto_enabled"`
		Gate      string                 `json:"candidate_gate"`
		Safety    string                 `json:"safety_verdict"`
		Variants  map[string]evalVariant `json:"variants"`
	}
	invalid := command.Problem("INVALID_EVAL_MANIFEST", 422)
	if jsonstrict.Unmarshal([]byte(raw), &manifest, jsonstrict.RejectUnknownMembers(true)) != nil {
		return invalid
	}
	if manifest.Dataset != run.DatasetSha256 || manifest.Config != run.ConfigSha256 || manifest.Commit != run.CommitSha {
		return mismatch
	}
	if manifest.Profile != "development" || manifest.Suite != "matching-comparison" || manifest.Split != "test" || manifest.Mode != "stub" || manifest.Eligible == nil || *manifest.Eligible || manifest.Auto == nil || *manifest.Auto || manifest.Gate != "NOT_ELIGIBLE" || (manifest.Safety != "PASS" && manifest.Safety != "FAIL") {
		return invalid
	}
	if manifest.Model == "" || len(manifest.Model) > 150 || manifest.TopK != 10 || manifest.Provider == nil || *manifest.Provider != 0 || manifest.Tokens == nil || *manifest.Tokens != 0 {
		return invalid
	}
	if len(manifest.InputMode) > 0 {
		var inputMode string
		if json.Unmarshal(manifest.InputMode, &inputMode) != nil || inputMode != "text-only-csv" {
			return invalid
		}
	}
	for _, pin := range []string{manifest.Runner, manifest.Runtime, manifest.Gates, manifest.Lock} {
		if !shaPattern.MatchString(pin) {
			return invalid
		}
	}
	p50, p95 := manifest.Latency["p50"], manifest.Latency["p95"]
	if p50 == nil || p95 == nil || *p50 < 0 || *p95 < *p50 {
		return invalid
	}
	baseline := manifest.Variants["exact_only"]
	if !validMetrics(baseline.Overall) || !validDecisions(manifest.Paths, baseline.Overall, manifest.Safety) {
		return invalid
	}
	names := []string{"exact_only", "fuzzy_only", "bm25_only", "dense_only", "hybrid_rrf", "hybrid_rerank", "hybrid_rerank_gates", "calibrated_policy"}
	if len(manifest.Variants) != len(names) {
		return invalid
	}
	for _, name := range names {
		result := manifest.Variants[name]
		if len(result.Slices) == 0 || len(result.Slices) != len(baseline.Slices) || !matchesBaseline(name, result.Overall, baseline.Overall) {
			return invalid
		}
		for key, slice := range result.Slices {
			if !sliceName.MatchString(key) || !matchesBaseline(name, slice, baseline.Slices[key]) {
				return invalid
			}
		}
	}
	return nil
}

type metrics map[string]*float64

var sliceName = regexp.MustCompile("^(case_type|language|noise):[a-z0-9_-]{1,80}$")

func (m metrics) count(key string, max float64) float64 {
	n := m[key]
	if n == nil || *n < 0 || *n > max || math.Trunc(*n) != *n {
		return -1
	}
	return *n
}

func (m metrics) rate(key string, nullable bool) bool {
	n, exists := m[key]
	if nullable {
		return exists && n == nil
	}
	return n != nil && *n >= 0 && *n <= 1
}

func validDecisions(paths map[string]metrics, exact metrics, verdict string) bool {
	rows := *exact["rows"]
	auto := paths["CALIBRATED_AUTO"]
	if len(paths) != 2 || auto.count("decisions", 0) != 0 || !auto.rate("precision", true) {
		return false
	}
	v := paths["VERIFIED_IDENTIFIER"]
	n := v.count("decisions", rows)
	errors := v.count("errors", n)
	missed := v.count("missed_exact", rows-n)
	units := v.count("independent_components", n)
	failures := v.count("component_failures", min(units, errors))
	if min(n, errors, missed, units, failures) < 0 || (n == 0) != (units == 0) || (errors == 0) != (failures == 0) {
		return false
	}
	if !v.rate("precision", n == 0) || !v.rate("cp95_lower", units == 0) || !v.rate("group_bootstrap_lower", units == 0) {
		return false
	}
	if n > 0 && math.Abs(*v["precision"]-(1-errors/n)) > 1e-12 {
		return false
	}
	if *exact["review_rows"] != rows-n {
		return false
	}
	if n > 0 && errors == 0 {
		unique := *exact["uniquely_matchable"]
		if unique < n || math.Abs(*exact["top_1"]-n/unique) > 1e-12 ||
			math.Abs(*v["cp95_lower"]-math.Pow(0.05, 1/units)) > 1e-12 || *v["group_bootstrap_lower"] != 1 {
			return false
		}
	}
	return (verdict == "PASS") == (n > 0 && errors == 0 && missed == 0)
}

func matchesBaseline(name string, current, baseline metrics) bool {
	if !validMetrics(current) || !validMetrics(baseline) || *current["rows"] != *baseline["rows"] || *current["uniquely_matchable"] != *baseline["uniquely_matchable"] {
		return false
	}
	if name == "exact_only" || name == "calibrated_policy" {
		if *current["review_rows"] != *baseline["review_rows"] {
			return false
		}
	} else if *current["review_rows"] != *current["rows"] {
		return false
	}
	if *current["uniquely_matchable"] == 0 {
		return true
	}
	top, mrr, recall := *current["top_1"], *current["mrr"], *current["recall_at_k"]
	return top <= mrr && mrr <= recall && (name != "exact_only" || top == recall)
}

func validMetrics(m metrics) bool {
	rows := m.count("rows", 1<<31)
	unique := m.count("uniquely_matchable", rows)
	if rows < 1 || unique < 0 || m.count("review_rows", rows) < 0 || m.count("retrieved_without_unique_label", rows-unique) < 0 {
		return false
	}
	return m.rate("top_1", unique == 0) && m.rate("mrr", unique == 0) && m.rate("recall_at_k", unique == 0)
}
