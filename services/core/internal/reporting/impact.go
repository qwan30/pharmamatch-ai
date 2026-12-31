package reporting

import (
	"context"
	"encoding/json"
	strict "encoding/json/v2"
	"regexp"
	"slices"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"
	"pharmamatch/core/internal/platform/command"
	"pharmamatch/core/internal/platform/db"
	q "pharmamatch/core/internal/platform/db/queries"
)

var caseIDPattern = regexp.MustCompile("^SYN-[0-9]{6}$")
var arms = []string{"MANUAL", "TRADITIONAL", "AI_ASSISTED"}
var intervals = []string{"reviewSeconds", "procurementSeconds", "checkingSeconds", "correctionSeconds", "aiWaitSeconds", "elapsedSeconds"}
var counts = []string{"rows", "autoMatched", "reviewed", "knownDiscrepancies", "detected", "falsePositives", "rework"}

type observation struct {
	CaseID    string           `json:"caseId"`
	Arm       string           `json:"arm"`
	Confirmed bool             `json:"confirmed"`
	Valid     bool             `json:"valid"`
	Metrics   map[string]int64 `json:"-"`
}

func (o observation) active() int64 {
	m := o.Metrics
	return m["reviewSeconds"] + m["procurementSeconds"] + m["checkingSeconds"] + m["correctionSeconds"]
}

func parseImpact(raw []byte) (observation, error) {
	var o observation
	var fields map[string]json.RawMessage
	invalid := command.Problem("INVALID_OBSERVATION", 422)
	if strict.Unmarshal(raw, &fields) != nil || strict.Unmarshal(raw, &o) != nil || !o.Confirmed || !caseIDPattern.MatchString(o.CaseID) || !slices.Contains(arms, o.Arm) || fields["valid"] == nil {
		return o, invalid
	}
	o.Metrics = make(map[string]int64)
	for k, v := range fields {
		if !slices.Contains([]string{"caseId", "arm", "confirmed", "valid"}, k) {
			var n int64
			if strict.Unmarshal(v, &n) != nil {
				return o, invalid
			}
			o.Metrics[k] = n
		}
		if string(v) == "null" {
			return o, invalid
		}
	}
	m := o.Metrics
	for _, key := range slices.Concat(intervals, counts, []string{"hourlyVnd", "aiVnd"}) {
		if _, ok := m[key]; !ok {
			return o, invalid
		}
	}
	for key, value := range m {
		var limit int64
		switch {
		case slices.Contains(intervals, key), key == "readySeconds", key == "leadSeconds":
			limit = 2592000
		case slices.Contains(counts, key):
			limit = 100000
		case key == "hourlyVnd", key == "aiVnd":
			limit = 100000000
		default:
			return o, invalid
		}
		if value < 0 || value > limit {
			return o, invalid
		}
	}
	elapsed, n := m["elapsedSeconds"], m["rows"]
	if elapsed == 0 || o.active() > elapsed || m["readySeconds"] > elapsed || m["leadSeconds"] > elapsed || m["aiWaitSeconds"] > elapsed ||
		n == 0 || m["autoMatched"] > n || m["reviewed"] > n || m["knownDiscrepancies"] > n || m["detected"] > m["knownDiscrepancies"] ||
		m["falsePositives"] > n-m["knownDiscrepancies"] || m["rework"] > n ||
		(o.Arm == "MANUAL" && m["autoMatched"] != 0) || (o.Arm != "AI_ASSISTED" && (m["aiVnd"] != 0 || m["aiWaitSeconds"] != 0)) {
		return o, invalid
	}
	return o, nil
}

func recordImpact(ctx context.Context, tx *db.TenantTx, req command.Request) (command.Result, error) {
	o, err := parseImpact(req.Body)
	if err != nil {
		return command.Result{}, err
	}
	if _, err := tx.Queries().OrgLock(ctx, tx.ID()); err != nil {
		return command.Result{}, err
	}
	id := uuid.NewString()
	changed, err := tx.Queries().RecordImpact(ctx, q.RecordImpactParams{ID: id, TenantID: tx.ID(), ActorID: req.Actor, CaseID: o.CaseID, Arm: o.Arm, Measures: req.Body})
	if err != nil {
		return command.Result{}, err
	}
	if changed != 1 {
		return command.Result{}, command.Problem("CASE_CONFLICT", 409)
	}
	return command.Item(id, 1, map[string]string{"id": id})
}

type armTotals map[string]any

func newTotals(arm string) armTotals {
	result := armTotals{"arm": arm}
	for _, k := range slices.Concat(intervals, counts, []string{"attempts", "valid", "readySeconds", "readyCount", "leadSeconds", "leadCount", "aiVnd", "laborVnd", "activeSeconds", "validElapsedSeconds", "minActiveSeconds", "maxActiveSeconds", "missed"}) {
		result[k] = int64(0)
	}
	return result
}
func (t armTotals) add(o observation) {
	m := o.Metrics
	sum := func(key string, n int64) { t[key] = t[key].(int64) + n }
	for k, n := range m {
		if k != "hourlyVnd" {
			sum(k, n)
		}
	}
	for _, k := range []string{"ready", "lead"} {
		if _, ok := m[k+"Seconds"]; ok {
			sum(k+"Count", 1)
		}
	}
	if o.Valid {
		sum("valid", 1)
		sum("validElapsedSeconds", m["elapsedSeconds"])
	}
	active := o.active()
	if t["attempts"] == int64(0) || t["minActiveSeconds"].(int64) > active {
		t["minActiveSeconds"] = active
	}
	t["maxActiveSeconds"] = max(t["maxActiveSeconds"].(int64), active)
	sum("attempts", 1)
	sum("activeSeconds", active)
	sum("missed", m["knownDiscrepancies"]-m["detected"])
	sum("laborVnd", (active*m["hourlyVnd"]+1800)/3600)
}

func impactReport(ctx context.Context, tx *db.TenantTx, w reportWindow) (command.Result, error) {
	bounds := q.LiveImpactParams{StartAt: pgtype.Timestamptz{Time: w.from.Time, Valid: true}, EndAt: pgtype.Timestamptz{Time: w.to.Time.AddDate(0, 0, 1), Valid: true}}
	raw, err := tx.Queries().LiveImpact(ctx, bounds)
	if err != nil {
		return command.Result{}, err
	}
	var report map[string]any
	if err = json.Unmarshal(raw, &report); err != nil {
		return command.Result{}, err
	}
	samples, err := tx.Queries().ImpactCases(ctx, q.ImpactCasesParams(bounds))
	if err != nil {
		return command.Result{}, err
	}
	cases := map[string][]observation{}
	for _, raw := range samples {
		o, err := parseImpact(raw)
		if err != nil {
			return command.Result{}, err
		}
		cases[o.CaseID] = append(cases[o.CaseID], o)
	}
	var all, matched []armTotals
	for _, arm := range arms {
		all = append(all, newTotals(arm))
		matched = append(matched, newTotals(arm))
	}
	triplets := 0
	for _, group := range cases {
		complete := len(group) == len(arms)
		if complete {
			triplets++
		}
		for _, o := range group {
			i := slices.Index(arms, o.Arm)
			all[i].add(o)
			if complete {
				matched[i].add(o)
			}
		}
	}
	report["cases"], report["triplets"], report["allArms"], report["matchedArms"] = len(cases), triplets, all, matched
	return command.Item(tx.ID(), 1, report)
}
