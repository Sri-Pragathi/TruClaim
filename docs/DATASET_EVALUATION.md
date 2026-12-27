# TruClaim — Public Dataset Evaluation (CMS DE-SynPUF)

## 1. Dataset Overview & Provenance

- **Dataset Name:** CMS 2008–2010 Data Entrepreneurs' Synthetic Public Use File (DE-SynPUF), Sample 1 — Inpatient Claims
- **Official Source:** Centers for Medicare & Medicaid Services (CMS) — `https://www.cms.gov/data-research/statistics-trends-and-reports/medicare-claims-synthetic-public-use-files`
- **Direct Inpatient File URL:** `https://www.cms.gov/research-statistics-data-and-systems/downloadable-public-use-files/synpufs/downloads/de1_0_2008_to_2010_inpatient_claims_sample_1.zip`
- **Acquired Subset (Gitignored in `data/raw/cms_desynpuf/`):**
  - Archive: `de1_0_2008_to_2010_inpatient_claims_sample_1.zip` (`4,162,147` bytes, SHA-256 `ac25124184d22863aff538607097d2d0c880d19f7d58f882f9d31129c492d893`)
  - Extracted CSV: `DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.csv` (`16,689,488` bytes, `66,773` rows, `81` columns)
- **Synthetic Nature:** CMS DE-SynPUF is a publicly released **synthetic** dataset modeled after 5% Medicare claims with statistical perturbation to protect beneficiary privacy. It contains **zero real patient-identifiable information**.

---

## 2. Schema Mapping to TruClaim

| CMS DE-SynPUF Column | TruClaim Target Field | Notes |
| --- | --- | --- |
| `CLM_ID` + `SEGMENT` | `claims.claim_number` (`CMS-<CLM_ID>-<SEGMENT>`) | Preserves source identifier and prevents segment collisions. |
| `DESYNPUF_ID` | `patients.external_patient_ref` (`CMS-PAT-<ID>`) | De-identified synthetic beneficiary reference. |
| `PRVDR_NUM` | `hospitals.hospital_code` (`CMS-HOSP-<NUM>`) | Institutional provider/facility identifier. |
| `AT_PHYSN_NPI` | `healthcare_providers.provider_code` (`CMS-NPI-<NPI>`) | Linked via `claim_provider_links` (`attending`) when present. |
| `CLM_ADMSN_DT` | `claims.admission_date` | Parsed from `YYYYMMDD` to UTC timestamp. |
| `NCH_BENE_DSCHRG_DT` | `claims.discharge_date` | Validated `discharge_date >= admission_date`. |
| `CLM_PMT_AMT` | `claims.total_billed_amount` | Parsed as `Numeric(12, 2)`; non-negative validated. |
| `ICD9_DGNS_CD_1` | `claims.primary_diagnosis_code` | Required primary ICD-9 diagnosis. |
| `ICD9_DGNS_CD_2..10`, `ICD9_PRCDR_CD_1..6` | `secondary_diagnosis_codes_json`, `procedure_codes_json` | Preserved as JSON arrays. |

---

## 3. Suitability Verdict & Documented Limitations

**Verdict:** **Partially Suitable (Adopted for Baseline Inpatient Volume & Schema Validation; Paired with TruClaim Synthetic FWA Generator).**

Key Limitations:
1. **No Confirmed Fraud Labels:** CMS DE-SynPUF **does not** contain ground-truth fraud, waste, or abuse labels. Unusual values in DE-SynPUF must never be interpreted as confirmed fraud.
2. **Legacy ICD-9 Coding & 2008–2010 Dates:** Claims use ICD-9 codes and 2008–2010 service dates.
3. **Missing Commercial/Document Fields:** The inpatient CSV lacks itemized line-item descriptions (only aggregate payment/revenue center fields), hospital names/cities, insurance policy numbers, and scanned claim documents.
4. **Inpatient-Only Selection:** Outpatient, Carrier, and Prescription Drug Event files are excluded to preserve TruClaim's hospitalization-only scope.
