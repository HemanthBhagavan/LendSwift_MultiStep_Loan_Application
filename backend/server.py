from datetime import datetime, timezone
from pathlib import Path
import hashlib
import logging
import os
import re
import uuid

from dotenv import load_dotenv
from emergentintegrations.llm.openai import OpenAITextToSpeech
from fastapi import APIRouter, FastAPI, HTTPException, Response
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")
client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]
app = FastAPI(title="LendSwift Demo API")
api_router = APIRouter(prefix="/api")

_tts_client = OpenAITextToSpeech(api_key=os.environ["EMERGENT_LLM_KEY"])
_tts_cache: dict[str, bytes] = {}
_TTS_VOICES = {"alloy", "ash", "coral", "echo", "fable", "nova", "onyx", "sage", "shimmer"}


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
    data: dict = Field(default_factory=dict)


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4096)
    voice: str = "nova"


def _clean_for_tts(text: str) -> str:
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"`{1,3}[^`]*`{1,3}", "", text)
    text = re.sub(r"[*_#>~|]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:4096]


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
        {"_id": 0, "reference": 1, "created_at": 1, "mode": 1},
    )
    if duplicate:
        return {"reference": duplicate["reference"], "created_at": duplicate["created_at"], "mode": "simulation", "duplicate": True}
    reference = f"LS-{datetime.now(timezone.utc).strftime('%y%m')}-{uuid.uuid4().hex[:6].upper()}"
    doc = payload.model_dump()
    doc.update({"reference": reference, "created_at": datetime.now(timezone.utc).isoformat(), "mode": "simulation"})
    await db.demo_applications.insert_one(doc)
    return {"reference": reference, "created_at": doc["created_at"], "mode": "simulation"}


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
            raise HTTPException(status_code=502, detail="Voice narration is unavailable right now. Please retry.") from exc
        if len(_tts_cache) >= 64:
            _tts_cache.pop(next(iter(_tts_cache)))
        _tts_cache[key] = audio
    return Response(
        content=audio,
        media_type="audio/mpeg",
        headers={"Cache-Control": "public, max-age=86400", "X-TTS-Cache": cache_status},
    )


app.include_router(api_router)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
logging.basicConfig(level=logging.INFO)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
