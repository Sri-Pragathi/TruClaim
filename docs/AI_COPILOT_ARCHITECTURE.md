# TruClaim — AI Investigation Copilot Architecture

**Phase:** 14 (AI Investigation Copilot)
**Backend Modules:** `backend/app/services/copilot_grounding.py`, `backend/app/services/copilot_service.py`, `backend/app/services/ai/copilot_schemas.py`, `backend/app/api/copilot.py`
**Frontend Module:** `frontend/src/components/copilot/FloatingCopilotAssistant.tsx` (Floating AI Copilot — Option B)

## 1. Overview
The TruClaim AI Investigation Copilot provides retrieval-grounded, claim-scoped investigative assistance using the existing `GeminiProvider` (`google-genai`, `GEMINI_MODEL`). Every response strictly separates **Verified Facts**, **AI-Generated Hypotheses**, and **Recommendations**, and never executes autonomous claim decisions.

## 2. Database Persistence
- `CopilotConversation` (`copilot_conversations`): Scoped to `(user_id, claim_id, investigation_id)` with archiving support.
- `CopilotMessage` (`copilot_messages`): Stores `user` questions and `assistant` structured JSON responses (`citations_validated`, `model_name`).
- Alembic migration: `c924e9c04f0d_phase_14_ai_investigation_copilot.py`.

## 3. Known Limitations
- Copilot outputs depend on uploaded documents, rule/ML evaluations, and graph runs currently persisted for the claim; missing evaluations are surfaced in `evidence_gaps`.
- Automated tests mock Gemini responses; live Gemini calls require a valid `GEMINI_API_KEY` in `backend/.env`.
