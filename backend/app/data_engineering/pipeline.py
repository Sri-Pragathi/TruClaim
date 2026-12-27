"""8-stage CMS DE-SynPUF inpatient claims data engineering pipeline."""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
from typing import Any

from app.extensions import db
from app.models import (
    ClaimItem,
    ClaimProviderLink,
    ClaimStatusHistory,
    HealthcareProvider,
    Hospital,
    HospitalizationClaim,
    Patient,
)

REQUIRED_CMS_COLUMNS = (
    "DESYNPUF_ID",
    "CLM_ID",
    "SEGMENT",
    "CLM_ADMSN_DT",
    "NCH_BENE_DSCHRG_DT",
    "PRVDR_NUM",
    "CLM_PMT_AMT",
    "ICD9_DGNS_CD_1",
)


@dataclass
class DataQualityReport:
    """Measured quality metrics from running the CMS DE-SynPUF pipeline."""

    source_file: str
    total_rows_inspected: int = 0
    valid_rows: int = 0
    duplicate_rows: int = 0
    invalid_date_rows: int = 0
    invalid_amount_rows: int = 0
    missing_required_rows: int = 0
    loaded_claims: int = 0
    skipped_existing_claims: int = 0
    schema_missing_columns: list[str] = field(default_factory=list)
    rejection_samples: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_file": self.source_file,
            "total_rows_inspected": self.total_rows_inspected,
            "valid_rows": self.valid_rows,
            "duplicate_rows": self.duplicate_rows,
            "invalid_date_rows": self.invalid_date_rows,
            "invalid_amount_rows": self.invalid_amount_rows,
            "missing_required_rows": self.missing_required_rows,
            "loaded_claims": self.loaded_claims,
            "skipped_existing_claims": self.skipped_existing_claims,
            "schema_missing_columns": self.schema_missing_columns,
            "rejection_samples": self.rejection_samples,
        }


def validate_cms_source(csv_path: Path) -> list[str]:
    """Stage 2 & 3: Validate source file existence and inspect required CMS columns."""
    if not csv_path.exists() or not csv_path.is_file():
        raise FileNotFoundError(f"CMS source CSV not found: {csv_path}")
    if csv_path.stat().st_size == 0:
        raise ValueError(f"CMS source CSV is empty: {csv_path}")

    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if not header:
            raise ValueError("CMS source CSV has no header row.")
        missing = [col for col in REQUIRED_CMS_COLUMNS if col not in header]
        return missing


