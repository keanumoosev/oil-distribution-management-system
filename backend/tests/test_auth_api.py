import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_login_and_read_profile():
    """Verify logging in with synthetic credentials and fetching profile via JWT."""
    response = client.post(
        "/api/v1/auth/login",
        data={"username": "admin@company.az", "password": "admin123"},
    )
    assert response.status_code == 200
    token_data = response.json()
    assert "access_token" in token_data

    # Access protected route /me using the returned JWT token
    headers = {"Authorization": f"Bearer {token_data['access_token']}"}
    me_resp = client.get("/api/v1/auth/me", headers=headers)
    assert me_resp.status_code == 200
    user_info = me_resp.json()
    assert user_info["email"] == "admin@company.az"
    assert user_info["role"] == "admin"


def test_unauthorized_access_denied():
    """Verify that accessing protected endpoints without a token returns HTTP 401."""
    response = client.get("/api/v1/locations")
    assert response.status_code == 401