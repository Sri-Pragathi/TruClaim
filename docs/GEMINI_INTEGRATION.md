# TruClaim — Google Gemini Integration

**Phase:** 13 (Document Intelligence)
**Adapter:** `backend/app/services/ai/gemini_provider.py` (`GeminiProvider`)

## 1. Configuration & Security
- Uses the official **`google-genai`** Python SDK (`google-genai==3.12.0`).
- Reads `GEMINI_API_KEY` and `GEMINI_MODEL` (default `gemini-3.6-flash`) exclusively from backend environment variables (`backend/.env`, gitignored).
- Never hardcodes API keys, never exposes keys to frontend code, and never logs or prints keys in exceptions.
- Automated tests mock `GeminiProvider.extract_structured_document` and never make paid external API calls.

## 2. Error Handling & Replaceability
- `GeminiProvider` encapsulates all SDK calls, enforcing HTTP timeouts (`30,000 ms`), `temperature=0.0`, Pydantic `StructuredDocumentExtraction` validation, and safe `AIProviderError` mapping for missing keys (`503`), rate limits (`429`), and timeouts (`504`).
- Swapping models requires only updating `GEMINI_MODEL` in `backend/.env`.
