import asyncio
import base64
import hashlib
import io
import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import httpx
import requests
from dotenv import load_dotenv
from emergentintegrations.llm.chat import LlmChat, StreamDone, TextDelta, UserMessage
from emergentintegrations.llm.openai import OpenAISpeechToText, OpenAITextToSpeech
from fastapi import APIRouter, Cookie, Depends, FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]
app = FastAPI(title="LendSwift Demo API")
api_router = APIRouter(prefix="/api")

EMERGENT_LLM_KEY = os.environ["EMERGENT_LLM_KEY"]
APP_NAME = "lendswift"
STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
AUTH_SESSION_URL = "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data"

_tts_client = OpenAITextToSpeech(api_key=EMERGENT_LLM_KEY)
_stt_client = OpenAISpeechToText(api_key=EMERGENT_LLM_KEY)
_tts_cache: dict[str, bytes] = {}
_storage_key: Optional[str] = None
_TTS_VOICES = {"alloy", "ash", "coral", "echo", "fable", "nova", "onyx", "sage", "shimmer"}


# ── Object storage helpers ─────────────────────────────────────────────
def init_storage(force: bool = False) -> str:
    global _storage_key
    if _storage_key and not force:
        return _storage_key
    r = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_LLM_KEY}, timeout=30)
    r.raise_for_status()
    _storage_key = r.json()["storage_key"]
    return _storage_key


def put_object(path: str, data: bytes, content_type: str) -> dict:
    key = init_storage()
    r = requests.put(
        f"{STORAGE_URL}/objects/{path}",
        headers={"X-Storage-Key": key, "Content-Type": content_type},
        data=data, timeout=120,
    )
    r.raise_for_status()
    return r.json()


def get_object(path: str) -> tuple[bytes, str]:
    key = init_storage()
    r = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=60)
    r.raise_for_status()
    return r.content, r.headers.get("Content-Type", "application/octet-stream")


# ── Auth helpers ───────────────────────────────────────────────────────
async def current_user(session_token: Optional[str] = Cookie(default=None)):
    if not session_token:
        return None
    sess = await db.user_sessions.find_one({"session_token": session_token}, {"_id": 0})
    if not sess:
        return None
    expires_at = sess["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        return None
    return await db.users.find_one({"user_id": sess["user_id"]}, {"_id": 0})


# ── Models ─────────────────────────────────────────────────────────────
class VerificationRequest(BaseModel):
    kind: str
    value: str = ""
    demo_outcome: str = "success"


class ApplicationSubmission(BaseModel):
    loan_type: str
    loan_amount: float
    applicant_name: str
    email: str
    monthly_income: float
    affordability: float
    consent_version: str = "Demo consent v1.0"
    signature_data_url: str = ""
    data: dict = Field(default_factory=dict)


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4096)
    voice: str = "nova"


class SessionExchange(BaseModel):
    session_id: str = Field(..., min_length=1)


class InsightsRequest(BaseModel):
    loan_type: str = Field(..., min_length=1, max_length=32)
    loan_amount: float = Field(..., ge=0)
    monthly_income: float = Field(..., ge=0)
    monthly_expenses: float = Field(..., ge=0)
    affordability: float = Field(..., ge=0)
    employment: str = ""
    loan_purpose: str = ""


