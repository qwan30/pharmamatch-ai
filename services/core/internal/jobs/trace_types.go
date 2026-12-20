package jobs

type TraceStage struct {
	Stage      string `json:"stage"`
	Status     string `json:"status"`
	DurationMs int64  `json:"durationMs"`
	Calls      int64  `json:"calls"`
}

type TraceAttempt struct {
	AttemptNo    int64        `json:"attemptNo"`
	Generation   *int64       `json:"generation"`
	Outcome      string       `json:"outcome"`
	StartedAt    string       `json:"startedAt"`
	FinishedAt   *string      `json:"finishedAt"`
	DurationMs   *int64       `json:"durationMs"`
	QueueWaitMs  *int64       `json:"queueWaitMs"`
	ErrorClass   *string      `json:"errorClass"`
	ErrorCode    *string      `json:"errorCode"`
	Observations []TraceStage `json:"observations"`
}

type TraceJob struct {
	Id                string         `json:"id"`
	Stage             string         `json:"stage"`
	State             string         `json:"state"`
	RunId             string         `json:"runId"`
	TraceId           *string        `json:"traceId"`
	Generation        int64          `json:"generation"`
	CreatedAt         string         `json:"createdAt"`
	Attempts          []TraceAttempt `json:"attempts"`
	AttemptsTruncated bool           `json:"attemptsTruncated"`
}

type TraceUsage struct {
	Calls                 int64  `json:"calls"`
	InputTokens           int64  `json:"inputTokens"`
	OutputTokens          int64  `json:"outputTokens"`
	CacheTokens           int64  `json:"cacheTokens"`
	CacheRateBps          *int64 `json:"cacheRateBps"`
	EstimatedCostMicroUsd int64  `json:"estimatedCostMicroUsd"`
	FallbackCalls         int64  `json:"fallbackCalls"`
	RepairCalls           int64  `json:"repairCalls"`
}

type TraceProviderCall struct {
	JobId                 *string `json:"jobId"`
	Provider              string  `json:"provider"`
	Model                 string  `json:"model"`
	Status                string  `json:"status"`
	LatencyMs             int64   `json:"latencyMs"`
	AttemptNo             int64   `json:"attemptNo"`
	FallbackUsed          bool    `json:"fallbackUsed"`
	RepairUsed            bool    `json:"repairUsed"`
	ErrorClass            *string `json:"errorClass"`
	InputTokens           int64   `json:"inputTokens"`
	OutputTokens          int64   `json:"outputTokens"`
	CacheTokens           int64   `json:"cacheTokens"`
	EstimatedCostMicroUsd int64   `json:"estimatedCostMicroUsd"`
}

type TraceRow struct {
	Ordinal        int64    `json:"ordinal"`
	ConfidenceBps  int64    `json:"confidenceBps"`
	EvidenceCount  int64    `json:"evidenceCount"`
	Decision       *string  `json:"decision"`
	Reasons        []string `json:"reasons"`
	CandidateCount int64    `json:"candidateCount"`
	TopScoreBps    *int64   `json:"topScoreBps"`
	FailedGates    []string `json:"failedGates"`
	Exact          bool     `json:"exact"`
}

type AiTrace struct {
	DocumentReasons   []string            `json:"documentReasons"`
	EntityType        string              `json:"entityType"`
	EntityId          string              `json:"entityId"`
	RequestIds        []string            `json:"requestIds"`
	RequestsTruncated bool                `json:"requestsTruncated"`
	Jobs              []TraceJob          `json:"jobs"`
	JobsTruncated     bool                `json:"jobsTruncated"`
	UsageVisible      bool                `json:"usageVisible"`
	Usage             TraceUsage          `json:"usage"`
	ProviderCalls     []TraceProviderCall `json:"providerCalls"`
	CallsTruncated    bool                `json:"callsTruncated"`
	DocumentStatus    *string             `json:"documentStatus"`
	DocumentType      *string             `json:"documentType"`
	PageCount         *int64              `json:"pageCount"`
	InputBytes        *int64              `json:"inputBytes"`
	CurrentRunId      *string             `json:"currentRunId"`
	ExtractionMethod  *string             `json:"extractionMethod"`
	ParserVersion     *string             `json:"parserVersion"`
	ModelVersion      *string             `json:"modelVersion"`
	ConfidenceBps     *int64              `json:"confidenceBps"`
	RetrievalDegraded *bool               `json:"retrievalDegraded"`
	RowCount          *int64              `json:"rowCount"`
	Rows              []TraceRow          `json:"rows"`
	RowsTruncated     bool                `json:"rowsTruncated"`
}