def _parse_cms_date(raw: str | None) -> datetime | None:
    if not raw or not raw.strip():
        return None
    val = raw.strip()
    if len(val) != 8 or not val.isdigit():
        return None
    try:
        return datetime.strptime(val, "%Y%m%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _parse_cms_decimal(raw: str | None) -> Decimal | None:
    if raw is None or not raw.strip():
        return None
    try:
        dec = Decimal(raw.strip())
    except (InvalidOperation, ValueError):
        return None
    if dec < 0:
        return None
    return dec.quantize(Decimal("0.01"))


def clean_and_transform_cms_rows(
    csv_path: Path,
    *,
    limit: int | None = None,
) -> tuple[list[dict[str, Any]], DataQualityReport]:
    """
    Stages 4 & 5: Clean, validate, deduplicate, and normalize CMS DE-SynPUF
    inpatient rows without silently discarding malformed records.
    """
    missing_cols = validate_cms_source(csv_path)
    report = DataQualityReport(
        source_file=csv_path.name,
        schema_missing_columns=missing_cols,
    )
    if missing_cols:
        raise ValueError(
            f"CMS CSV missing required columns: {', '.join(missing_cols)}"
        )

    seen_claim_keys: set[tuple[str, str]] = set()
    transformed: list[dict[str, Any]] = []

    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for idx, row in enumerate(reader, start=1):
            if limit is not None and idx > limit:
                break
            report.total_rows_inspected += 1

            desynpuf_id = (row.get("DESYNPUF_ID") or "").strip()
            clm_id = (row.get("CLM_ID") or "").strip()
            segment = (row.get("SEGMENT") or "1").strip()
            prvdr_num = (row.get("PRVDR_NUM") or "").strip()
            primary_dx = (row.get("ICD9_DGNS_CD_1") or "").strip()

            if not desynpuf_id or not clm_id or not prvdr_num or not primary_dx:
                report.missing_required_rows += 1
                if len(report.rejection_samples) < 10:
                    report.rejection_samples.append(
                        {"row": idx, "reason": "missing_required_field", "clm_id": clm_id}
                    )
                continue

            dedup_key = (clm_id, segment)
            if dedup_key in seen_claim_keys:
                report.duplicate_rows += 1
                if len(report.rejection_samples) < 10:
                    report.rejection_samples.append(
                        {"row": idx, "reason": "duplicate_source_claim", "clm_id": clm_id}
                    )
                continue
            seen_claim_keys.add(dedup_key)

            adm_dt = _parse_cms_date(row.get("CLM_ADMSN_DT"))
            dis_dt = _parse_cms_date(row.get("NCH_BENE_DSCHRG_DT"))
            if adm_dt is None or dis_dt is None or dis_dt < adm_dt:
                report.invalid_date_rows += 1
                if len(report.rejection_samples) < 10:
                    report.rejection_samples.append(
                        {"row": idx, "reason": "invalid_or_inverted_dates", "clm_id": clm_id}
                    )
                continue

            pmt_amt = _parse_cms_decimal(row.get("CLM_PMT_AMT"))
            if pmt_amt is None:
                report.invalid_amount_rows += 1
                if len(report.rejection_samples) < 10:
                    report.rejection_samples.append(
                        {"row": idx, "reason": "invalid_or_negative_amount", "clm_id": clm_id}
                    )
                continue

            los_days = (dis_dt.date() - adm_dt.date()).days
            secondary_dx = [
                (row.get(f"ICD9_DGNS_CD_{i}") or "").strip()
                for i in range(2, 11)
                if (row.get(f"ICD9_DGNS_CD_{i}") or "").strip()
            ]
            procedures = [
                (row.get(f"ICD9_PRCDR_CD_{i}") or "").strip()
                for i in range(1, 7)
                if (row.get(f"ICD9_PRCDR_CD_{i}") or "").strip()
            ]
            attending_npi = (row.get("AT_PHYSN_NPI") or "").strip() or None

            transformed.append(
                {
                    "claim_number": f"CMS-{clm_id}-{segment}",
                    "external_patient_ref": f"CMS-PAT-{desynpuf_id}",
                    "hospital_code": f"CMS-HOSP-{prvdr_num}",
                    "attending_provider_code": (
                        f"CMS-NPI-{attending_npi}" if attending_npi else None
                    ),
                    "admission_date": adm_dt,
                    "discharge_date": dis_dt,
                    "length_of_stay_days": los_days,
                    "primary_diagnosis_code": primary_dx,
                    "secondary_diagnosis_codes": secondary_dx,
                    "procedure_codes": procedures,
                    "total_billed_amount": pmt_amt,
                }
            )
            report.valid_rows += 1

    return transformed, report


def load_cms_records_to_db(
    records: list[dict[str, Any]],
    report: DataQualityReport,
) -> DataQualityReport:
    """Stages 6, 7 & 8: Map normalized CMS inpatient records to TruClaim DB models."""
    patient_cache: dict[str, Patient] = {}
    hospital_cache: dict[str, Hospital] = {}
    provider_cache: dict[str, HealthcareProvider] = {}

    for rec in records:
        if HospitalizationClaim.query.filter_by(claim_number=rec["claim_number"]).first():
            report.skipped_existing_claims += 1
            continue

        pat_ref = rec["external_patient_ref"]
        patient = patient_cache.get(pat_ref) or Patient.query.filter_by(
            external_patient_ref=pat_ref
        ).first()
        if patient is None:
            patient = Patient(
                external_patient_ref=pat_ref,
                age_band="cms_unknown",
                gender="unknown",
                region="cms_public",
            )
            db.session.add(patient)
            db.session.flush()
        patient_cache[pat_ref] = patient

        hosp_code = rec["hospital_code"]
        hospital = hospital_cache.get(hosp_code) or Hospital.query.filter_by(
            hospital_code=hosp_code
        ).first()
        if hospital is None:
            hospital = Hospital(
                hospital_code=hosp_code,
                name=f"CMS Synthetic Facility {hosp_code}",
                facility_type="inpatient_acute",
                city="Unspecified",
                region="cms_public",
            )
            db.session.add(hospital)
            db.session.flush()
        hospital_cache[hosp_code] = hospital

        claim = HospitalizationClaim(
            claim_number=rec["claim_number"],
            patient_id=patient.id,
            hospital_id=hospital.id,
            admission_date=rec["admission_date"],
            discharge_date=rec["discharge_date"],
            length_of_stay_days=rec["length_of_stay_days"],
            admission_type="inpatient",
            primary_diagnosis_code=rec["primary_diagnosis_code"],
            secondary_diagnosis_codes_json=(
                json.dumps(rec["secondary_diagnosis_codes"])
                if rec["secondary_diagnosis_codes"]
                else None
            ),
            procedure_codes_json=(
                json.dumps(rec["procedure_codes"]) if rec["procedure_codes"] else None
            ),
            total_billed_amount=rec["total_billed_amount"],
            status="submitted",
            is_synthetic=True,
        )
        db.session.add(claim)
        db.session.flush()

        db.session.add(
            ClaimItem(
                claim_id=claim.id,
                item_code="CMS-INP-PMT",
                category="inpatient_reimbursement",
                description="CMS DE-SynPUF Inpatient Claim Payment Amount",
                quantity=1,
                unit_price=rec["total_billed_amount"],
                total_price=rec["total_billed_amount"],
            )
        )
        db.session.add(
            ClaimStatusHistory(
                claim_id=claim.id,
                previous_status=None,
                new_status="submitted",
                reason="Ingested from CMS DE-SynPUF Sample 1 Inpatient Claims",
            )
        )

        prov_code = rec.get("attending_provider_code")
        if prov_code:
            provider = provider_cache.get(prov_code) or HealthcareProvider.query.filter_by(
                provider_code=prov_code
            ).first()
            if provider is None:
                provider = HealthcareProvider(
                    provider_code=prov_code,
                    full_name=f"CMS Provider {prov_code}",
                    specialty="Inpatient Medicine",
                    hospital_id=hospital.id,
                )
                db.session.add(provider)
                db.session.flush()
            provider_cache[prov_code] = provider
            db.session.add(
                ClaimProviderLink(
                    claim_id=claim.id,
                    provider_id=provider.id,
                    provider_role="attending",
                )
            )

        report.loaded_claims += 1

    db.session.commit()
    return report
