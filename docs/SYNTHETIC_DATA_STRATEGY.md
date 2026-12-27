# TruClaim — Synthetic Data Strategy

Implemented in `backend/app/data_engineering/synthetic_generator.py`.

## 1. Purpose

Because CMS DE-SynPUF lacks confirmed FWA labels, itemized hospital line-item breakdowns, and network-fraud patterns, TruClaim pairs it with a deterministic, seeded synthetic hospitalization claims generator (`generate_synthetic_hospitalization_data(seed=..., claim_count=...)`).

## 2. Generated Entities & Scenarios

- **Entities:** Synthetic `Patient`, `Hospital`, `HealthcareProvider`, `InsurancePolicy`, `HospitalizationClaim` (`is_synthetic=True`), `ClaimItem`, `ClaimProviderLink`, and `ClaimStatusHistory`.
- **Scenarios:**
  - `normal` (intended tier: `Low`) — Baseline inpatient stay and charges.
  - `duplicate_billing` (intended tier: `High`) — Repeated identical procedure line items.
  - `unusual_amount` (intended tier: `Critical`) — Elevated daily room charges and extended LOS.
  - `provider_anomaly` (intended tier: `High`) — Unbundled surgical component line items.
  - `network_cluster` (intended tier: `Medium`) — Multiple synthetic patients sharing `shared_contact_hash`.

## 3. Governance & Separation Rules

- **Zero Real PII:** All identifiers use `SYN-` prefixes and synthetic hashes.
- **Metadata Separation:** Scenario labels are returned in a separate `scenario_manifest` (`is_confirmed_real_fraud: false`) and are **never** written into ordinary claim fields or treated as real-world confirmed fraud.
