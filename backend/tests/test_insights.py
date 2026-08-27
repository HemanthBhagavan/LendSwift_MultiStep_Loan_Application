"""Tests for Smart Insights (Claude Sonnet 4.6) SSE endpoint + light regression."""
import os
import requests
import pytest

from pathlib import Path
_env = Path("/app/frontend/.env").read_text()
for line in _env.splitlines():
    if line.startswith("REACT_APP_BACKEND_URL="):
        os.environ["REACT_APP_BACKEND_URL"] = line.split("=", 1)[1].strip().strip('"')
BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
INSIGHTS_URL = f"{BASE_URL}/api/insights/stream"

VALID_PAYLOAD = {
    "loan_type": "personal",
    "loan_amount": 500000,
    "monthly_income": 80000,
    "monthly_expenses": 30000,
    "affordability": 50000,
    "employment": "salaried",
    "loan_purpose": "home renovation",
}


def _read_sse(resp, max_bytes=20000):
    body = b""
    for chunk in resp.iter_content(chunk_size=256):
        body += chunk
        if b"event: done" in body or len(body) >= max_bytes:
            break
    return body.decode("utf-8", errors="replace")


def test_insights_stream_success():
    with requests.post(INSIGHTS_URL, json=VALID_PAYLOAD, stream=True, timeout=60) as r:
        assert r.status_code == 200, r.text
        ct = r.headers.get("content-type", "")
        assert "text/event-stream" in ct, ct
        body = _read_sse(r, max_bytes=30000)
    # SSE format
    assert "data: " in body, body[:500]
    assert "event: done" in body
    assert "data: [DONE]" in body

    # Reconstruct assistant text from data lines (skip [DONE])
    text_parts = []
    for line in body.splitlines():
        if line.startswith("data: "):
            payload = line[6:]
            if payload == "[DONE]":
                continue
            # Un-escape unicode_escape encoding used by server
            try:
                text_parts.append(payload.encode("utf-8").decode("unicode_escape"))
            except Exception:
                text_parts.append(payload)
    full = "".join(text_parts)
    # 3 bullet lines
    bullets = [ln for ln in full.splitlines() if ln.lstrip().startswith("- **") or ln.lstrip().startswith("-  **")]
    assert len(bullets) >= 3, f"expected >=3 bullets, got {len(bullets)}\nFULL:\n{full}"
    assert "not financial advice" in full.lower(), full


def test_insights_stream_missing_field():
    payload = dict(VALID_PAYLOAD)
    payload.pop("loan_type")
    r = requests.post(INSIGHTS_URL, json=payload, timeout=15)
    assert r.status_code == 422, (r.status_code, r.text)


def test_insights_stream_negative_amount():
    payload = dict(VALID_PAYLOAD)
    payload["loan_amount"] = -100
    r = requests.post(INSIGHTS_URL, json=payload, timeout=15)
    assert r.status_code == 422, (r.status_code, r.text)


# ── Light regression on prior endpoints ─────────────────────────────
def test_reg_auth_me_unauth():
    r = requests.get(f"{BASE_URL}/api/auth/me", timeout=10)
    assert r.status_code == 401


def test_insights_stream_xaccel_header_local():
    """X-Accel-Buffering: no is set on server; edge proxies (Cloudflare) may strip it."""
    r = requests.post(
        "http://localhost:8001/api/insights/stream",
        json=VALID_PAYLOAD, stream=True, timeout=30,
    )
    try:
        assert r.status_code == 200
        assert r.headers.get("x-accel-buffering", "").lower() == "no", dict(r.headers)
    finally:
        r.close()


def test_reg_mock_verify():
    r = requests.post(
        f"{BASE_URL}/api/mock/verify",
        json={"kind": "pan", "pan": "ABCDE1234F", "aadhaar_last4": "1234"},
        timeout=15,
    )
    assert r.status_code in (200, 201), r.text


def test_reg_applications_create():
    payload = {
        "loan_type": "personal",
        "loan_amount": 100000,
        "monthly_income": 50000,
        "monthly_expenses": 20000,
        "employment": "salaried",
        "loan_purpose": "test",
        "full_name": "TEST_User",
        "email": "test_user@example.com",
        "phone": "9999999999",
    }
    r = requests.post(f"{BASE_URL}/api/applications", json=payload, timeout=15)
    # Endpoint should exist; accept 200/201/422 (schema may vary) but not 404/500
    assert r.status_code in (200, 201, 400, 422), (r.status_code, r.text[:400])


def test_reg_tts_head_or_post():
    # Attempt a tiny TTS call; if payload contract differs, just assert not 404/500
    r = requests.post(f"{BASE_URL}/api/tts", json={"text": "hi"}, timeout=30)
    assert r.status_code != 404
    assert r.status_code < 500 or r.status_code in (200, 201), (r.status_code, r.text[:300])


def test_reg_stt_endpoint_reachable():
    # No audio uploaded — expect a 4xx (validation) not 404/500
    r = requests.post(f"{BASE_URL}/api/stt", timeout=15)
    assert r.status_code != 404
    assert r.status_code < 500, (r.status_code, r.text[:300])
