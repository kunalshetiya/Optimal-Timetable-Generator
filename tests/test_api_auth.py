"""Tests for login, logout, password reset and protected endpoints."""

import pytest


def test_root_redirects_to_login_page(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login1.html")


def test_login_page_is_served(client):
    response = client.get("/login1.html")
    assert response.status_code == 200
    assert b"TIMETABLE MANAGEMENT SYSTEM" in response.data


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_login_success(seeded_client):
    response = seeded_client.post("/login", json={"username": "admin", "password": "admin123"})
    assert response.status_code == 200
    data = response.get_json()
    assert data["username"] == "admin"
    assert data["role"] == "admin"


def test_login_sets_session(seeded_client):
    seeded_client.post("/login", json={"username": "admin", "password": "admin123"})
    with seeded_client.session_transaction() as session:
        assert session["user_id"] is not None


def test_login_wrong_password(seeded_client):
    response = seeded_client.post("/login", json={"username": "admin", "password": "wrong"})
    assert response.status_code == 401
    assert response.get_json()["error"] == "Invalid username or password"


def test_login_unknown_user(seeded_client):
    response = seeded_client.post("/login", json={"username": "nobody", "password": "x"})
    assert response.status_code == 401


@pytest.mark.parametrize("body", [{}, {"username": "admin"}, {"password": "admin123"},
                                  {"username": "", "password": ""}])
def test_login_missing_fields(seeded_client, body):
    response = seeded_client.post("/login", json=body)
    assert response.status_code == 400


def test_login_requires_json(seeded_client):
    response = seeded_client.post("/login", data="username=admin")
    assert response.status_code == 400


def test_logout_clears_session(logged_in_client):
    response = logged_in_client.post("/logout")
    assert response.status_code == 200
    with logged_in_client.session_transaction() as session:
        assert "user_id" not in session


def test_generate_requires_login(seeded_client):
    response = seeded_client.post("/generate_timetable",
                                  json={"program_ids": [1], "course_codes": ["CSBS101"]})
    assert response.status_code == 401


def test_generate_is_blocked_after_logout(logged_in_client):
    logged_in_client.post("/logout")
    response = logged_in_client.post("/generate_timetable",
                                     json={"program_ids": [1], "course_codes": ["CSBS101"]})
    assert response.status_code == 401


def test_reset_password_valid_email(client):
    response = client.post("/reset-password", json={"email": "admin@university.edu"})
    assert response.status_code == 200
    assert "admin@university.edu" in response.get_json()["message"]


def test_reset_password_invalid_email(client):
    response = client.post("/reset-password", json={"email": "not-an-email"})
    assert response.status_code == 400
