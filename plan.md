# Admin Dashboard Implementation Plan

## Initial API inventory (before dashboard work)

The repository contains a FastAPI backend and database migrations, with a same-origin admin interface at `/dashboard`. The API is mounted from `backend/app/main.py`; its OpenAPI document at `/docs` is the runtime contract.

| Dashboard need | Existing support | Gaps to address |
|---|---|---|
| Admin access | Google login at `POST /auth/google`; `GET /auth/me`; `get_current_user` and `require_admin` enforce active admin accounts. | Admin role is editable at `PATCH /users/{user_id}/role`; protect against demoting/deleting the last active admin and add audit records for privileged changes. |
| User management | Admin paginated list `GET /users/`; admin details `GET /users/{user_id}`; role update; delete. User fields include email, phone, university ID, school, role and account status. | No admin create/update profile endpoint or account-status endpoint. User hard deletion is restricted when registrations, teams, transactions or facility records refer to the user. User creation also needs a defined Supabase Auth identity/provisioning flow. |
| Team management | Admin list/filter `GET /teams/`; detail `GET /teams/{team_id}`; rename, transfer leader, remove member, delete. Team responses include event, leader, members, count and size validity. | No admin create-team or direct add-member route. Current team creation and joining are participant workflows. Membership changes must preserve event registration and min/max team size rules. |
| Transactions | Admin list/filter `GET /transactions/`; detail `GET /transactions/{transaction_id}`; review status with `PATCH /transactions/{transaction_id}/status`. `verify_payment` updates checkout and associated registrations in one database workflow. | Add review metadata (reviewer, time, reason), search/filter/pagination needs, and avoid arbitrary transaction deletion because financial records are linked to registrations/checkouts. |
| Events and registrations | Admin event create/update/delete; event list/detail are public. Admin can list registrations and read individual registrations; delete currently works for owner/admin and applies team-leader/minimum-size checks. | No admin registration status update or create-for-another-user route. Event deletion is blocked when registration/team records exist. |
| Attendance | No attendance, check-in, or event-day scan endpoint/model/migration found. | Add event attendance records and admin check-in/out or one-step check-in, with duplicate protection and audit data. |
| On-spot registration | Existing `POST /registrations/` is self-service only, requires active registration window and a complete profile; paid registration must go through checkout. `POST /transactions/checkout` + `/submit` supports online payment submission. | Admin-assisted registration is not supported, nor is a safe walk-in payment mode/override. Define whether staff can register existing users only or also provision new attendees, and whether payment is collected externally, waived, or recorded on-site. |

## Data integrity and cascade policy

The current schema uses deliberate restrictions in important places: registration-to-user/event, team-to-user/event, transaction-to-user, and team-membership-to-user are `RESTRICT`; team-to-membership is `CASCADE`; checkout-to-user is `CASCADE`. Consequently, deleting an event or user with operational history is expected to fail rather than silently erase records. The API already converts some of these conflicts to `409` responses.

The dashboard must treat these as explicit lifecycle rules, not implement broad cascading hard deletes. Prefer deactivation/archiving for users, teams, and events. Where hard deletion is required, define and test each dependent-row behavior, execute it in one transaction, preserve financial/audit history, and return a clear conflict when deletion is not permitted. Registration removal must continue to enforce team leadership and size invariants. Any new attendance rows should be unique per event/registration (or event/user if registration is optional); deleting a registration should remove or retain attendance according to the final audit-retention policy.

## Phased execution

### Phase 0 — Confirm product rules and dashboard foundation

**Implementation status (2026-11-30):** A lightweight HTML/CSS/JavaScript dashboard is served by FastAPI at `/dashboard`. It uses Catalyst JWTs and the configured Google Identity Services client. It includes user lifecycle, team management, payment review, registrations, attendance, on-spot registration, overview metrics, and audit history. Walk-ins can complete Google sign-in and profile details before staff registers them.

- [x] Use a same-origin HTML/CSS/JavaScript page served at `/dashboard`.
- [x] Provision walk-ins through standard Google authentication; record on-site fees as cash, UPI, or card, with no fee-waiver path.
- [x] Track event-level attendance and retain correction history; use restrictive relationships where attendance exists.
- [x] Apply active-admin authorization, Catalyst bearer tokens, API error handling, search/filter controls, and admin audit history.

**Exit criteria:** approved workflows and endpoint contracts, plus a runnable dashboard shell with admin-only navigation.

### Phase 1 — Admin security and user lifecycle API