def _clean_for_tts(text: str) -> str:
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"`{1,3}[^`]*`{1,3}", "", text)
    text = re.sub(r"[*_#>~|]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:4096]


# ── Basic endpoints ────────────────────────────────────────────────────
@api_router.get("/")
async def root():
    return {"message": "LendSwift demo API ready"}


@api_router.post("/mock/verify")
async def mock_verify(payload: VerificationRequest):
    outcomes = {"success": "verified", "already": "already_verified", "failure": "failed", "timeout": "timeout"}
    result = outcomes.get(payload.demo_outcome, "verified")
    if result == "timeout":
        raise HTTPException(status_code=408, detail="The demo verification timed out. Please retry.")
    if result == "failed":
        raise HTTPException(status_code=422, detail="Demo verification did not match. Try the success value.")
    return {"status": result, "kind": payload.kind, "message": "Demo verification complete"}


@api_router.post("/tts")
async def synthesize_speech(payload: TTSRequest):
    voice = payload.voice if payload.voice in _TTS_VOICES else "nova"
    cleaned = _clean_for_tts(payload.text)
    if not cleaned:
        raise HTTPException(status_code=400, detail="Text is empty after sanitization.")
    key = hashlib.sha256(f"{cleaned}|{voice}|tts-1|mp3".encode()).hexdigest()
    audio = _tts_cache.get(key)
    cache_status = "hit" if audio is not None else "miss"
    if audio is None:
        try:
            audio = await _tts_client.generate_speech(text=cleaned, model="tts-1", voice=voice, response_format="mp3")
        except Exception as exc:
            logging.exception("TTS generation failed")
            raise HTTPException(status_code=502, detail="Voice narration is unavailable right now.") from exc
        if len(_tts_cache) >= 64:
            _tts_cache.pop(next(iter(_tts_cache)))
        _tts_cache[key] = audio
    return Response(
        content=audio, media_type="audio/mpeg",
        headers={"Cache-Control": "public, max-age=86400", "X-TTS-Cache": cache_status},
    )


# ── Speech-to-Text (Voice Fill) ─────────────────────────────────────────
@api_router.post("/stt")
async def transcribe_audio(file: UploadFile = File(...), language: Optional[str] = Form(default=None)):
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty audio payload.")
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio clip too large (20 MB max).")
    filename = file.filename or "clip.webm"
    if "." not in filename:
        filename = "clip.webm"
    try:
        bio = io.BytesIO(data)
        bio.name = filename
        kwargs = {"file": bio, "model": "whisper-1", "response_format": "json"}
        if language:
            kwargs["language"] = language
        result = await _stt_client.transcribe(**kwargs)
        text = getattr(result, "text", "") or ""
        return {"text": text.strip(), "language": language or "auto"}
    except Exception as exc:
        logging.exception("STT failed")
        raise HTTPException(status_code=502, detail="Voice transcription is unavailable right now.") from exc


# ── Applications ───────────────────────────────────────────────────────
@api_router.post("/applications")
async def create_application(payload: ApplicationSubmission):
    duplicate = await db.demo_applications.find_one(
        {
            "loan_type": payload.loan_type,
            "loan_amount": payload.loan_amount,
            "applicant_name": payload.applicant_name,
            "email": payload.email,
            "monthly_income": payload.monthly_income,
        },
        {"_id": 0, "reference": 1, "created_at": 1, "mode": 1, "signature_path": 1, "pdf_path": 1},
    )
    if duplicate:
        return {
            "reference": duplicate["reference"],
            "created_at": duplicate["created_at"],
            "mode": "simulation",
            "duplicate": True,
            "signature_url": f"/api/receipts/file/{duplicate['signature_path']}" if duplicate.get("signature_path") else None,
            "pdf_url": f"/api/receipts/file/{duplicate['pdf_path']}" if duplicate.get("pdf_path") else None,
        }

    reference = f"LS-{datetime.now(timezone.utc).strftime('%y%m')}-{uuid.uuid4().hex[:6].upper()}"
    signature_path = None
    if payload.signature_data_url.startswith("data:image/png;base64,"):
        try:
            raw = base64.b64decode(payload.signature_data_url.split(",", 1)[1])
            signature_path = f"{APP_NAME}/signatures/{reference}.png"
            await asyncio.to_thread(put_object, signature_path, raw, "image/png")
        except Exception:
            logging.exception("Signature upload failed — continuing without it")
            signature_path = None

    doc = payload.model_dump()
    doc.pop("signature_data_url", None)
    doc.update({
        "reference": reference,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "mode": "simulation",
        "signature_path": signature_path,
    })
    await db.demo_applications.insert_one(doc)
    return {
        "reference": reference,
        "created_at": doc["created_at"],
        "mode": "simulation",
        "signature_url": f"/api/receipts/file/{signature_path}" if signature_path else None,
    }


@api_router.post("/receipts/{reference}/pdf")
async def upload_receipt_pdf(reference: str, file: UploadFile = File(...)):
    application = await db.demo_applications.find_one({"reference": reference}, {"_id": 0, "reference": 1})
    if not application:
        raise HTTPException(status_code=404, detail="Unknown demo reference.")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty PDF payload.")
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="PDF too large (5 MB max).")
    pdf_path = f"{APP_NAME}/receipts/{reference}.pdf"
    await asyncio.to_thread(put_object, pdf_path, data, "application/pdf")
    await db.demo_applications.update_one({"reference": reference}, {"$set": {"pdf_path": pdf_path}})
    return {"pdf_url": f"/api/receipts/file/{pdf_path}", "pdf_path": pdf_path}


@api_router.get("/receipts/file/{path:path}")
async def get_receipt_file(path: str):
    if not path.startswith(f"{APP_NAME}/"):
        raise HTTPException(status_code=404, detail="Not found.")
    try:
        data, content_type = await asyncio.to_thread(get_object, path)
    except Exception:
        raise HTTPException(status_code=404, detail="File not found.")
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "private, max-age=3600"})


