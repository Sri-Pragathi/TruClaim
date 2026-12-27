# TruClaim — Notifications, Alerts & Real-Time Intelligence (Phase 19)

## Overview
Phase 19 extends TruClaim's `Notification` model and APIs into an intelligent, role-scoped, deduplicated notification and real-time alert system.

## Data Model Extensions (`6e5625be8433`)
- `investigation_id`: Optional foreign key (`fk_notifications_investigation_id`) linking alerts directly to investigations.
- `severity`: Enforced via `ck_notifications_severity_valid` (`Critical`, `High`, `Medium`, `Low`, `Informational`).
- `target_url`: Deep-link path (e.g., `/claims/<id>`, `/investigations/<id>`, `/network`).
- `dedup_key`: Per-recipient deduplication key preventing duplicate active alerts when detection or workflow events are retried.
- `is_dismissed`: Soft-dismissal flag preserving historical auditability.

## Event Triggers & Noise Suppression
- **Risk Detection (`detection_service.py`)**: Emits alerts only for `High` and `Critical` claim risk assessments; `Low` and `Medium` rule evaluations are suppressed to prevent notification fatigue.
- **Document Intelligence (`document_service.py`)**: Emits alerts when cross-document comparison identifies inconsistencies.
- **Graph Network Analysis (`graph_service.py`)**: Notifies active Admins when a graph run produces `High` or `Critical` cluster leads.
- **Investigation & Evidence Workflow (`investigation_service.py`)**: Emits assignment, reassignment, status, evidence, and finding notifications scoped to authorized recipients.

## Real-Time Delivery & Frontend Notification Centre
- `GET /api/v1/notifications/stream` provides an authenticated `text/event-stream` SSE snapshot scoped to `g.current_user`, with automatic polling fallback in `notificationService.ts`.
- `NotificationBell` in `BaseLayout` displays the live unread badge and quick dropdown.
- `NotificationsPage` (`/notifications`) provides All/Unread/Read tabs, severity filtering, pagination, mark-read, mark-all-read, soft dismiss, and record navigation.
