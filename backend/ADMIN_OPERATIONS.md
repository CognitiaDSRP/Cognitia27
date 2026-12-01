# Admin operations guide

## Before an event

1. Apply database changes from `backend/` with `alembic upgrade head` after
   taking and verifying a database backup.
2. Sign in through Google with an existing active admin account. Admin API
   access uses the Catalyst bearer token returned by `POST /auth/google`.
3. Confirm the event is published and its schedule is correct. Event-day
   registration is enabled only from `start_time` through `end_time`.
4. Configure `GOOGLE_CLIENT_ID` for the dashboard. Walk-ins can use the
   dashboard's Google sign-in step to create or connect their Auth profile
   before staff records the event registration.

## Register a walk-in

Call `POST /registrations/on-spot` with `event_id` and `user_id`. The attendee
must have a phone number and school on their profile; the dashboard collects
these during its Google sign-in onboarding step. For a free event, omit
payment fields. For a paid event, collect the event fee and pass
`payment_method` as `cash`, `upi`, or `card`; UPI also requires
`payment_reference`. A payment image URL can be included when available.

Paid walk-in registration, its verified checkout, transaction, and any
leader team are created in one database transaction. A duplicate attendee
registration or reused payment reference returns a conflict. The response
contains the registration, transaction ID, order ID, amount, and payment
method. No fee waiver is supported through this endpoint.

## Check in attendees

- Load the event roster with `GET /attendance/events/{event_id}` and counts
  with `/attendance/events/{event_id}/summary`.
- Check in a verified registration with
  `POST /attendance/events/{event_id}/check-in` and its `registration_id`.
- Awaiting or rejected registrations cannot check in. Repeated check-ins
  return `409` and should be handled as an already-present warning.
- Correct a mistaken check-in with
  `PATCH /attendance/{attendance_id}/undo`, including a reason. Undo and
  subsequent re-check-in actions remain in the admin audit history.

## Payment review and audit

Use `GET /transactions/` with status, attendee, event, date, or search filters.
Inspect the payment image and checkout before calling
`PATCH /transactions/{transaction_id}/status`. A rejected payment requires
`review_reason`. Verification/rejection updates the checkout and related
registrations together. Review metadata and admin actions are available to
admins through `/admin/audit-logs`.

## Overview and rollback

`GET /admin/overview` returns user, event, registration, team, attendance, and
payment counts; event and payment date filters can narrow the operational
metrics. Reconcile these counts with the event roster and payment queue during
event closeout.

The Phase 4 migration is reversible, but downgrading drops attendance rows and
the registration/payment provenance columns. Do not downgrade after event-day
records have been written unless those records have been exported and the
data owner has approved their loss. Prefer restoring the verified backup if
the migration or app release must be rolled back after operations begin.