# ── Auth (Emergent-managed Google Sign-in) ─────────────────────────────
@api_router.post("/auth/session")
async def auth_session(payload: SessionExchange):
    async with httpx.AsyncClient(timeout=15) as http_client:
        response = await http_client.get(AUTH_SESSION_URL, headers={"X-Session-ID": payload.session_id})
    if response.status_code != 200:
        raise HTTPException(status_code=401, detail="Sign-in session invalid or expired.")
    profile = response.json()
    email = profile.get("email")
    if not email or "session_token" not in profile:
        raise HTTPException(status_code=502, detail="Sign-in did not return a valid profile.")

    existing = await db.users.find_one({"email": email}, {"_id": 0})
    if existing:
        user_id = existing["user_id"]
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {"name": profile.get("name", existing.get("name", "")), "picture": profile.get("picture", ""), "updated_at": datetime.now(timezone.utc).isoformat()}},
        )
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({
            "user_id": user_id,
            "email": email,
            "name": profile.get("name", ""),
            "picture": profile.get("picture", ""),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    session_token = profile["session_token"]
    expires_at = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    await db.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": expires_at,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    resp = JSONResponse({"user": user})
    resp.set_cookie(
        "session_token", session_token,
        path="/", httponly=True, secure=True, samesite="none",
        max_age=7 * 24 * 60 * 60,
    )
    return resp


@api_router.get("/auth/me")
async def auth_me(user=Depends(current_user)):
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"user": user}


@api_router.post("/auth/logout")
async def auth_logout(session_token: Optional[str] = Cookie(default=None)):
    if session_token:
        await db.user_sessions.delete_one({"session_token": session_token})
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("session_token", path="/", samesite="none", secure=True)
    return resp


# ── Smart Insights (Claude Sonnet 4.6) ─────────────────────────────────
INSIGHTS_SYSTEM = (
    "You are a friendly demo assistant for LendSwift, a loan application SIMULATION. "
    "Given synthetic applicant data, produce EXACTLY three short, non-financial-advice tips "
    "the applicant might consider when exploring the loan. Each tip must:\n"
    "- start with a bold 2-4 word title followed by a colon\n"
    "- be one plain sentence, under 22 words, in warm everyday language\n"
    "- avoid any promise of approval, rate, or credit decision\n"
    "- be safe generic guidance (not personalised financial advice)\n"
    "Return exactly three tips as markdown bullets ('- **Title**: sentence'). "
    "End with a one-line disclaimer: 'These are demo suggestions, not financial advice.'"
)


@api_router.post("/insights/stream")
async def insights_stream(payload: InsightsRequest):
    prompt = (
        "Applicant data (synthetic, demo):\n"
        f"- Loan type: {payload.loan_type}\n"
        f"- Amount explored: ₹{int(payload.loan_amount):,}\n"
        f"- Monthly income: ₹{int(payload.monthly_income):,}\n"
        f"- Monthly expenses: ₹{int(payload.monthly_expenses):,}\n"
        f"- Monthly headroom: ₹{int(payload.affordability):,}\n"
        f"- Employment: {payload.employment or 'not shared'}\n"
        f"- Purpose: {payload.loan_purpose or 'not shared'}\n\n"
        "Please write the three tips now."
    )

    async def event_generator():
        session_id = f"insights-{uuid.uuid4().hex[:8]}"
        chat = (
            LlmChat(api_key=EMERGENT_LLM_KEY, session_id=session_id, system_message=INSIGHTS_SYSTEM)
            .with_model("anthropic", "claude-sonnet-4-6")
        )
        try:
            async for event in chat.stream_message(UserMessage(text=prompt)):
                if isinstance(event, TextDelta):
                    chunk = (event.content or "").replace("\r", "")
                    if chunk:
                        yield f"data: {chunk.encode('unicode_escape').decode()}\n\n"
                elif isinstance(event, StreamDone):
                    yield "event: done\ndata: [DONE]\n\n"
                    break
        except Exception:
            logging.exception("Insights stream failed")
            yield "event: error\ndata: Insights are unavailable right now.\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


# ── App wiring ─────────────────────────────────────────────────────────
app.include_router(api_router)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
logging.basicConfig(level=logging.INFO)


@app.on_event("startup")
async def _startup():
    try:
        await asyncio.to_thread(init_storage)
        logging.info("Emergent object storage initialized")
    except Exception:
        logging.exception("Object storage init failed — receipts/signatures will not persist")


@app.on_event("shutdown")
async def _shutdown_db_client():
    client.close()
