# TruClaim — AI Copilot API Reference

**Phase:** 14 (AI Investigation Copilot)
**Base Prefix:** `/api/v1/claims/<claim_id>/copilot`

- `GET /conversations` — List non-archived Copilot conversations owned by the current user for `<claim_id>`.
- `POST /conversations` — Create a new claim-scoped Copilot conversation (`copilot.conversation_created`).
- `GET /conversations/<conv_id>` — Retrieve conversation messages (enforces `user_id` ownership and claim access).
- `DELETE /conversations/<conv_id>` — Archive a conversation owned by the current user.
- `POST /conversations/<conv_id>/messages` — Send a question, enforce prompt-injection & privacy gates, invoke Gemini, validate citations, and persist messages (`copilot.message_sent`).
- `GET /suggestions` — Return suggested investigation questions tailored to the claim's actual signals, ML anomalies, graph findings, and document gaps.
- `POST /summary` — Generate a 3-part structured investigation summary (`copilot.summary_generated`).
