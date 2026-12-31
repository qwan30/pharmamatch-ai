from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlsplit

ALL_CAPABILITIES = frozenset({"extract", "match", "copilot"})
DEFAULT_DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_DEEPSEEK_MODEL = "deepseek-chat"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_SILICONFLOW_BASE_URL = "https://api.siliconflow.com/v1"
DEFAULT_EMBEDDING_MODEL = "BAAI/bge-m3"
DEFAULT_RERANK_MODEL = "BAAI/bge-reranker-v2-m3"


def _valid_http_url(url: str) -> bool:
    if not url:
        return False
    parts = urlsplit(url)
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


def _positive_int(raw: str | None, fallback: int) -> int:
    if raw is None or not raw.strip():
        return fallback
    try:
        parsed = int(raw.strip())
    except ValueError:
        return 0
    return max(0, parsed)


def _positive_float(raw: str | None, fallback: float) -> float:
    if raw is None or not raw.strip():
        return fallback
    try:
        parsed = float(raw.strip())
    except ValueError:
        return fallback
    return parsed if parsed > 0 else fallback


@dataclass(frozen=True, slots=True)
class AIRuntimeConfig:
    model_mode: str
    calibrated_auto_enabled: bool
    capabilities: frozenset[str]
    deepseek_api_key: str
    deepseek_base_url: str
    deepseek_model: str
    gemini_api_key: str
    gemini_model: str
    ocr_bridge_url: str
    ocr_bridge_token: str
    embedding_api_key: str
    embedding_base_url: str
    embedding_model: str
    embedding_dim: int
    rerank_api_key: str
    rerank_base_url: str
    rerank_model: str
    http_timeout_seconds: float

    @classmethod
    def from_env(cls) -> AIRuntimeConfig:
        mode = os.getenv("MODEL_MODE", "stub").strip().lower() or "stub"
        calibrated = (
            os.getenv("CALIBRATED_AUTO_ENABLED", "false").strip().lower() == "true"
        )
        raw_caps = os.getenv("PM_AI_CAPABILITIES", "extract,match,copilot")
        caps = frozenset(
            item.strip().lower() for item in raw_caps.split(",") if item.strip()
        )
        siliconflow_key = os.getenv("SILICONFLOW_API_KEY", "").strip()
        embed_key = os.getenv("EMBEDDING_API_KEY", "").strip() or siliconflow_key
        embed_base = (
            os.getenv("EMBEDDING_BASE_URL", DEFAULT_SILICONFLOW_BASE_URL)
            .strip()
            .rstrip("/")
        )
        rerank_key = os.getenv("RERANK_API_KEY", "").strip() or embed_key
        rerank_base = (
            os.getenv("RERANK_BASE_URL", embed_base).strip().rstrip("/") or embed_base
        )
        default_dim = 1024 if mode == "real" else 128
        return cls(
            model_mode=mode,
            calibrated_auto_enabled=calibrated,
            capabilities=caps,
            deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", "").strip(),
            deepseek_base_url=(
                os.getenv("DEEPSEEK_BASE_URL", DEFAULT_DEEPSEEK_BASE_URL)
                .strip()
                .rstrip("/")
            ),
            deepseek_model=(
                os.getenv("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL).strip()
                or DEFAULT_DEEPSEEK_MODEL
            ),
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=(
                os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
                or DEFAULT_GEMINI_MODEL
            ),
            ocr_bridge_url=os.getenv("OCR_BRIDGE_URL", "").strip().rstrip("/"),
            ocr_bridge_token=os.getenv("OCR_BRIDGE_TOKEN", "").strip(),
            embedding_api_key=embed_key,
            embedding_base_url=embed_base,
            embedding_model=(
                os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL).strip()
                or DEFAULT_EMBEDDING_MODEL
            ),
            embedding_dim=_positive_int(os.getenv("EMBEDDING_DIM"), default_dim),
            rerank_api_key=rerank_key,
            rerank_base_url=rerank_base,
            rerank_model=(
                os.getenv("RERANK_MODEL", DEFAULT_RERANK_MODEL).strip()
                or DEFAULT_RERANK_MODEL
            ),
            http_timeout_seconds=_positive_float(
                os.getenv("AI_HTTP_TIMEOUT_SECONDS"), 30.0
            ),
        )

    @property
    def is_real(self) -> bool:
        return self.model_mode == "real"

    def missing_requirements(self, stage: str | None = None) -> list[str]:
        issues: list[str] = []
        if self.calibrated_auto_enabled:
            issues.append("CALIBRATED_AUTO_DISABLED_REQUIRED")
        if self.model_mode == "stub":
            return issues
        if self.model_mode != "real":
            issues.append(f"INVALID_MODEL_MODE:{self.model_mode}")
            return issues

        if stage == "gemini":
            return list(dict.fromkeys(issues))

        unknown_caps = sorted(self.capabilities - ALL_CAPABILITIES)
        if unknown_caps:
            issues.append(f"UNKNOWN_CAPABILITIES:{','.join(unknown_caps)}")
        if stage is not None:
            stages = {stage}
        elif self.capabilities:
            stages = set(self.capabilities)
        else:
            issues.append("PM_AI_CAPABILITIES_EMPTY")
            return issues

        if "extract" in stages or "deepseek" in stages:
            if not self.deepseek_api_key:
                issues.append("DEEPSEEK_API_KEY")
            if not _valid_http_url(self.deepseek_base_url):
                issues.append("DEEPSEEK_BASE_URL")
        if "extract" in stages and not _valid_http_url(self.ocr_bridge_url):
            issues.append("OCR_BRIDGE_URL")
        if "match" in stages or "embedding" in stages:
            if not self.embedding_api_key:
                issues.append("EMBEDDING_API_KEY")
            if not _valid_http_url(self.embedding_base_url):
                issues.append("EMBEDDING_BASE_URL")
            if self.embedding_dim <= 0:
                issues.append("EMBEDDING_DIM")
        if "match" in stages or "rerank" in stages:
            if not self.rerank_api_key:
                issues.append("RERANK_API_KEY")
            if not _valid_http_url(self.rerank_base_url):
                issues.append("RERANK_BASE_URL")
        if "copilot" in stages:
            if not self.deepseek_api_key:
                issues.append("DEEPSEEK_API_KEY")
            if not _valid_http_url(self.deepseek_base_url):
                issues.append("DEEPSEEK_BASE_URL")
        return list(dict.fromkeys(issues))
