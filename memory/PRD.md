# LendSwift Loan Application Demo — PRD

## Original Problem Statement
Professional, responsive web-based loan application **demo** with a conditional multi-step wizard, validation, local draft saving, mock verifications, and simulated submission receipt.

## Architecture
- **Frontend**: React 19 + Tailwind. `App.js` (wizard), `SignatureCanvas.js`, `ReadAloudButton.js`, `VoiceInput.js`, `GoogleSignIn.js`, `SmartInsights.js`, `pdfSummary.js`
- **Backend**: FastAPI + Motor (async MongoDB). Endpoints for mock verify, applications, TTS, STT, Claude insights stream, receipt PDF, receipt file, and auth
- **Database**: MongoDB — `demo_applications`, `users`, `user_sessions` (synthetic data only)
- **Integrations (all Emergent-managed)**:
  - OpenAI TTS (`tts-1`, nova voice)
  - OpenAI Whisper STT (`whisper-1`)
  - Emergent Object Storage (signatures + receipt PDFs, `lendswift/` prefix)
  - Emergent Google Sign-in (`auth.emergentagent.com` → session_id → httpOnly cookie)
  - Anthropic Claude Sonnet 4.6 (streaming SSE, Smart Insights on Review)

## Implemented (with dates)
- **Feb 2026 — MVP**: 8-step wizard (co-applicant step conditional), validation, autosave/recovery, mock verify, upload, signature canvas, review, submission, receipt
- **Feb 2026 — Polish**: jsPDF summary download, pointer-event signature canvas, demo timeline, tests
- **Feb 2026 — TTS**: `POST /api/tts` OpenAI tts-1 with in-memory cache; Read aloud on Review + Consent + Receipt
- **Feb 2026 — Voice Fill**: `POST /api/stt` Whisper; mic buttons on Purpose, Address, Company fields
- **Feb 2026 — Hindi Narration**: English/हिंदी toggle on Review consent
- **Feb 2026 — Signed Receipt**: Signature PNG + PDF uploaded to Emergent Object Storage; shareable links on receipt
- **Feb 2026 — Google Sign-in (optional)**: Prefills name/email if signed in; guest flow always works
- **Feb 2026 — Smart Insights**: `POST /api/insights/stream` streams 3 personalized non-financial-advice tips from Claude Sonnet 4.6 into a card on Review

## Backlog (P0 → P2)
- **P1**: Split `App.js` into per-step components
- **P2**: Multilingual Smart Insights (Hindi tip generation)
- **P2**: Persistent chat history in `insights_sessions` collection
- **P2**: File & Media Storage for uploaded documents (currently filenames only)
- **P2**: Stripe processing-fee flow (Emergent sandbox)
- **P3**: Admin/loan-officer portal to browse submitted synthetic data

## Deferred (production phase)
Real KYC, credit bureau, e-sign, KMS, encryption at rest, admin workflows, legal review.

## Definition of Done (met)
Applicant can complete the demo, sign in optionally, dictate long fields, hear review/consent (EN/HI) + receipt, view AI-generated tips streamed live, and retrieve a shareable receipt PDF — all clearly labelled as simulation.
