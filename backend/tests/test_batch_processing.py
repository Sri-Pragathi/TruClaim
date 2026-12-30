"""Tests for P2 idempotent operator batch intelligence processing workflow."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.extensions import db
from app.models import (
    ClaimItem,
    ClaimProviderLink,
    HealthcareProvider,
    Hospital,
    HospitalizationClaim,
    InsurancePolicy,
    Patient,
    User,
)


def _seed_batch_env(app: Flask, tmp_path) -> dict[str, object]:
    app.config["ML_MODELS_DIR"] = str(tmp_path)
    with app.app_context():
        admin = User(
            full_name="Admin Batch",
            email="admin-b2@truclaim.test",
            password_hash=hash_password("StrongPass123!"),
            role="admin",
            is_active=True,
        )
        inv = User(
            full_name="Inv Batch",
            email="inv-b2@truclaim.test",
            password_hash=hash_password("StrongPass123!"),
            role="investigator",
            is_active=True,
        )
        db.session.add_all([admin, inv])
        db.session.flush()

        p = Patient(external_patient_ref="PAT-B2", age_band="55-64", gender="M", region="West")
        h = Hospital(hospital_code="HOSP-B2", name="Batch General", facility_type="acute_care", city="LA", region="West")
        db.session.add_all([p, h])
        db.session.flush()

        prov = HealthcareProvider(provider_code="PROV-B2", full_name="Dr. Batch", specialty="Cardiology", hospital_id=h.id)
        pol = InsurancePolicy(
            policy_number="POL-B2",
            patient_id=p.id,
            insurer_name="TruHealth",
            plan_type="Gold",
            coverage_limit=Decimal("250000.00"),
            deductible_amount=Decimal("500.00"),
            effective_from=date(2025, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        db.session.add_all([prov, pol])
        db.session.flush()

        claims_to_add = [
            HospitalizationClaim(
                claim_number=f"CMS-B2-{idx:03d}" if idx < 10 else f"SYN-CLM-B2-{idx:03d}",
                patient_id=p.id,
                hospital_id=h.id,
                policy_id=pol.id,
                admission_date=datetime(2026, 1, 1 + idx, tzinfo=timezone.utc),
                discharge_date=datetime(2026, 1, 4 + idx, tzinfo=timezone.utc),
                length_of_stay_days=3 + (idx % 4),
                primary_diagnosis_code="I21.9" if idx % 2 == 0 else "J18.9",
                total_billed_amount=Decimal(str(15000 + idx * 3000)),
                status="submitted",
            )
            for idx in range(12)
        ]
        db.session.add_all(claims_to_add)
        db.session.flush()

        for c in claims_to_add:
            db.session.add(
                ClaimItem(
                    claim_id=c.id,
                    item_code="PROC-1",
                    description="Care",
                    category="procedure",
                    quantity=1,
                    unit_price=c.total_billed_amount,
                    total_price=c.total_billed_amount,
                )
            )
            db.session.add(
                ClaimProviderLink(claim_id=c.id, provider_id=prov.id, provider_role="attending")
            )
        db.session.commit()

        admin_tok, _ = create_access_token(admin)
        inv_tok, _ = create_access_token(inv)
        return {"admin_token": admin_tok, "inv_token": inv_tok}


def test_batch_readiness_rbac_and_idempotency(
    app: Flask, client: FlaskClient, tmp_path
) -> None:
    ctx = _seed_batch_env(app, tmp_path)
    admin_h = {"Authorization": f"Bearer {ctx['admin_token']}"}
    inv_h = {"Authorization": f"Bearer {ctx['inv_token']}"}

    # Investigator blocked
    assert client.get("/api/v1/admin/intelligence/readiness", headers=inv_h).status_code == 403
    assert client.post("/api/v1/admin/intelligence/process-batch", headers=inv_h, json={}).status_code == 403

    # Readiness distinguishes CMS vs Synthetic
    r_res = client.get("/api/v1/admin/intelligence/readiness", headers=admin_h)
    assert r_res.status_code == 200
    r_data = r_res.get_json()
    assert r_data["total_claims"] == 12
    assert r_data["cms_claims"] == 10
    assert r_data["synthetic_scenario_claims"] == 2

    # First batch run processes all 12 claims
    b1 = client.post("/api/v1/admin/intelligence/process-batch", headers=admin_h, json={})
    assert b1.status_code == 200
    d1 = b1.get_json()
    assert d1["rules"]["evaluated"] == 12
    assert d1["ml_anomaly"]["scored"] == 12
    assert d1["unified_intelligence"]["created"] == 12

    # Second run is idempotent (skips already-evaluated records)
    b2 = client.post("/api/v1/admin/intelligence/process-batch", headers=admin_h, json={})
    assert b2.status_code == 200
    d2 = b2.get_json()
    assert d2["rules"]["evaluated"] == 0
    assert d2["rules"]["skipped_existing"] == 12
    assert d2["ml_anomaly"]["scored"] == 0
    assert d2["ml_anomaly"]["skipped_existing"] == 12
    assert d2["unified_intelligence"]["created"] == 0
    assert d2["unified_intelligence"]["skipped_existing"] == 12
