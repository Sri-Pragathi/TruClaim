"""Data engineering pipeline, CMS DE-SynPUF parsing, synthetic generator, and quality tests."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from flask import Flask

from app.data_engineering import (
    clean_and_transform_cms_rows,
    generate_synthetic_hospitalization_data,
    load_cms_records_to_db,
    validate_cms_source,
    verify_database_data_quality,
)
from app.models import HospitalizationClaim


def _write_sample_cms_csv(path: Path) -> None:
    header = (
        "DESYNPUF_ID,CLM_ID,SEGMENT,CLM_ADMSN_DT,NCH_BENE_DSCHRG_DT,"
        "PRVDR_NUM,CLM_PMT_AMT,AT_PHYSN_NPI,ICD9_DGNS_CD_1,ICD9_DGNS_CD_2,ICD9_PRCDR_CD_1\n"
    )
    rows = [
        # Valid row
        "PAT001,10001,1,20100312,20100315,2600GD,4200.50,3139083564,4580,4019,3893\n",
        # Duplicate (CLM_ID, SEGMENT)
        "PAT001,10001,1,20100312,20100315,2600GD,4200.50,3139083564,4580,,\n",
        # Invalid inverted dates
        "PAT002,10002,1,20100320,20100310,2600GD,1500.00,3139083564,4580,,\n",
        # Negative amount
        "PAT003,10003,1,20100401,20100403,2600GD,-500.00,3139083564,4580,,\n",
        # Missing required diagnosis
        "PAT004,10004,1,20100401,20100403,2600GD,1200.00,3139083564,,,\n",
    ]
    path.write_text(header + "".join(rows), encoding="utf-8")


def test_cms_schema_validation_cleaning_and_loading(
    app: Flask, tmp_path: Path
) -> None:
    bad_csv = tmp_path / "bad_schema.csv"
    bad_csv.write_text("COL_A,COL_B\n1,2\n", encoding="utf-8")
    missing = validate_cms_source(bad_csv)
    assert "DESYNPUF_ID" in missing
    with pytest.raises(ValueError, match="missing required columns"):
        clean_and_transform_cms_rows(bad_csv)

    sample_csv = tmp_path / "cms_sample.csv"
    _write_sample_cms_csv(sample_csv)

    records, report = clean_and_transform_cms_rows(sample_csv)
    assert report.total_rows_inspected == 5
    assert report.valid_rows == 1
    assert report.duplicate_rows == 1
    assert report.invalid_date_rows == 1
    assert report.invalid_amount_rows == 1
    assert report.missing_required_rows == 1
    assert len(report.rejection_samples) == 4

    assert records[0]["claim_number"] == "CMS-10001-1"
    assert records[0]["total_billed_amount"] == Decimal("4200.50")
    assert records[0]["length_of_stay_days"] == 3

    with app.app_context():
        load_cms_records_to_db(records, report)
        assert report.loaded_claims == 1

        # Re-loading same records is idempotent
        load_cms_records_to_db(records, report)
        assert report.skipped_existing_claims == 1

        saved = HospitalizationClaim.query.filter_by(claim_number="CMS-10001-1").first()
        assert saved is not None
        assert saved.is_synthetic is True

        quality = verify_database_data_quality()
        assert quality["all_checks_passed"] is True


def test_synthetic_generator_reproducibility_and_integrity(app: Flask) -> None:
    dry1 = generate_synthetic_hospitalization_data(seed=99, claim_count=10, load_to_db=False)
    dry2 = generate_synthetic_hospitalization_data(seed=99, claim_count=10, load_to_db=False)
    assert dry1["scenario_manifest"] == dry2["scenario_manifest"]
    assert all(
        item["is_confirmed_real_fraud"] is False
        for item in dry1["scenario_manifest"]
    )

    with app.app_context():
        res = generate_synthetic_hospitalization_data(seed=77, claim_count=15, load_to_db=True)
        assert res["claims_generated"] == 15
        assert HospitalizationClaim.query.filter_by(is_synthetic=True).count() == 15

        quality = verify_database_data_quality()
        assert quality["total_claims"] == 15
        assert quality["non_synthetic_claims"] == 0
        assert quality["all_checks_passed"] is True
