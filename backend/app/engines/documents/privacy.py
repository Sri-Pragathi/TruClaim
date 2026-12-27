"""Healthcare PII detection, redaction, and external-AI privacy gate."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
import re

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}(?!\d)"
)
_ADDRESS_RE = re.compile(
    r"\b\d{1,5}\s+[A-Za-z0-9.\s]{2,40}\s(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct)\b\.?",
    re.IGNORECASE,
)
_LABELED_NAME_RE = re.compile(
    r"(?i)\b(Patient\s+Name|Member\s+Name|Full\s+Name)\s*:\s*([^\n,;]+)"
)
_LABELED_DOB_RE = re.compile(
    r"(?i)\b(DOB|Date\s+of\s+Birth|Birth\s+Date)\s*:\s*([0-9]{1,4}[-/][0-9]{1,2}[-/][0-9]{1,4})"
)
_LABELED_MRN_RE = re.compile(
    r"(?i)\b(MRN|Medical\s+Record\s+Number)\s*:\s*([A-Za-z0-9-]+)"
)


@dataclass(frozen=True)
class PrivacyGateConfig:
    """Configurable privacy gate governing external Gemini calls."""

    allow_external_ai: bool = True
    require_redaction: bool = True
    block_if_unredacted_pii_remains: bool = True

    @classmethod
    def from_env(cls) -> "PrivacyGateConfig":
        allow_ext = os.getenv("GEMINI_PRIVACY_ALLOW_EXTERNAL", "true").lower() == "true"
        req_red = os.getenv("GEMINI_PRIVACY_REQUIRE_REDACTION", "true").lower() == "true"
        return cls(
            allow_external_ai=allow_ext,
            require_redaction=req_red,
            block_if_unredacted_pii_remains=True,
        )


@dataclass(frozen=True)
class SanitizedTextResult:
    sanitized_text: str
    redaction_count: int
    redaction_summary: dict[str, int] = field(default_factory=dict)
    gate_passed: bool = True
    blocked_reason: str | None = None


def sanitize_text_for_external_ai(
    text: str,
    *,
    config: PrivacyGateConfig | None = None,
) -> SanitizedTextResult:
    """
    Detect and redact PII locally before any external Gemini API request.
    Blocks external transmission if the privacy gate fails.
    """
    cfg = config or PrivacyGateConfig.from_env()
    if not cfg.allow_external_ai:
        return SanitizedTextResult(
            sanitized_text="",
            redaction_count=0,
            redaction_summary={},
            gate_passed=False,
            blocked_reason="External AI processing is disabled by privacy gate configuration.",
        )

    if not text or not text.strip():
        return SanitizedTextResult(
            sanitized_text="",
            redaction_count=0,
            redaction_summary={},
            gate_passed=False,
            blocked_reason="No OCR text available to sanitize.",
        )

    if not cfg.require_redaction:
        return SanitizedTextResult(
            sanitized_text=text,
            redaction_count=0,
            redaction_summary={},
            gate_passed=True,
        )

    counts: dict[str, int] = {}
    sanitized = text

    sanitized, n_ssn = _SSN_RE.subn("[REDACTED_SSN]", sanitized)
    if n_ssn:
        counts["ssn"] = n_ssn

    sanitized, n_email = _EMAIL_RE.subn("[REDACTED_EMAIL]", sanitized)
    if n_email:
        counts["email"] = n_email

    sanitized, n_phone = _PHONE_RE.subn("[REDACTED_PHONE]", sanitized)
    if n_phone:
        counts["phone"] = n_phone

    sanitized, n_addr = _ADDRESS_RE.subn("[REDACTED_ADDRESS]", sanitized)
    if n_addr:
        counts["address"] = n_addr

    sanitized, n_name = _LABELED_NAME_RE.subn(r"\1: [REDACTED_NAME]", sanitized)
    if n_name:
        counts["labeled_name"] = n_name

    sanitized, n_dob = _LABELED_DOB_RE.subn(r"\1: [REDACTED_DOB]", sanitized)
    if n_dob:
        counts["dob"] = n_dob

    sanitized, n_mrn = _LABELED_MRN_RE.subn(r"\1: [REDACTED_MRN]", sanitized)
    if n_mrn:
        counts["mrn"] = n_mrn

    if cfg.block_if_unredacted_pii_remains:
        if _SSN_RE.search(sanitized) or _EMAIL_RE.search(sanitized):
            return SanitizedTextResult(
                sanitized_text="",
                redaction_count=sum(counts.values()),
                redaction_summary=counts,
                gate_passed=False,
                blocked_reason="Privacy gate blocked external request: unredacted PII pattern detected.",
            )

    return SanitizedTextResult(
        sanitized_text=sanitized,
        redaction_count=sum(counts.values()),
        redaction_summary=counts,
        gate_passed=True,
    )
