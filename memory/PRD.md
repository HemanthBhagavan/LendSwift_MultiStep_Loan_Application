# LendSwift Loan Application Demo — PRD

## Original Problem Statement
Professional, responsive web-based loan application **demo** that guides applicants through a conditional eight-step form, validates data, saves drafts locally, and presents a realistic review/submission experience without claiming to be real lending.

## Architecture
- **Frontend**: React 19 + Tailwind. `App.js` (wizard), `SignatureCanvas.js`, `ReadAloudButton.js`, `VoiceInput.js`, `GoogleSignIn.js`, `pdfSummary.js`
- **Backend**: FastAPI + Motor (async MongoDB). Endpoints for mock verify, applications, TTS, STT, receipt PDF, receipt file, and auth (session/me/logout)
- **Database**: MongoDB — `demo_applications`, `users`, `user_sessions` (synthetic data only, UUID references, no `_id` leakage)
- **Integrations (all Emergent-managed)**:
  - OpenAI TTS (`tts-1`, nova voice) via Emergent LLM key
  - OpenAI Whisper STT (`whisper-1`) via Emergent LLM key
  - Emergent Object Storage (signatures + receipt PDFs, `lendswift/` prefix)
  - Emergent Google Sign-in (`auth.emergentagent.com` → session_id → httpOnly cookie)

## User Personas
- **Applicant (primary)**: explores an indicative loan estimate via 8-step wizard on desktop or mobile, optionally signs in with Google
- **QA/Reviewer**: uses demo controls to reproduce success/failure/timeout/already-verified paths

## Core Requirements (static)
- "Demo / Simulation — Not for real loan applications" labelled throughout
- Only synthetic data; no real PII, credit checks, storage, or transmission
- 8-step wizard with conditional co-applicant/guarantor step
- Local draft persistence with 15-day expiry
- Section-level Edit from Review, affordability warnings, consent, and simulated receipt

## Implemented (with dates)
- **Feb 2026 — MVP**: 8-step wizard, conditional branching, validation, autosave/recovery, mock PAN/Aadhaar verify, upload, signature canvas, review, submission, receipt
- **Feb 2026 — Polish**: jsPDF summary download, pointer-event signature canvas, demo timeline, Jest tests, Pytest regression suite
- **Feb 2026 — TTS**: `POST /api/tts` with OpenAI tts-1 nova via Emergent LLM key + in-memory cache; "Read aloud" on Review (summary + consent) and Receipt (confirmation)
- **Feb 2026 — Voice Fill**: `POST /api/stt` with Whisper; `VoiceInput` mic buttons on Purpose of loan, Address, and Company fields (30s max, MediaRecorder → webm/opus)
- **Feb 2026 — Hindi Narration**: Language toggle on Review consent (English / हिंदी) — swaps consent text and TTS payload; UX note on English-accented Hindi TTS
- **Feb 2026 — Signed Receipt**: Signature PNG (from canvas drawings) + Receipt PDF uploaded to Emergent Object Storage under `lendswift/`; "Saved for later" links on receipt for shareable access
- **Feb 2026 — Google Sign-in (optional)**: `POST /api/auth/session` exchanges Emergent session_id, sets 7-day httpOnly cookie; `/api/auth/me`, `/api/auth/logout`; prefills name/email but never blocks guest flow

## Backlog (P0 → P2)
- **P1**: Split `App.js` into per-step components for maintainability
- **P2**: Voice-fill in Hindi (Whisper auto-detect) + inline confidence chip
- **P2**: Atomic MongoDB unique index on `reference_id` for concurrent duplicate submission race
- **P2**: File & Media Storage for uploaded documents (currently only filenames are captured)
- **P2**: Stripe processing-fee flow (Emergent sandbox)
- **P3**: Admin/loan-officer portal to view submitted synthetic data

## Deferred (production phase)
- Real KYC, bureau checks, e-sign, KMS, malware scanning, encryption at rest, admin/loan-officer workflows, legal review

## Definition of Done (met)
Applicant can complete every supported demo path on desktop/mobile, optionally sign in with Google, dictate long fields by voice, hear the review/consent (English or Hindi) and receipt aloud, and receive a receipt with a shareable persisted PDF link — without the product implying real approval.
