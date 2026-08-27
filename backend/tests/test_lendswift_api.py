"""Regression tests for LendSwift simulation verification and submission APIs."""
import os
import uuid

import pytest
import requests


BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")


@pytest.fixture(scope="module")
def api():
    if not BASE_URL:
        pytest.fail("REACT_APP_BACKEND_URL is not configured")
    session = requests.Session()
    session.headers.update({"Content-Type": "application/json"})
    return session


def verification(api, outcome):
    return api.post(
        f"{BASE_URL}/api/mock/verify",
        json={"kind": "pan", "value": "ABCDE1234F", "demo_outcome": outcome},
        timeout=15,
    )


def test_health(api):
    response = api.get(f"{BASE_URL}/api/", timeout=15)
    assert response.status_code == 200
    assert response.json()["message"] == "LendSwift demo API ready"


@pytest.mark.parametrize(
    ("outcome", "status"),
    [("success", "verified"), ("already", "already_verified")],
)
def test_verification_success_outcomes(api, outcome, status):
    response = verification(api, outcome)
    assert response.status_code == 200
    assert response.json()["status"] == status
    assert response.json()["kind"] == "pan"


def test_verification_failure_and_timeout(api):
    failure = verification(api, "failure")
    timeout = verification(api, "timeout")
    assert failure.status_code == 422
    assert "detail" in failure.json()
    assert timeout.status_code == 408
    assert "detail" in timeout.json()


def test_application_submission_returns_simulation_reference(api):
    response = api.post(
        f"{BASE_URL}/api/applications",
        json={
            "loan_type": "personal",
            "loan_amount": 750000,
            "applicant_name": "TEST synthetic applicant",
            "email": "test-synthetic@example.com",
            "monthly_income": 125000,
            "affordability": 83000,
            "data": {"marker": "TEST_lendswift_api"},
        },
        timeout=15,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "simulation"
    assert body["reference"].startswith("LS-")
    assert body["created_at"]


def test_identical_application_submission_is_idempotent(api):
    payload = {
        "loan_type": "home",
        "loan_amount": 610000,
        "applicant_name": f"TEST duplicate {uuid.uuid4().hex[:8]}",
        "email": f"duplicate-{uuid.uuid4().hex[:8]}@example.com",
        "monthly_income": 110000,
        "affordability": 70000,
        "data": {"marker": "TEST_duplicate_regression"},
    }
    first = api.post(f"{BASE_URL}/api/applications", json=payload, timeout=15)
    second = api.post(f"{BASE_URL}/api/applications", json=payload, timeout=15)
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["reference"] == first.json()["reference"]
    assert second.json()["duplicate"] is True