# TruClaim — Progressive Web App (PWA) Implementation

## Overview
TruClaim is configured as an installable Progressive Web App (PWA) supporting **Google Chrome** and **Microsoft Edge** on Windows while strictly protecting authenticated healthcare and claim data.

## 1. Web App Manifest (`frontend/public/manifest.webmanifest`)
- **Name / Short Name:** `TruClaim`
- **Display Mode:** `standalone` (`start_url: "/"`, `scope: "/"`)
- **Brand Colors:** `theme_color: "#0f213a"` (Midnight Navy), `background_color: "#f6f8fb"` (Light Canvas)
- **Icons (`frontend/public/icons/`):**
  - `icon-192x192.png` (`192x192`, `any`)
  - `icon-512x512.png` (`512x512`, `any`)
  - `icon-maskable-512x512.png` (`512x512`, `maskable` with safe-zone inset)

## 2. Service Worker & Security Boundaries (`frontend/public/sw.js`)
- **Versioned App-Shell Cache:** `truclaim-shell-v1` caches `/offline.html`, `/manifest.webmanifest`, PNG icons, and same-origin static assets (`/assets/`, `/icons/`). Obsolete `truclaim-*` caches are deleted on activation.
- **Strict Non-Caching Policy:** Requests to `/api/*`, non-`GET` requests, cross-origin requests, and requests with an `Authorization` header are **never** cached or intercepted. Logging out or switching accounts cannot expose cached private data.
- **Safe Update Flow:** New Service Worker versions wait until the user clicks **Update Now** in `PWABanner`, which sends `{ type: "SKIP_WAITING" }` and reloads cleanly.

## 3. Offline Experience (`frontend/public/offline.html` & `PWABanner`)
- When offline, navigation requests fall back to `/offline.html`, and an inline `Offline mode` banner appears in `BaseLayout`.
- TruClaim explicitly informs users that live hospitalization claims, investigations, AI Copilot, and backend operations require an active network connection and never simulates offline API success.

## 4. Testing & Verification
- `frontend/src/components/pwa/PWABanner.test.tsx` verifies manifest structure, PNG icon existence, Service Worker `/api/` non-caching rules, offline fallback presence, and install/update UI controls.
- Verify live installation in Chrome/Edge via `npm run build && npm run preview` (served on `http://localhost:4173`, a secure localhost context).
