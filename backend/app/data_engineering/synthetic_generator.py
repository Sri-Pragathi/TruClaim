"""Reproducible synthetic hospitalization claims generator for TruClaim."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
import random
from typing import Any

from app.extensions import db
from app.models import (
    ClaimItem,
    ClaimProviderLink,
    ClaimStatusHistory,
    HealthcareProvider,
    Hospital,
    HospitalizationClaim,
    InsurancePolicy,
    Patient,
)

AGE_BANDS = ("18-34", "35-44", "45-54", "55-64", "65+")
GENDERS = ("female", "male")
REGIONS = ("north", "south", "east", "west")
DIAGNOSIS_CODES = ("I21.9", "J18.9", "K35.80", "N17.9", "E11.65", "S72.001A")
PROCEDURE_CODES = ("02100Z9", "0DTJ0ZZ", "5A1935Z", "0SR9019", "3E033TZ")

SCENARIO_RISK_TIERS = (
    ("normal", "Low"),
    ("duplicate_billing", "High"),
    ("unusual_amount", "Critical"),
    ("provider_anomaly", "High"),
    ("network_cluster", "Medium"),
)


def generate_synthetic_hospitalization_data(
    *,
    seed: int = 42,
    claim_count: int = 30,
    load_to_db: bool = True,
) -> dict[str, Any]:
    """
    Generate deterministic synthetic hospitalization entities and claims.
    Scenario metadata is returned separately from ordinary claim records and is
    never labelled as confirmed real-world fraud.
    """
    rng = random.Random(seed)
    base_dt = datetime(2026, 9, 1, 8, 0, tzinfo=timezone.utc)

    hospitals: list[Hospital] = []
    for i in range(1, 5):
        code = f"SYN-HOSP-{seed}-{i:03d}"
        hosp = Hospital.query.filter_by(hospital_code=code).first() if load_to_db else None
        if hosp is None:
            hosp = Hospital(
                hospital_code=code,
                name=f"Synthetic Regional Medical Center {i}",
                facility_type="acute_care",
                city=f"City-{i}",
                region=REGIONS[i % len(REGIONS)],
                bed_capacity=150 + i * 50,
            )
            if load_to_db:
                db.session.add(hosp)
        hospitals.append(hosp)

    if load_to_db:
        db.session.flush()

    providers: list[HealthcareProvider] = []
    for i in range(1, 7):
        code = f"SYN-PROV-{seed}-{i:03d}"
        prov = (
            HealthcareProvider.query.filter_by(provider_code=code).first()
            if load_to_db
            else None
        )
        if prov is None:
            hosp = hospitals[i % len(hospitals)]
            prov = HealthcareProvider(
                provider_code=code,
                full_name=f"Dr. Synthetic Provider {i}",
                specialty="Cardiology" if i % 2 == 0 else "Internal Medicine",
                hospital_id=hosp.id if load_to_db else None,
                risk_tier="Low",
            )
            if load_to_db:
                db.session.add(prov)
        providers.append(prov)

    patients: list[Patient] = []
    policies: list[InsurancePolicy] = []
    shared_hash = f"syn-shared-contact-{seed}"
    for i in range(1, 13):
        ref = f"SYN-PAT-{seed}-{i:04d}"
        pat = Patient.query.filter_by(external_patient_ref=ref).first() if load_to_db else None
        if pat is None:
            pat = Patient(
                external_patient_ref=ref,
                age_band=rng.choice(AGE_BANDS),
                gender=rng.choice(GENDERS),
                region=REGIONS[i % len(REGIONS)],
                shared_contact_hash=shared_hash if i <= 3 else f"syn-contact-{seed}-{i}",
            )
            if load_to_db:
                db.session.add(pat)
                db.session.flush()
            pol = InsurancePolicy(
                policy_number=f"SYN-POL-{seed}-{i:04d}",
                patient_id=pat.id if load_to_db else i,
                insurer_name="TruShield Synthetic Plan",
                plan_type="Inpatient Comprehensive",
                coverage_limit=Decimal("500000.00"),
                deductible_amount=Decimal("1500.00"),
                effective_from=date(2026, 1, 1),
                effective_to=date(2026, 12, 31),
            )
            if load_to_db:
                db.session.add(pol)
            policies.append(pol)
        patients.append(pat)

    if load_to_db:
        db.session.flush()

    scenario_manifest: list[dict[str, Any]] = []
    created_claims = 0

    for idx in range(1, claim_count + 1):
        claim_num = f"SYN-CLM-{seed}-{idx:05d}"
        if load_to_db and HospitalizationClaim.query.filter_by(claim_number=claim_num).first():
            continue

        scenario, expected_tier = SCENARIO_RISK_TIERS[(idx - 1) % len(SCENARIO_RISK_TIERS)]
        pat_idx = (idx - 1) % len(patients)
        if scenario == "network_cluster":
            pat_idx = (idx - 1) % 3  # Patients sharing contact hash

        patient = patients[pat_idx]
        hospital = hospitals[(idx - 1) % len(hospitals)]
        provider = providers[(idx - 1) % len(providers)]
        policy = policies[pat_idx] if pat_idx < len(policies) else None

        adm_dt = base_dt + timedelta(days=rng.randint(0, 45))
        los = rng.randint(1, 6) if scenario != "unusual_amount" else rng.randint(10, 18)
        dis_dt = adm_dt + timedelta(days=los)

        unit_room = Decimal("4500.00") if scenario != "unusual_amount" else Decimal("18500.00")
        items_spec: list[tuple[str, str, str, int, Decimal]] = [
            ("ROOM-IP", "room_and_board", "Inpatient Ward Stay", los, unit_room),
            ("LAB-CMP", "laboratory", "Comprehensive Metabolic Panel", 1, Decimal("1200.00")),
        ]
        if scenario == "duplicate_billing":
            items_spec.append(
                ("PROC-DUP", "procedure", "Repeated Surgical Monitoring", 2, Decimal("9500.00"))
            )
            items_spec.append(
                ("PROC-DUP", "procedure", "Repeated Surgical Monitoring", 2, Decimal("9500.00"))
            )
        elif scenario == "provider_anomaly":
            items_spec.append(
                ("UNBND-01", "surgery", "Unbundled Surgical Component A", 1, Decimal("22000.00"))
            )
            items_spec.append(
                ("UNBND-02", "surgery", "Unbundled Surgical Component B", 1, Decimal("19500.00"))
            )

        total_billed = sum((qty * price for _, _, _, qty, price in items_spec), Decimal("0.00")).quantize(
            Decimal("0.01")
        )

        if load_to_db:
            claim = HospitalizationClaim(
                claim_number=claim_num,
                patient_id=patient.id,
                hospital_id=hospital.id,
                policy_id=policy.id if policy else None,
                admission_date=adm_dt,
                discharge_date=dis_dt,
                length_of_stay_days=los,
                admission_type="emergency" if idx % 2 == 0 else "elective",
                primary_diagnosis_code=DIAGNOSIS_CODES[idx % len(DIAGNOSIS_CODES)],
                procedure_codes_json=json.dumps([PROCEDURE_CODES[idx % len(PROCEDURE_CODES)]]),
                total_billed_amount=total_billed,
                status="submitted",
                is_synthetic=True,
            )
            db.session.add(claim)
            db.session.flush()

            for code, cat, desc, qty, price in items_spec:
                db.session.add(
                    ClaimItem(
                        claim_id=claim.id,
                        item_code=code,
                        category=cat,
                        description=desc,
                        quantity=qty,
                        unit_price=price,
                        total_price=(qty * price).quantize(Decimal("0.01")),
                    )
                )

            db.session.add(
                ClaimProviderLink(
                    claim_id=claim.id,
                    provider_id=provider.id,
                    provider_role="attending",
                )
            )
            db.session.add(
                ClaimStatusHistory(
                    claim_id=claim.id,
                    previous_status=None,
                    new_status="submitted",
                    reason="Synthetic hospitalization claim generated for Phase 9",
                )
            )

        scenario_manifest.append(
            {
                "claim_number": claim_num,
                "synthetic_scenario": scenario,
                "intended_risk_tier": expected_tier,
                "is_confirmed_real_fraud": False,
                "total_billed_amount": str(total_billed),
            }
        )
        created_claims += 1

    if load_to_db:
        db.session.commit()

    return {
        "seed": seed,
        "claims_generated": created_claims,
        "scenario_manifest": scenario_manifest,
    }
