# TruClaim — Data Engineering Pipeline

Implemented in `backend/app/data_engineering/`.

## 1. Eight-Stage Pipeline Architecture

1. **Raw Data Acquisition (`acquire_cms.py`):** Downloads official CMS DE-SynPUF Sample 1 Inpatient Claims ZIP into `data/raw/cms_desynpuf/`, verifies SHA-256, extracts CSV, and writes `MANIFEST.json`.
2. **Source Validation (`validate_cms_source`):** Verifies file existence, non-zero size, and readable CSV header.
3. **Schema Inspection (`validate_cms_source`):** Confirms all required CMS columns (`DESYNPUF_ID`, `CLM_ID`, `SEGMENT`, `CLM_ADMSN_DT`, `NCH_BENE_DSCHRG_DT`, `PRVDR_NUM`, `CLM_PMT_AMT`, `ICD9_DGNS_CD_1`) are present.
4. **Data Cleaning (`clean_and_transform_cms_rows`):** Parses `YYYYMMDD` dates and `Decimal` amounts, rejects inverted dates (`discharge < admission`), negative amounts, missing required fields, and duplicate `(CLM_ID, SEGMENT)` keys—recording every rejection in `DataQualityReport` without silent drops.
5. **Transformation & Normalization:** Normalizes identifiers (`CMS-`, `CMS-PAT-`, `CMS-HOSP-`, `CMS-NPI-`), computes `length_of_stay_days`, and preserves secondary diagnoses and procedure codes.
6. **Mapping to TruClaim Models (`load_cms_records_to_db`):** Maps to `Patient`, `Hospital`, `HealthcareProvider`, `HospitalizationClaim`, `ClaimItem`, `ClaimProviderLink`, and `ClaimStatusHistory` with `is_synthetic=True`.
7. **Validation & Quality Reporting (`verify_database_data_quality`):** Checks post-load required fields, foreign keys, date/amount consistency, duplicates, and `is_synthetic` labeling.
8. **Database Loading:** Idempotent loader skips existing `claim_number` records cleanly.

## 2. Measured Dev Database Load Results (Phase 9)

- **CMS Subset Loaded:** `250` rows inspected, `250` valid, `0` rejections, `250` claims loaded.
- **Synthetic Claims Loaded:** `30` claims generated (`seed=42`).
- **Post-Load Quality Check:** `280` total claims, `0` missing required, `0` invalid dates, `0` negative amounts, `0` orphaned FKs, `0` duplicates, `0` non-synthetic claims (`all_checks_passed: true`).
