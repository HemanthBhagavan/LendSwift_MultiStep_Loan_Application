"""Iteration 7: STT, signature/PDF object storage, auth session/me/logout tests."""
import base64
import io
import os
import struct
import uuid

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")

# 1x1 transparent PNG
PNG_1x1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)
SIG_DATA_URL = "data:image/png;base64," + base64.b64encode(PNG_1x1).decode()


@pytest.fixture(scope="module")
def api():
    assert BASE_URL, "REACT_APP_BACKEND_URL not configured"
    s = requests.Session()
    return s


# ── STT ────────────────────────────────────────────────────────────────
class TestSTT:
    def test_stt_missing_file(self, api):
        r = api.post(f"{BASE_URL}/api/stt", timeout=15)
        assert r.status_code in (400, 422)

    def test_stt_empty_file(self, api):
        files = {"file": ("clip.webm", b"", "audio/webm")}
        r = api.post(f"{BASE_URL}/api/stt", files=files, timeout=30)
        assert r.status_code == 400

    def test_stt_small_audio_returns_text_field(self, api):
        # Generate a tiny wav file (~0.1s silence) so Whisper has valid input
        sample_rate = 8000
        num_samples = 800
        wav_body = b"\x00\x00" * num_samples
        header = b"RIFF" + struct.pack("<I", 36 + len(wav_body)) + b"WAVEfmt " + struct.pack(
            "<IHHIIHH", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16
        ) + b"data" + struct.pack("<I", len(wav_body))
        wav = header + wav_body
        files = {"file": ("clip.wav", wav, "audio/wav")}
        r = api.post(f"{BASE_URL}/api/stt", files=files, timeout=60)
        # Whisper may either transcribe (200 w/ text key) or fail (502);
        # for a valid audio we expect 200 with 'text' key.
        assert r.status_code in (200, 502)
        if r.status_code == 200:
            body = r.json()
            assert "text" in body
            assert isinstance(body["text"], str)


# ── TTS regression ─────────────────────────────────────────────────────
class TestTTSRegression:
    def test_tts_returns_mp3(self, api):
        r = api.post(f"{BASE_URL}/api/tts", json={"text": "Hello world"}, timeout=60)
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("audio/mpeg")
        assert len(r.content) > 200


# ── Applications with signature ────────────────────────────────────────
class TestApplicationSignature:
    def test_submit_without_signature(self, api):
        payload = {
            "loan_type": "personal",
            "loan_amount": 500000,
            "applicant_name": f"TEST nosign {uuid.uuid4().hex[:6]}",
            "email": f"nosign-{uuid.uuid4().hex[:6]}@example.com",
            "monthly_income": 80000,
            "affordability": 40000,
            "data": {"marker": "TEST_iter7_nosign"},
        }
        r = api.post(f"{BASE_URL}/api/applications", json=payload, timeout=30)
        assert r.status_code == 200
        body = r.json()
        assert body["reference"].startswith("LS-")
        assert body.get("signature_url") is None

    def test_submit_with_signature_and_fetch(self, api):
        payload = {
            "loan_type": "personal",
            "loan_amount": 400000,
            "applicant_name": f"TEST sign {uuid.uuid4().hex[:6]}",
            "email": f"sign-{uuid.uuid4().hex[:6]}@example.com",
            "monthly_income": 90000,
            "affordability": 45000,
            "signature_data_url": SIG_DATA_URL,
            "data": {"marker": "TEST_iter7_sign"},
        }
        r = api.post(f"{BASE_URL}/api/applications", json=payload, timeout=60)
        assert r.status_code == 200
        body = r.json()
        sig_url = body.get("signature_url")
        assert sig_url, f"Expected signature_url in response: {body}"
        assert sig_url.startswith("/api/receipts/file/lendswift/signatures/")
        assert body["reference"] in sig_url
        # Fetch
        fetch = api.get(f"{BASE_URL}{sig_url}", timeout=30)
        assert fetch.status_code == 200
        assert fetch.headers["content-type"].startswith("image/png")
        assert len(fetch.content) > 0
        # Store reference for PDF test
        pytest.iter7_reference = body["reference"]

    def test_duplicate_detection(self, api):
        payload = {
            "loan_type": "home",
            "loan_amount": 900000,
            "applicant_name": f"TEST dup {uuid.uuid4().hex[:6]}",
            "email": f"dup-{uuid.uuid4().hex[:6]}@example.com",
            "monthly_income": 150000,
            "affordability": 100000,
            "data": {"marker": "TEST_iter7_dup"},
        }
        first = api.post(f"{BASE_URL}/api/applications", json=payload, timeout=30)
        second = api.post(f"{BASE_URL}/api/applications", json=payload, timeout=30)
        assert first.status_code == 200 and second.status_code == 200
        assert first.json()["reference"] == second.json()["reference"]
        assert second.json()["duplicate"] is True


