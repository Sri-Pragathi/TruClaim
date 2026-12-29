# TruClaim — Known Issues & Limitations (Phase 24)

## 1. Remaining `npm audit --omit=dev` Advisories (`react-router`)
- Upgrading `react-router-dom` to `6.30.6` resolved the `@remix-run/router` advisories, leaving **1 high** and **1 moderate** advisory in `react-router` (`6.0.0 - 7.18.2`, requiring a breaking major upgrade to `react-router-dom@7.18.8`).
- Mitigation: TruClaim is a client-side SPA without SSR hydration and uses static internal `<Link>`/`navigate()` targets rather than untrusted external redirect URLs.

## 2. `pip-audit` Not Installed in Local `.venv`
- `pip check` passed (`No broken requirements found.`), while `pip-audit` is not installed in the local virtual environment.

## 3. Live Gemini API & Headless Browser E2E
- Automated CI/test suites mock `GeminiProvider` calls to avoid external network dependency and key usage; live Gemini connectivity was verified separately during pre-Phase 13 setup.
- Automated frontend tests use Vitest + `jsdom` rather than a live Chromium/Playwright browser runner.
