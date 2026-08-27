# LendSwift Loan Application Demo

## Original problem statement
Build a professional responsive web-based loan application demo with an eight-step conditional form, validation, local draft recovery, deterministic mock verification, mock document upload, signature capture, review/edit, affordability estimate, consent, and a realistic simulated receipt. Clearly label the experience as a demo and never imply a real loan decision or transmission.

## Product decisions
- Loan types: Personal, Home, and Business.
- Verification outcomes: deterministic Success, Failure, Timeout, and Already verified controls.
- Data: blank start with an optional synthetic sample-data loader.
- Persistence: synthetic submissions stored in MongoDB for the demo audit/receipt experience.
- Branding: text-based LendSwift identity with a professional colorful fintech visual system.

## Architecture
- React frontend using the existing CRA setup, localStorage draft state, responsive CSS, Lucide icons, and the configured external backend URL.
- FastAPI backend with `/api/mock/verify` and `/api/applications` simulation endpoints.
- MongoDB stores only synthetic application records; MongoDB `_id` is never returned in API responses.
- Browser data is explicitly synthetic and not presented as secure production identity storage.

## Personas
- Primary: a prospective applicant exploring a Personal, Home, or Business loan.
- Secondary: a portfolio reviewer or QA tester reproducing success and failure paths.

## Core requirements
- Demo / Simulation warning visible throughout the experience.
- Eight logical wizard steps with conditional Additional person step for Business or amounts at/above ₹15,00,000.
- Accessible validation, field limits, INR-friendly amounts, autosave, expiry-aware draft recovery, edit actions, loading/error states, and duplicate-submit protection.
- Deterministic mock verification, strict PDF/JPG/PNG upload checks, typed signature fallback, affordability estimate, consent version, receipt reference, print action, and restart flow.

## Implemented (2026-08-27)
- Replaced starter screen with complete LendSwift wizard and responsive desktop/mobile UI.
- Added FastAPI mock verification and synthetic MongoDB application persistence with duplicate idempotency behavior.
- Added sample data loader, draft restore/discard, conditional branching, validation, upload recovery, signature preview, review sections, consent, receipt, print, and new-demo reset.
- Verified with production build, JavaScript/Python lint, API regression testing, exact browser receipt flow, and mobile overflow testing.

## Prioritized backlog
### P0
- None remaining for the demo definition of done.

### P1
- Add an atomic server-side idempotency key/index strategy if concurrent demo submissions become a test requirement.
- Add component/unit test coverage around the validation state machine.

### P2
- Add a richer canvas signature capture for touch and pointer input.
- Add downloadable PDF summary styling.
- Add a demo event timeline for portfolio reviewers.

## Deferred production phase
- Real authentication, cross-device resume, real identity/credit verification, secure object storage, encryption/key management, malware scanning, e-sign provider, underwriting/admin operations, notifications, payments, legal review, and regulated lending disclosures.