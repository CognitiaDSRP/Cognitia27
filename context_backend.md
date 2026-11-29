# Backend context for frontend development

This document summarizes the backend contract currently implemented in `backend/app`. Use the live OpenAPI document (`/docs`) as the final source of truth if it differs from this guide.

## Running and API base

- FastAPI application: `backend/app/main.py`; title `Catalyst API`.
- Local Docker profile: `docker compose --profile local up --build backend-local`.
- Hosted Supabase profile: `docker compose --profile supabase up --build backend-supabase`.
- Both expose port `8000`; base URL is usually `http://localhost:8000` in local development.
- `GET /` is a public health response: `{ "message": "Catalyst API is running" }`.
- Swagger UI: `/docs`; OpenAPI JSON: `/openapi.json`.
- CORS origins come from comma-separated `CORS_ORIGINS` in the selected backend env file.

## Authentication

### Login

`POST /auth/google` is public. Send a Google **ID token** (not an access token):

```json
{ "id_token": "<google-id-token>" }
```

Success returns `200`:

```json
{
  "access_token": "<catalyst-jwt>",
  "token_type": "bearer",
  "user": {
    "id": "<uuid>", "uid": "<google-sub>", "email": "person@example.com",
    "first_name": "First", "last_name": "Last", "phone_number": null,
    "school_name": null, "role": "user", "account_status": "active"
  }
}
```

The backend validates the ID token audience against `GOOGLE_CLIENT_ID`, exchanges it through Supabase Auth, and issues its own Catalyst JWT. Store the Catalyst `access_token`; send it on protected requests as `Authorization: Bearer <access_token>`. Do not send the Google ID token as the API bearer token.

`GET /auth/me` returns the caller's private user object.

### Authorization and errors

- Public endpoints are identified below.
- Authenticated endpoints require a valid Catalyst bearer token.
- Admin-only endpoints require `user.role == "admin"`.
- Common status codes: `401` missing/invalid auth, `403` authenticated but not permitted, `404` missing resource, `409` business/uniqueness conflict, `422` invalid body/query, `500` server configuration or unexpected error. FastAPI validation errors generally include a `detail` array.
- User profiles use `phone_number` in the API, while some internal model code calls the property `phone`.

## Endpoint map

`{id}`/`{uuid}` below are path parameters. List endpoints typically accept `limit` (default 20, max 100) and `offset` (default 0), unless stated otherwise.

