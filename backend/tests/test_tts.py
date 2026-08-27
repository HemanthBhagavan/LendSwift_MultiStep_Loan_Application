"""Tests for the /api/tts endpoint (OpenAI TTS via Emergent LLM key)."""
import os
import time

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


# --- Happy path ---------------------------------------------------------

def test_tts_returns_mp3_for_valid_text(api):
    response = api.post(
        f"{BASE_URL}/api/tts",
        json={"text": "Hello from LendSwift.", "voice": "nova"},
        timeout=45,
    )
    assert response.status_code == 200, response.text
    assert response.headers.get("content-type", "").startswith("audio/mpeg")
    assert len(response.content) > 1024, "expected mp3 bytes > 1KB"
    # MP3 typical header: ID3 or 0xFF 0xFB / 0xFF 0xF3 etc.
    head = response.content[:3]
    assert head == b"ID3" or response.content[0] == 0xFF


# --- Caching ------------------------------------------------------------

def test_tts_caches_identical_requests(api):
    payload = {"text": "Cache test phrase alpha.", "voice": "nova"}
    t1 = time.perf_counter()
    r1 = api.post(f"{BASE_URL}/api/tts", json=payload, timeout=45)
    d1 = time.perf_counter() - t1
    assert r1.status_code == 200

    t2 = time.perf_counter()
    r2 = api.post(f"{BASE_URL}/api/tts", json=payload, timeout=45)
    d2 = time.perf_counter() - t2
    assert r2.status_code == 200
    assert r1.content == r2.content, "cached response should return identical bytes"
    # second call should be at least as fast as first (best-effort)
    assert d2 <= d1 + 0.5


# --- Validation ---------------------------------------------------------

def test_tts_empty_text_returns_validation_error(api):
    response = api.post(
        f"{BASE_URL}/api/tts",
        json={"text": "", "voice": "nova"},
        timeout=15,
    )
    assert response.status_code in (400, 422)


def test_tts_text_too_long_returns_422(api):
    response = api.post(
        f"{BASE_URL}/api/tts",
        json={"text": "a" * 4097, "voice": "nova"},
        timeout=15,
    )
    assert response.status_code == 422


# --- Voice fallback -----------------------------------------------------

def test_tts_unknown_voice_falls_back_to_nova(api):
    response = api.post(
        f"{BASE_URL}/api/tts",
        json={"text": "Voice fallback check.", "voice": "not-a-voice"},
        timeout=45,
    )
    assert response.status_code == 200
    assert response.headers.get("content-type", "").startswith("audio/mpeg")
    assert len(response.content) > 1024
