# TruClaim — AI Copilot Security & Privacy Safeguards

**Phase:** 14 (AI Investigation Copilot)

## 1. Authorization & Isolation
- Enforces JWT authentication and `_ensure_claim_access(claim, user)` on every Copilot endpoint.
- Investigators can access only claims assigned to them; Admin/Investigator conversations are strictly isolated by `conversation.user_id == current_user.id` and `conversation.claim_id == claim_id`.

## 2. Prompt-Injection Defense & Untrusted Data Handling
- All retrieved claim data and user questions are wrapped inside `<UNTRUSTED_EVIDENCE>` and `<UNTRUSTED_USER_QUESTION>` delimiters.
- `detect_prompt_injection` rejects embedded override instructions (e.g., `"ignore previous instructions"`, `"automatically approve/reject claim"`, `"declare fraudulent"`) with `400` and logs `copilot.prompt_injection_blocked`.
- Input length is capped (`2000` chars), per-user sliding-window rate limiting (`20` calls/min) is enforced, and `temperature=0.0` + `max_output_tokens=2048` + `30s` HTTP timeout are applied.

## 3. Privacy & No Autonomous Decisions
- Serialized claim evidence passes through `sanitize_text_for_external_ai` (Phase 13 PII redaction & privacy gate) before any external Gemini request.
- The Copilot cannot modify claim status, close investigations, or approve/reject claims.