| Area | Method and path | Access | Frontend notes |
|---|---|---|---|
| Users | `GET /users/me` | Authenticated | Private profile |
| Users | `PATCH /users/me` | Authenticated | Body: `{ "phone_number": "10 digits", "school_name": "..." }`; both required |
| Users | `GET /users/` | Admin | Paginated private user list |
| Users | `GET /users/{user_id}` | Authenticated | Self/admin gets private profile; other users get public profile |
| Users | `PATCH /users/{user_id}/role` | Admin | Body `{ "role": "user" | "admin" }` |
| Users | `DELETE /users/{user_id}` | Admin | `204`; can return `409` if related data exists |
| Events | `GET /events/`, `GET /events/{event_id}` | Public | List supports category/status filters and pagination; response includes fees, schedule, registration window, team sizes, links |
| Events | `POST /events/`, `PATCH /events/{event_id}`, `DELETE /events/{event_id}` | Admin | Event create/update fields are in `backend/app/schemas/event.py`; published events require event and registration dates |
| Registration | `POST /registrations/` | Authenticated | Body `{ "event_id": 1 }`; caller is inferred from JWT; paid events must use checkout |
| Registration | `GET /registrations/` | Authenticated | Admin sees all; user sees own; optional `event_id`, pagination |
| Registration | `GET /registrations/me` | Authenticated | Convenience response includes event name/category/status and optional team data |
| Registration | `GET /registrations/{registration_id}`, `DELETE /registrations/{registration_id}` | Owner/admin | Deletion may be blocked by team-size/leader rules |
| Teams | `POST /teams/` | Authenticated | Body `{ "event_id": 1, "name": "Team" }`; caller must be registered; caller becomes leader |
| Teams | `POST /teams/join` | Authenticated | Body `{ "join_code": "7-char-code" }` |
| Teams | `GET /teams/me` | Authenticated | Teams led by caller |
| Teams | `GET /teams/` | Admin | Optional event filter and pagination |
| Teams | `GET /teams/{team_id}` | Member/admin | Returns computed member list/count, size limits and validity |
| Teams | `PATCH /teams/{team_id}`, `PATCH /teams/{team_id}/leader` | Leader/admin | Rename or transfer leadership to an existing member |
| Teams | `DELETE /teams/{team_id}`, `DELETE /teams/{team_id}/members/{user_id}` | Leader/admin or self per route | Team-size and leader transfer constraints apply |
| Team info | `GET /team-members/get_members_of_a_team/{team_id}` | Authenticated | Members of a team |
| Team info | `GET /team-members/get_team_info_of_a_user/{user_id}` | Owner/admin | Membership records for user |
| Facilities | `GET /facility/`, `GET /facility/{facility_id}` | Public | Facility catalog |
| Facilities | `POST /facility/`, `PATCH /facility/{facility_id}`, `DELETE /facility/{facility_id}` | Admin | Create/update/delete facility |
| Availed facilities | `POST /facility-availed/` | Authenticated | Body `{ "facility_id": 1 }`; user ID is inferred for non-admin |
| Availed facilities | `GET /facility-availed/`, `GET /facility-availed/{record_id}`, `DELETE /facility-availed/{record_id}` | Authenticated | Admin list is global; user list is own; get/delete owner or admin |
| Transactions | `POST /transactions/checkout` | Authenticated | Start checkout; body `{ "event_ids": [1], "team_names": {"1":"Team"} }` |
| Transactions | `POST /transactions/submit` | Authenticated | Submit payment proof for the caller's checkout |
| Transactions | `POST /transactions/external-submit` | Service API key | For trusted payment form/service only, not normal browser use |
| Transactions | `GET /transactions/`, `GET /transactions/me`, `GET /transactions/{transaction_id}` | Authenticated | Admin sees all in list; users see own; transaction response below |
| Transactions | `PATCH /transactions/{transaction_id}/status` | Admin | Body `{ "order_status": "pending" | "verified" | "rejected" }` |

## Payment flow

1. Call `POST /transactions/checkout` with event IDs and optional team names. The response includes `order_id`, total `amount`, user/contact summary, event summary, currency, and optional `form_url`.
2. Collect payment and a screenshot URL. Call `POST /transactions/submit` with:

   ```json
   {
     "order_id": "CAT-...",
     "amount": 500.00,
     "utr": "bank-reference-number",
     "payment_image_url": "https://..."
   }
   ```

   `amount` must match checkout total; `utr` is unique; `payment_image_url` must be a URL. The checkout creates registrations and any leader teams; transaction status starts as `awaiting_verification`.
3. Admin reviews the payment with `PATCH /transactions/{id}/status`. Valid statuses are `pending`, `verified`, `rejected`. Verification updates related registrations and checkout state.

`TransactionResponse` fields: `transaction_id`, `user_id` (UUID), `amount`, `utr`, `payment_image_url`, `order_id`, `order_status`, and `timestamp`.

Google Drive/Sheets mirroring happens server-side after payment submission. The frontend should not call Google APIs or handle Drive OAuth credentials. The Drive folder is based on the user's `university_id`.

## Frontend implementation notes

- Derive `user_id` from the JWT; do not send it for self-service registration, checkout, or facility claims unless an admin workflow explicitly permits it.
- Use event fee/status/registration dates from the API; backend validation remains authoritative and may reject an event that closed between rendering and submission.
- A registration and a team are different resources. Team endpoints require existing event registration.
- Treat `409` as a user-actionable conflict (already registered, UTR used, full team, invalid state); show backend `detail` when safe.
- Avoid assuming every nullable URL/date/profile field is populated.
- Some legacy routes are deprecated/hidden from OpenAPI. Prefer the documented routes above and confirm against `/docs`.

## Source files

- Router registration: `backend/app/main.py`
- Route handlers: `backend/app/api/routes/`
- Request/response contracts: `backend/app/schemas/`
- Auth dependencies: `backend/app/api/deps.py` and `backend/app/core/auth.py`