# ── Receipt PDF upload ─────────────────────────────────────────────────
class TestReceiptPDF:
    def test_upload_pdf_and_fetch(self, api):
        ref = getattr(pytest, "iter7_reference", None)
        if not ref:
            pytest.skip("No reference available from signature test")
        pdf_bytes = b"%PDF-1.4\n%demo pdf\n" + b"x" * 500 + b"\n%%EOF"
        files = {"file": ("summary.pdf", pdf_bytes, "application/pdf")}
        r = api.post(f"{BASE_URL}/api/receipts/{ref}/pdf", files=files, timeout=60)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["pdf_url"].startswith("/api/receipts/file/lendswift/receipts/")
        assert ref in body["pdf_url"]
        # Fetch
        fetch = api.get(f"{BASE_URL}{body['pdf_url']}", timeout=30)
        assert fetch.status_code == 200
        assert fetch.headers["content-type"].startswith("application/pdf")

    def test_upload_pdf_unknown_ref(self, api):
        files = {"file": ("x.pdf", b"%PDF-1.4\ntest\n%%EOF", "application/pdf")}
        r = api.post(f"{BASE_URL}/api/receipts/LS-XXXX-NOPE99/pdf", files=files, timeout=30)
        assert r.status_code == 404

    def test_upload_pdf_too_large(self, api):
        ref = getattr(pytest, "iter7_reference", None)
        if not ref:
            pytest.skip("No reference available")
        big = b"%PDF-1.4\n" + b"x" * (6 * 1024 * 1024) + b"\n%%EOF"
        files = {"file": ("big.pdf", big, "application/pdf")}
        r = api.post(f"{BASE_URL}/api/receipts/{ref}/pdf", files=files, timeout=60)
        assert r.status_code == 413


# ── Receipts file guard ────────────────────────────────────────────────
class TestReceiptFileGuard:
    def test_rejects_non_lendswift_path(self, api):
        r = api.get(f"{BASE_URL}/api/receipts/file/other/foo.png", timeout=15)
        assert r.status_code == 404

    def test_unknown_lendswift_path(self, api):
        r = api.get(f"{BASE_URL}/api/receipts/file/lendswift/signatures/does-not-exist.png", timeout=15)
        assert r.status_code == 404


# ── Auth ───────────────────────────────────────────────────────────────
class TestAuth:
    def test_session_invalid_id(self, api):
        r = api.post(f"{BASE_URL}/api/auth/session", json={"session_id": "invalid-xyz-12345"}, timeout=20)
        assert r.status_code == 401

    def test_session_empty_body(self, api):
        r = api.post(f"{BASE_URL}/api/auth/session", json={}, timeout=15)
        assert r.status_code == 422

    def test_session_empty_string(self, api):
        r = api.post(f"{BASE_URL}/api/auth/session", json={"session_id": ""}, timeout=15)
        assert r.status_code == 422

    def test_me_without_cookie(self, api):
        # Use a fresh session to ensure no cookie
        r = requests.get(f"{BASE_URL}/api/auth/me", timeout=15)
        assert r.status_code == 401

    def test_logout_without_cookie(self, api):
        r = requests.post(f"{BASE_URL}/api/auth/logout", timeout=15)
        assert r.status_code == 200
        assert r.json() == {"ok": True}
