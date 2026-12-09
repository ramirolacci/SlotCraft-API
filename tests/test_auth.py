from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.models.user import User
from tests.conftest import get_test_settings


def test_register_and_login_flow(client: TestClient, db_session: Session) -> None:
    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "Owner@Barberia.com",
            "full_name": "Carlos Barber",
            "password": "StrongPassword123!",
            "role": "owner",
        },
    )
    assert register_response.status_code == 201
    user_data = register_response.json()
    assert user_data["email"] == "owner@barberia.com"
    assert user_data["role"] == "owner"
    assert "hashed_password" not in user_data

    # Confirm password is stored hashed with Argon2, never plaintext
    db_user = db_session.scalar(select(User).where(User.email == "owner@barberia.com"))
    assert db_user is not None
    assert db_user.hashed_password != "StrongPassword123!"
    assert db_user.hashed_password.startswith("$argon2")

    # Login via JSON
    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "owner@barberia.com",
            "password": "StrongPassword123!",
        },
    )
    assert login_response.status_code == 200
    token_data = login_response.json()
    assert token_data["token_type"] == "bearer"
    assert token_data["expires_in"] == 3600

    # Access protected /me endpoint
    me_response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert me_response.status_code == 200
    assert me_response.json()["id"] == user_data["id"]


def test_oauth2_form_token_endpoint_for_swagger(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "client@mail.com",
            "full_name": "Juan Client",
            "password": "StrongPassword123!",
            "role": "client",
        },
    )

    token_response = client.post(
        "/api/v1/auth/token",
        data={
            "username": "client@mail.com",
            "password": "StrongPassword123!",
        },
    )
    assert token_response.status_code == 200
    assert "access_token" in token_response.json()


def test_register_rejects_duplicate_email(client: TestClient) -> None:
    payload = {
        "email": "dup@mail.com",
        "full_name": "First User",
        "password": "StrongPassword123!",
        "role": "client",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    second = client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409


def test_register_rejects_admin_self_assignment(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "hacker@mail.com",
            "full_name": "Not Admin",
            "password": "StrongPassword123!",
            "role": "admin",
        },
    )
    assert response.status_code == 422


def test_login_rejects_wrong_password(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "user@mail.com",
            "full_name": "User",
            "password": "CorrectPassword123!",
            "role": "client",
        },
    )
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "user@mail.com",
            "password": "WrongPassword!",
        },
    )
    assert response.status_code == 401


def test_me_rejects_missing_or_expired_token(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401

    register = client.post(
        "/api/v1/auth/register",
        json={
            "email": "expired@mail.com",
            "full_name": "Expired User",
            "password": "StrongPassword123!",
            "role": "client",
        },
    )
    user_id = register.json()["id"]
    expired_token = create_access_token(
        subject=user_id,
        role="client",
        settings=get_test_settings(),
        expires_delta=timedelta(seconds=-10),
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401
