# LendSwift Loan Application Demo — PRD

## Original Problem Statement
Professional, responsive web-based loan application **demo** (portfolio/client) that guides applicants through a conditional eight-step form, validates data, saves drafts locally, and presents a realistic review/submission experience without claiming to be real lending.

## Architecture
- **Frontend**: React 19 + Tailwind, custom wizard state machine in `App.js`, `SignatureCanvas.js`, `ReadAloudButton.js`, `pdfSummary.js`
- **Backend**: FastAPI + Motor (async MongoDB); mock verification, application submission, and TTS endpoints
- **Database**: MongoDB `demo_applications` (synthetic data only, UUID references, no `_id` leakage)
- **Integrations**: Emergent LLM key → OpenAI TTS (tts-1, nova voice)

## User Personas
- **Applicant (primary)**: explores an indicative loan estimate via 8-step wizard on desktop or mobile
- **QA/Reviewer**: uses demo controls to reproduce success/failure/timeout/already-verified paths

## Core Requirements (static)
- Product must be clearly labelled "Demo / Simulation — Not for real loan applications"
- Only synthetic data; no real PII, credit checks, storage, or transmission
- 8-step wizard with conditional co-applicant/guarantor step
- Local draft persistence with 15-day expiry
- Section-level Edit from Review, affordability warnings, consent, and simulated receipt

## Implemented (with dates)
- **Feb 2026 — MVP**: 8-step wizard, conditional branching, validation, autosave/recovery, mock PAN/Aadhaar verify, upload, signature canvas, review, submission, receipt
- **Feb 2026 — Polish**: jsPDF summary download, pointer-event signature canvas, demo timeline, Jest tests, Pytest regression suite
- **Feb 2026 — TTS integration**: `POST /api/tts` with OpenAI tts-1 (nova voice) via Emergent LLM key, in-memory cache, text sanitization; "Read aloud" buttons on Review (summary + consent) and Receipt (confirmation)

## Backlog (P0 → P2)
- **P1**: Split `App.js` into per-step components for maintainability
- **P1**: Add "Voice-fill" (STT) for the loan-purpose / address fields via Emergent Whisper
- **P2**: Emergent-managed Google Sign-in (optional login, prefill name/email)
- **P2**: Atomic MongoDB unique index on `reference_id` for concurrent duplicate submission race
- **P2**: File & media storage (Emergent Object Storage) to replace filename-only mock uploads
- **P2**: Stripe processing-fee flow (Emergent sandbox)

## Deferred (production phase)
- Real auth, cross-device resume, bureau checks, e-sign, KMS, admin/loan-officer portal, legal review

## Definition of Done (met)
Applicant can complete every supported demo path on desktop/mobile, recover from failures, understand what is simulated, edit any reviewed section, hear the review/consent/receipt aloud, and receive a confirmation without implying real approval.
