from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

JobStage = Literal[
    "DOCUMENT_SCAN",
    "DOCUMENT_EXTRACT",
    "MATCH_ROWS",
    "CATALOG_INDEX_REBUILD",
    "DOCUMENT_PARSE_CHUNK",
    "DOCUMENT_EXTRACT_CHUNK",
    "DOCUMENT_MATCH_CHUNK",
    "DOCUMENT_FINALIZE",
    "CATALOG_IMPORT",
    "INDEX_BATCH",
    "INDEX_PROMOTE",
    "REPORT_EXPORT",
    "EVAL_SHARD",
]

JobQueue = Literal[
    "scan",
    "ocr",
    "extract",
    "match",
    "index",
    "general",
    "eval",
]

ScanVerdict = Literal["CLEAN", "REJECTED", "FAILED"]


class JobDispatchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    eventId: UUID
    jobId: UUID
    tenantId: UUID
    stage: JobStage
    queue: JobQueue
    generation: int = Field(ge=1)
    schemaVersion: int = Field(ge=1)
    traceparent: str = Field(pattern=r"^00-[a-f0-9]{32}-[a-f0-9]{16}-[a-f0-9]{2}$")


class JobDispatchAck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    accepted: bool
    taskId: str = Field(min_length=1, max_length=160)
    jobId: str
    queue: JobQueue


class ScanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    documentId: UUID
    jobId: UUID
    workerId: str = Field(min_length=1, max_length=160)
    fenceToken: int = Field(ge=1)
    filename: str = Field(min_length=1, max_length=255)
    declaredMime: str = Field(max_length=160)
    maxBytes: int = Field(ge=1, le=26_214_400)


class ScanReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    documentId: str
    verdict: ScanVerdict
    detectedMime: str = Field(max_length=160)
    serverSha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    sizeBytes: int = Field(ge=0)
    pageCount: int | None = Field(default=None, ge=0)
    reasonCodes: list[str]
    scannerVersion: str = Field(min_length=1, max_length=80)
    retryable: bool


class ExtractRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    documentId: UUID
    jobId: UUID
    runId: UUID
    tenantId: UUID
    workerId: str = Field(min_length=1, max_length=160)
    fenceToken: int = Field(ge=1)
    filename: str = Field(min_length=1, max_length=255)
    declaredMime: str = Field(max_length=160)
    simulateFault: str | None = None


class MatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    documentId: UUID
    jobId: UUID
    runId: UUID
    tenantId: UUID
    workerId: str = Field(min_length=1, max_length=160)
    fenceToken: int = Field(ge=1)
    policyVersion: str = Field(min_length=1, max_length=80)
    calibratedAutoEnabled: bool
    simulateQdrantOutage: bool = False


class AiIndexRebuildRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenantId: UUID
    jobId: UUID
    generationId: UUID
    workerId: str = Field(min_length=1, max_length=160)
    fenceToken: int = Field(ge=1)
    simulateInterrupt: bool = False
    simulateCountMismatch: bool = False