**Implementation status (2026-11-30):** Backend API and dashboard screens are implemented. The user list filters by role/status and searches email, name, or university ID; admins can create a profile for an existing Supabase Auth UUID, edit profile fields, activate/deactivate, change role, and delete when relationships allow. User lifecycle changes are audited. Last active admin demotion, deactivation, and deletion are blocked.

- [x] Add admin profile create/update and account activation/deactivation APIs; keep role changes separately protected.
- [x] Use Google Auth for new attendee identity creation; do not create an orphaned profile.
- [x] Protect the last active admin and audit lifecycle changes.
- [x] Build user search, edit, deactivate/reactivate, role change, and guarded delete screens.
- [x] Prefer deactivation; surface relationship conflicts for hard deletes.

**Exit criteria:** admins can manage profile and access lifecycle without bypassing Supabase identity or referential integrity.

### Phase 2 — Teams and registration operations

**Implementation status (2026-11-30):** Backend workflows and dashboard screens are implemented. Admins can register an existing active attendee for an open free event, create a team for a registered attendee, and manage membership. Registration and membership changes enforce event registration state, active accounts, one team per attendee per event, team capacity, and atomic commit/rollback. Paid registrations still use checkout.

- Add admin workflows/API for creating teams and managing membership, with registration eligibility, leader transfer, max/min size and duplicate membership checks in a single transaction.
- Add admin registration creation for an existing attendee, including event eligibility checks and a clear path for paid/free registrations.
- Improve registration search/detail and provide contextual links between attendee, event, registration, team and payment.
- Build team and registration management views with confirmation and conflict feedback.

**Exit criteria:** authorized staff can correct registrations and team composition while all business invariants remain enforced.

### Phase 3 — Transaction verification

**Implementation status (2026-11-30):** Review workflow and dashboard queue are implemented. Transaction filters include status, attendee, event, submission time and text search. Responses include reviewer, review time and reason; rejections require a reason. The locked `verify_payment` flow updates checkout and registrations together, and decisions are audited. Repeated current statuses are idempotent.

- Build a review queue for `awaiting_verification`/`pending`, filters by status/date/event/attendee and transaction detail with payment proof.
- Add review reason and reviewer/timestamp audit metadata; preserve status transition rules and use the existing verification service so checkout and registration statuses stay synchronized.
- Ensure retry/idempotency and concurrent review handling are clear; keep financial transaction rows immutable except for allowed status/review metadata.

**Exit criteria:** admins can verify/reject payments and see the resulting registration state and a traceable decision history.

### Phase 4 — Event attendance and on-spot registration

**Implementation status (2026-11-30):** Event-level attendance and on-spot registration are implemented in the API and dashboard. Check-in requires a verified registration, is unique per registration, and can be undone with a reason; registration deletion is blocked once attendance exists. Roster, summary, and CSV export are available. On-spot registration is limited to the event schedule. Paid registrations collect cash/UPI/card and atomically create a verified checkout and transaction; free events collect no payment. Walk-ins use Google sign-in onboarding. The event-day interface requires network access and uses manual attendee lookup; QR scanning is not implemented.

- Add attendance table/model/migration and admin APIs for event roster, check-in, undo/correction, duplicate prevention, and attendance export. Decide whether attendance is per event or per session before schema creation.
- Add an event-day registration workflow: find an existing attendee or provision one through the agreed identity process; choose event/team; record payment disposition; create registration and related team/member rows atomically.
- Support an operator-friendly lookup/QR or code scan if the event has a suitable attendee identifier; include manual fallback and duplicate warnings.
- Add event-day mode with roster counts, registration status, attendance status and clear offline/network error behavior.

**Exit criteria:** staff can register an attendee at the venue and check them in without bypassing payment, registration, or team rules.

### Phase 5 — Dashboard overview, hardening, and rollout

**Implementation status (2026-11-30):** Overview metrics, filterable audit history, dashboard, and `backend/ADMIN_OPERATIONS.md` are implemented. Operational routes require an active admin. Production migration and staging rehearsal remain pending because no target database was available in this workspace.

- Add overview metrics for attendees, registrations, teams, attendance and payment queue, with source definitions and date/event filters.
- Review all admin endpoints for authorization, input validation, safe errors, transactional behavior and audit coverage.
- Verify referential actions and concurrency-sensitive workflows against the target PostgreSQL/Supabase schema; validate API contracts in `/docs`.
- Deploy behind admin authorization, seed/confirm initial administrators, and provide a short operator guide and rollback procedure.

**Exit criteria:** the end-to-end admin workflow is usable in a staging event rehearsal and operational ownership is documented.

## Suggested execution order

Phases 0–5 are implemented in the backend and same-origin dashboard. Apply the migrations and rehearse the workflows in staging before production use.
