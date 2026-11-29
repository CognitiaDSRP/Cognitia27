# Database migration and API setup

The backend remains PostgreSQL/SQLAlchemy with Alembic. The checkout migration
is a forward data migration from the former integer-user schema. It preserves
facility and facility-availing records.

## Before upgrading

1. Take a verified database backup and rehearse the migration on a restored
   staging copy.
2. Configure `DATABASE_URL` for the private Supabase PostgreSQL database,
   plus `SUPABASE_URL` and `SUPABASE_ANON_KEY` for Google sign-in.
3. Every legacy user must have a matching `auth.users` account by the legacy
   `unstop_email`. The migration stops if the Auth schema is unavailable or
   any legacy identity cannot be matched. Resolve mappings first; do not delete
   unmatched records to force the migration through.
4. Run `alembic upgrade head` from `backend/` on staging and verify profiles,
   registrations, transactions and facility bookings. Repeat in production
   during a maintenance window with a fresh backup.

The UUID identity conversion is intentionally irreversible by downgrade.
Restore a pre-migration backup to roll back. Legacy payments receive
`LEGACY-<id>` order IDs and remain awaiting verification. Existing event
registrations are retained as verified. The migration creates the `uid`,
`role`, and `account_status` fields required by the role-based API.

## Environment

- `DATABASE_URL`: private PostgreSQL connection string.
- `SUPABASE_URL`, `SUPABASE_ANON_KEY`: Supabase Google sign-in exchange.
- `GOOGLE_CLIENT_ID`: accepted Google ID-token audience.
- `JWT_SECRET`, `JWT_ALGORITHM=HS256`, `ACCESS_TOKEN_EXPIRE_MINUTES`:
  Catalyst bearer-token signing settings.
- `SERVICE_API_KEY`: high-entropy shared key held only by the external form
  service for transaction polling and callbacks.
- `CORS_ORIGINS`: comma-separated browser origins.
- `PAYMENT_FORM_URL`: optional external form URL returned by checkout.

Google ID tokens are verified by Google Auth and exchanged with Supabase Auth;
the backend then issues a Catalyst JWT. User roles and account status are read
from PostgreSQL for each authenticated request. Never place database, JWT,
service API, or Supabase service-role credentials in frontend code.

Admins can be promoted by an existing admin at `PATCH /users/{user_id}/role`
or with `python scripts/create_admin.py <email>` from `backend/` after the user
has signed in once.

## API endpoints

- `GET /`: public health check.
- `POST /auth/google`: public Google sign-in; `GET /auth/me`: current user.
- `GET/PATCH /users/me`: own profile.
- `GET /users/`: admin, paginated, optional role/account-status/search filters.
- `POST /users/`: admin creates a profile for an existing Supabase Auth UUID (the database Auth foreign key rejects unknown identities); role is always `user`.
- `GET /users/{user_id}`: own/admin private profile; other users' public profile.
- `PATCH /users/{user_id}`: admin profile edits; `PATCH /users/{user_id}/status`: admin activates/deactivates; `PATCH /users/{user_id}/role`: admin role changes; `DELETE /users/{user_id}`: guarded admin hard delete.
- Admin user lifecycle actions write actor, target, action, changed field names and timestamp to `admin_audit_logs`; profile field values are not copied into the audit log. The last active admin cannot be demoted, deactivated, or deleted.
- `GET /admin/overview`: admin dashboard counts; optional event and transaction date filters. `GET /admin/audit-logs`: admin-only, filterable audit history.
- `/dashboard`: same-origin admin interface for users, teams, payment review, registrations, attendance, on-spot registration, overview and audit history. Google Identity Services requires `GOOGLE_CLIENT_ID`.
- `GET /events/`, `GET /events/{event_id}`: public, paginated/filterable list
  and event detail.
- `POST/PATCH/DELETE /events/` and `/events/{event_id}`: admin only.
- `POST /registrations/`: authenticated, complete profile, free events only;
  paid events use checkout. `POST /registrations/admin`: admin registers an
  existing active attendee for an open free event; paid registrations continue
  through the attendee checkout flow. `GET /registrations/` lists own or
  admin-filtered registrations, with event/status/user filters. `GET/DELETE
  /registrations/{registration_id}` is owner/admin.
- `POST /registrations/on-spot`: admin registers an existing active attendee
  while the published event is in progress. Free events record no payment;
  paid events require cash, UPI or card collection and create a verified
  checkout/transaction in the same database transaction. UPI requires a
  reference. The dashboard can onboard a walk-in through Google sign-in before
  submitting the registration; the API itself accepts an existing active
  profile ID.
- `GET /attendance/events/{event_id}`, `/summary`, and `/export`: admin event roster, counts, and CSV export.
  `POST /attendance/events/{event_id}/check-in` checks in a verified registration; `PATCH /attendance/{attendance_id}/undo` requires a reason.
  Attendance is one record per event registration and retains correction
  history; registrations with attendance cannot be hard-deleted.
- `POST /transactions/checkout`, `POST /transactions/submit` (also
  `POST /transactions/`): authenticated checkout and payment submission.
- `POST /transactions/external-submit`, `GET /transactions/service/pending`,
  `PATCH /transactions/service/{transaction_id}`: `X-API-Key` required.
- `GET /transactions/`, `GET /transactions/{transaction_id}`: own or
  admin-visible history. The list supports status, attendee, event, timestamp
  range and free-text filters. `PATCH /transactions/{transaction_id}/status`:
  admin review; rejected payments require `review_reason`. Responses include
  reviewer, review time and reason. Admin decisions are written to the audit log.
- `POST /teams/`, `POST /teams/join`: authenticated team create/join.
- `POST /teams/admin`: admin creates a team for an already registered active
  attendee. `POST /teams/{team_id}/members`: admin adds an already registered
  active attendee, subject to one-team-per-event and event max-size rules.
- `GET /teams/`: admin; `GET /teams/{team_id}`: member/admin (join code is
  hidden from unrelated users); `GET /teams/me`: leader teams.
- `PATCH /teams/{team_id}/leader`: leader/admin; `PATCH /teams/{team_id}`:
  leader/admin rename; `DELETE /teams/{team_id}`: leader/admin;
  `DELETE /teams/{team_id}/members/{user_id}`: self, leader, or admin.
- `GET /team-members/get_members_of_a_team/{team_id}` and
  `GET /team-members/get_team_info_of_a_user/{user_id}`: authenticated with
  user lookup restricted to self/admin. `GET /team-members/` is hidden/admin.
- `GET /facility/`, `GET /facility/{facility_id}`: public.
  `POST/PATCH /facility/` and `/facility/{facility_id}`: admin;
  `DELETE /facility/{facility_id}`: hidden/admin.
- `POST/GET /facility-availed/`, `GET/DELETE /facility-availed/{record_id}`:
  authenticated owner/admin, with admin-only cross-user access.

Rejected payment registrations remain in history with `rejected` status. They
are not silently deleted; an administrator must resolve them before the user
can retry that event.
