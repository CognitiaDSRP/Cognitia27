# Database migration and API setup

The backend remains PostgreSQL/SQLAlchemy with Alembic. The new migration is a
forward data migration from the repository's old integer-user schema. It does
not drop facility or facility-availing records.

## Before upgrading

1. Take a verified database backup and rehearse the migration on a restored
   staging copy.
2. Configure `DATABASE_URL` to the server-side Supabase PostgreSQL database
   (never the browser's anon key) and configure `SUPABASE_URL` plus
   `SUPABASE_JWT_SECRET`.
3. Every old user must already have a Supabase Auth user with the same email as
   the old `unstop_email`. The migration stops without changing the schema if
   `auth.users` is unavailable or any user cannot be matched. Resolve identity
   mappings first; do not delete unmatched records to make the migration pass.
4. Run `alembic upgrade head` from `backend/` on staging, verify registrations,
   transaction history and facility records, then repeat against production
   during a maintenance window with a fresh backup.

The conversion of legacy integer user IDs to Supabase UUIDs is intentionally
irreversible by downgrade. Roll back by restoring the pre-migration backup.
Legacy payments receive `LEGACY-<id>` order IDs and remain awaiting
verification; old registration records are retained with `verified` status.

The server database connection must have the rights needed for its atomic
workflow and should be a private owner/service connection. RLS policies are
installed for Supabase client access; no service credential belongs in the
frontend. Authentication accepts Supabase HS256 bearer tokens. Configure the
legacy project JWT signing secret for this verifier; asymmetric signing keys
are not currently supported.

## Environment

- `DATABASE_URL`: PostgreSQL connection string for the private backend.
- `SUPABASE_URL`: Supabase project URL; validates JWT issuer when configured.
- `SUPABASE_JWT_SECRET`: private HS256 signing secret.
- `PAYMENT_VERIFIER_IDS`: comma-separated auth UUIDs allowed to verify/reject
  payments and administer event definitions.
- `PAYMENT_FORM_SECRET`: shared secret held only by the Apps Script/Go callback
  service for `POST /transactions/external-submit`.
- `PAYMENT_FORM_URL`: optional external form URL returned during checkout.

## API endpoints

- `GET /users/me`, `PATCH /users/me`: authenticated profile access/update.
- `GET /events`, `GET /events/{event_id}`: public event browsing.
- `POST /events`, `PATCH /events/{event_id}`, `DELETE /events/{event_id}`:
  verifier/admin only.
- `POST /transactions/checkout`: authenticated server-priced checkout creation.
- `POST /transactions/submit`: authenticated payment submission.
- `POST /transactions/external-submit`: trusted form-service callback using
  `X-Payment-Form-Secret`.
- `GET /transactions/me`: authenticated user's payment history.
- `PATCH /transactions/orders/{order_id}/verify`: verifier-only verify/reject.
- `GET /registrations/me`: registrations and leader-only team join codes.
- `GET /teams/me`, `PATCH /teams/{team_id}`: leader-owned team lookup/rename.
- `POST /team-members/join`: authenticated join-code workflow.

Registration records for rejected payments remain in history with `rejected`
status; they are not silently deleted. The current workflow does not permit a
new checkout for an event while that rejected registration exists, so an
administrator must resolve such cases before the user retries.
