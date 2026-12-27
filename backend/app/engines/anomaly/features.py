"""Modular, PII-free feature engineering pipeline for hospitalization claims."""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any

import numpy as np
import pandas as pd

from app.extensions import db
from app.models import ClaimProviderLink, HospitalizationClaim

FEATURE_SCHEMA_VERSION = "1.0.0"

FEATURE_COLUMNS: tuple[str, ...] = (
    "total_billed_amount",
    "length_of_stay_days",
    "billed_per_day",
    "claim_item_count",
    "item_total_mean",
    "item_total_std",
    "item_total_max",
    "surgical_item_count",
    "secondary_diagnosis_count",
    "procedure_count",
    "provider_claims_30d",
    "patient_admissions_30d",
)

FEATURE_DESCRIPTIONS: dict[str, str] = {
    "total_billed_amount": "Total billed hospitalization amount (USD).",
    "length_of_stay_days": "Inpatient length of stay in days.",
    "billed_per_day": "Total billed amount divided by max(1, length_of_stay_days).",
    "claim_item_count": "Number of itemized billing lines attached to the claim.",
    "item_total_mean": "Mean dollar total across itemized lines (0 when unitemized).",
    "item_total_std": "Standard deviation of itemized line totals.",
    "item_total_max": "Maximum single itemized line total.",
    "surgical_item_count": "Count of itemized surgical service lines.",
    "secondary_diagnosis_count": "Count of recorded secondary diagnosis codes.",
    "procedure_count": "Count of recorded inpatient procedure codes.",
    "provider_claims_30d": "30-day claim volume for the highest-volume linked provider.",
    "patient_admissions_30d": "Number of inpatient admissions for the patient within 30 days.",
}


def _safe_json_len(raw_json: str | None) -> int:
    if not raw_json:
        return 0
    try:
        parsed = json.loads(raw_json)
        return len(parsed) if isinstance(parsed, list) else 0
    except json.JSONDecodeError:
        return 0


def extract_claim_feature_dict(claim: HospitalizationClaim) -> dict[str, float]:
    """
    Extract a strictly PII-free, leakage-free numerical feature dictionary
    for a single hospitalization claim.
    """
    billed = max(0.0, float(claim.total_billed_amount or 0.0))
    los = max(0, int(claim.length_of_stay_days or 0))
    billed_per_day = billed / max(1, los)

    items = list(claim.items or [])
    item_totals = [max(0.0, float(i.total_price or 0.0)) for i in items]
    item_count = float(len(item_totals))
    item_mean = float(np.mean(item_totals)) if item_totals else 0.0
    item_std = float(np.std(item_totals)) if len(item_totals) > 1 else 0.0
    item_max = float(np.max(item_totals)) if item_totals else 0.0
    surgical_count = float(
        sum(1 for i in items if (i.category or "").strip().lower() == "surgery")
    )

    sec_dx_count = float(_safe_json_len(claim.secondary_diagnosis_codes_json))
    proc_count = float(_safe_json_len(claim.procedure_codes_json))

    window_start = claim.admission_date - timedelta(days=30)
    admissions_30d = float(
        HospitalizationClaim.query.filter(
            HospitalizationClaim.patient_id == claim.patient_id,
            HospitalizationClaim.admission_date >= window_start,
            HospitalizationClaim.admission_date <= claim.admission_date,
        ).count()
    )

    provider_ids = [link.provider_id for link in (claim.provider_links or [])]
    max_prov_30d = 0
    for pid in provider_ids:
        cnt = (
            db.session.query(HospitalizationClaim.id)
            .join(ClaimProviderLink, ClaimProviderLink.claim_id == HospitalizationClaim.id)
            .filter(
                ClaimProviderLink.provider_id == pid,
                HospitalizationClaim.admission_date >= window_start,
                HospitalizationClaim.admission_date <= claim.admission_date,
            )
            .count()
        )
        max_prov_30d = max(max_prov_30d, cnt)

    return {
        "total_billed_amount": round(billed, 4),
        "length_of_stay_days": float(los),
        "billed_per_day": round(billed_per_day, 4),
        "claim_item_count": item_count,
        "item_total_mean": round(item_mean, 4),
        "item_total_std": round(item_std, 4),
        "item_total_max": round(item_max, 4),
        "surgical_item_count": surgical_count,
        "secondary_diagnosis_count": sec_dx_count,
        "procedure_count": proc_count,
        "provider_claims_30d": float(max_prov_30d),
        "patient_admissions_30d": max(1.0, admissions_30d),
    }


def build_feature_dataframe(claims: list[HospitalizationClaim]) -> pd.DataFrame:
    """Build an ordered Pandas DataFrame matching FEATURE_COLUMNS."""
    rows = [extract_claim_feature_dict(c) for c in claims]
    if not rows:
        return pd.DataFrame(columns=list(FEATURE_COLUMNS), dtype=float)
    df = pd.DataFrame(rows, columns=list(FEATURE_COLUMNS))
    return df.fillna(0.0).astype(float)
