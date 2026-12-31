package reporting

import (
	"strings"
	"testing"
)

const sampleImpact = `{"caseId":"SYN-000007","arm":"AI_ASSISTED","confirmed":true,"valid":true,"reviewSeconds":3,"procurementSeconds":4,"checkingSeconds":2,"correctionSeconds":1,"aiWaitSeconds":10,"elapsedSeconds":12,"rows":4,"autoMatched":2,"reviewed":2,"knownDiscrepancies":2,"detected":1,"falsePositives":1,"rework":1,"hourlyVnd":3600,"aiVnd":9,"readySeconds":5}`

func TestImpactMetrics(t *testing.T) {
	sample, err := parseImpact([]byte(sampleImpact))
	if err != nil {
		t.Fatal(err, sample)
	}
	for _, bad := range []string{`"confirmed":false`, `"valid":null`, `"rows":1`, `"arm":"MANUAL"`, `"caseId":"real"`, `"elapsedSeconds":9`, `"detected":3`, `"hourlyVnd":-1`, `"reviewSeconds":1.5`, `"readySeconds":13`} {
		k, _, _ := strings.Cut(bad, ":")
		start := strings.Index(sampleImpact, k)
		end := strings.IndexAny(sampleImpact[start:], ",}")
		if _, err := parseImpact([]byte(sampleImpact[:start] + bad + sampleImpact[start+end:])); err == nil {
			t.Error(bad)
		}
	}
	totals := newTotals(sample.Arm)
	totals.add(sample)
	sample.Valid = false
	totals.add(sample)
	if totals["activeSeconds"] != int64(20) || totals["valid"] != int64(1) || totals["laborVnd"] != int64(20) || totals["aiVnd"] != int64(18) || totals["missed"] != int64(2) || totals["leadCount"] != int64(0) || totals["validElapsedSeconds"] != int64(12) {
		t.Fatal(totals)
	}
}
