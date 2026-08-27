from datetime import datetime, timezone
from pathlib import Path
import logging
import os
import uuid

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, HTTPException
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")
client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]
app = FastAPI(title="LendSwift Demo API")
api_router = APIRouter(prefix="/api")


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