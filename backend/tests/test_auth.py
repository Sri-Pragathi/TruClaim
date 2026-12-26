"""Authentication foundation tests for TruClaim backend."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import hash_password, verify_password
from app.models import User


def test_register_success_and_password_hashed(app: Flask, client: FlaskClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Dr. Priya Nair",
            "email": "Priya.Nair@TruClaim.org",
            "password": "StrongPassword123!",
        },
    )
    assert response.status_code == 201
    data = response.get_json()
    assert data["status"] == "ok"
    assert data["token_type"] == "Bearer"
    assert isinstance(data["access_token"], str)
    assert data["user"]["email"] == "priya.nair@truclaim.org"
    assert data["user"]["role"] == "investigator"
    assert "password_hash" not in data["user"]

    with app.app_context():
        user = User.query.filter_by(email="priya.nair@truclaim.org").first()
        assert user is not None
        assert user.password_hash != "StrongPassword123!"
        assert verify_password("StrongPassword123!", user.password_hash) is True
        assert verify_password("WrongPassword", user.password_hash) is False


def test_register_duplicate_email_rejected(client: FlaskClient) -> None:
    payload = {
        "full_name": "Investigator One",
        "email": "dup@truclaim.org",
        "password": "Password123!",
    }
    first = client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409
    assert second.get_json()["error"] == "email_exists"


def test_register_rejects_admin_privilege_escalation(client: FlaskClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Attempted Admin",
            "email": "admin-try@truclaim.org",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert response.status_code == 403
    assert response.get_json()["error"] == "forbidden_role"


def test_register_rejects_invalid_email_and_missing_fields(client: FlaskClient) -> None:
    bad_email = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "User Name",
            "email": "not-an-email",
            "password": "Password123!",
        },
    )
    assert bad_email.status_code == 400

    missing_fields = client.post(
        "/api/v1/auth/register",
        json={"email": "valid@truclaim.org"},
    )
    assert missing_fields.status_code == 400


def test_login_success_and_rejections(client: FlaskClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Arjun Mehta",
            "email": "arjun@truclaim.org",
            "password": "ValidPassword99!",
        },
    )

    ok_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "arjun@truclaim.org", "password": "ValidPassword99!"},
    )
    assert ok_resp.status_code == 200
    ok_data = ok_resp.get_json()
    assert ok_data["user"]["email"] == "arjun@truclaim.org"
    assert "password_hash" not in ok_data["user"]
    assert ok_data["access_token"]

    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "arjun@truclaim.org", "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.get_json()["error"] == "invalid_credentials"

    unknown_user = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@truclaim.org", "password": "ValidPassword99!"},
    )
    assert unknown_user.status_code == 401
    assert unknown_user.get_json()["error"] == "invalid_credentials"


def test_jwt_me_expiry_and_logout_revocation(app: Flask, client: FlaskClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Session Tester",
            "email": "session@truclaim.org",
            "password": "Password123!",
        },
    )
    token = reg.get_json()["access_token"]
    user_id = reg.get_json()["user"]["id"]

    me_ok = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_ok.status_code == 200
    assert me_ok.get_json()["user"]["email"] == "session@truclaim.org"

    me_missing = client.get("/api/v1/auth/me")
    assert me_missing.status_code == 401

    # Expired token test
    with app.app_context():
        expired_token = jwt.encode(
            {
                "sub": str(user_id),
                "jti": "expired-test-jti",
                "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
            },
            str(app.config["JWT_SECRET_KEY"]),
            algorithm="HS256",
        )
    me_expired = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert me_expired.status_code == 401
    assert me_expired.get_json()["error"] == "token_expired"

    # Logout revocation test
    logout_resp = client.post(
        "/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"}
    )
    assert logout_resp.status_code == 200

    me_after_logout = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert me_after_logout.status_code == 401
    assert me_after_logout.get_json()["error"] == "token_revoked"


def test_bcrypt_hash_helper_generates_salted_hashes() -> None:
    h1 = hash_password("SamePassword123!")
    h2 = hash_password("SamePassword123!")
    assert h1 != h2
    assert verify_password("SamePassword123!", h1)
    assert verify_password("SamePassword123!", h2)
