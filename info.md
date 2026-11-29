# Catalyst Backend API (`v2.0.0`) — Complete Endpoints, Auth & Permissions Guide

This document is the complete reference for all **Catalyst Techfest Backend** endpoints, authentication mechanisms, role/ownership permissions, request/response schemas, business rules, and status codes.

---

## 1. Authentication & Authorization Overview

### 1.1 Auth Mechanisms

| Mechanism | Header / Input | Used By | Where Verified |
| :--- | :--- | :--- | :--- |
| **Google OAuth2 ID Token** | JSON body `{ "id_token": "..." }` on `POST /auth/google` | Frontend / Mobile login | `verify_google_token()` in `backend/app/core/security.py` |
| **Catalyst JWT (Bearer)** | `Authorization: Bearer <access_token>` | All authenticated user & admin routes | `get_current_user()` in `backend/app/api/deps.py` |
| **Service API Key** | `X-API-Key: <SERVICE_API_KEY>` | Google Apps Script (`/transactions/service/*`) | `verify_service_api_key()` in `backend/app/api/deps.py` |

### 1.2 How Login & JWT Work
1. Client signs in with Google and obtains a **Google ID token**.
2. Client sends `POST /auth/google` with `{ "id_token": "<google_id_token>" }`.
3. Backend verifies the Google token signature, `iss`, `exp`, and `aud == GOOGLE_CLIENT_ID` (via `google-auth`).
4. Backend finds or creates the user by Google `sub` (`uid`), falling back to `email` if already present, with default `role = "user"` and `account_status = "active"`.
5. Backend mints an **HS256 JWT** containing:
   - `sub`: `str(user.id)`
   - `email`: `user.email`
   - `role`: `user.role` (`"user"` or `"admin"`)
   - `exp`: `now + ACCESS_TOKEN_EXPIRE_MINUTES` (default `10080` = 7 days)
6. Client sends `Authorization: Bearer <access_token>` on protected requests.
   - `user_id` is **always** read from the verified JWT (`current_user.id`), never trusted from the request body on user-facing endpoints.

### 1.3 Auth Dependencies & Error Codes
- **`get_current_user`**:
  - Missing/invalid/expired Bearer token or user not found → **`401 Unauthorized`** (`WWW-Authenticate: Bearer`)
  - User `account_status != "active"` → **`403 Forbidden`**
- **`require_admin`** (wraps `get_current_user`):
  - `current_user.role != "admin"` → **`403 Forbidden`** (`"Forbidden: Admin privileges required"`)
- **`verify_service_api_key`**:
  - `SERVICE_API_KEY` not configured → **`500 Internal Server Error`**
  - Invalid `X-API-Key` (constant-time `secrets.compare_digest`) → **`403 Forbidden`**
- **`Pagination`**:
  - Query params `limit` (`1..100`, default `20`) and `offset` (`>= 0`, default `0`).

### 1.4 Roles
- **`user`**: Default role assigned on first Google sign-in. Can manage own profile, register for events (once profile is complete), create/join teams, book facilities, and submit payment logs.
- **`admin`**: Promoted only via CLI (`python scripts/create_admin.py <email>`) or by an existing admin via `PATCH /users/{user_id}/role`. Has fest-wide read/write/moderation access.

---

## 2. Master Endpoints Table

| Group | Method | Path | Auth Level | Who Can Access / Permission Rule |
| :--- | :--- | :--- | :--- | :--- |
| **Health** | `GET` | `/` | Public | Anyone |
| **Auth** | `POST` | `/auth/google` | Public | Anyone with valid Google ID token |
| | `GET` | `/auth/me` | User | Any active logged-in user (own profile) |
| **Users** | `GET` | `/users/me` | User | Any active logged-in user (own private profile) |
| | `PATCH` | `/users/me` | User | Any active logged-in user (updates own `phone_number`, `school_name`) |
| | `GET` | `/users/` | Admin | Admin only (paginated, optional `?role=`) |
| | `GET` | `/users/{user_id}` | User | Self or Admin → `UserPrivate`; any other logged-in user → `UserPublic` |
| | `PATCH` | `/users/{user_id}/role` | Admin | Admin only (`"user"` or `"admin"`) |
| | `DELETE` | `/users/{user_id}` | Admin | Admin only (`409` if FK records exist) |
| **Events** | `GET` | `/events/` | Public | Anyone (paginated, `?category=`, `?status=`) |
| | `GET` | `/events/{event_id}` | Public | Anyone |
| | `POST` | `/events/` | Admin | Admin only |
| | `PATCH` | `/events/{event_id}` | Admin | Admin only |
| | `DELETE` | `/events/{event_id}` | Admin | Admin only (`409` if registrations/teams exist) |
| **Registrations** | `POST` | `/registrations/` | User | Logged-in user with complete profile (registers self) |
| | `GET` | `/registrations/` | User / Admin | User sees own; Admin sees all (optional `?event_id=`) |
| | `GET` | `/registrations/{registration_id}` | User / Admin | Owner or Admin |
| | `DELETE` | `/registrations/{registration_id}` | User / Admin | Owner or Admin |
| **Teams** | `POST` | `/teams/` | User | Logged-in user registered for the event (becomes leader) |
| | `POST` | `/teams/join` | User | Logged-in user registered for the event, not in another team |
| | `GET` | `/teams/` | Admin | Admin only (paginated, optional `?event_id=`) |
| | `GET` | `/teams/{team_id}` | User | Any logged-in user |
| | `PATCH` | `/teams/{team_id}/leader` | Leader / Admin | Current team leader or Admin |
| | `DELETE` | `/teams/{team_id}/members/{user_id}` | Self / Leader / Admin | Member removing self, leader removing member, or Admin |
| | `DELETE` | `/teams/{team_id}` | Leader / Admin | Team leader or Admin |
| **Team Members** | `GET` | `/team-members/get_members_of_a_team/{team_id}` | User | Any logged-in user |
| | `GET` | `/team-members/get_team_info_of_a_user/{user_id}` | Self / Admin | Own `user_id` or Admin |
| | `GET` | `/team-members/` | Admin *(Hidden)* | Admin only (`include_in_schema=False, deprecated=True`) |
| **Facility** | `GET` | `/facility/` | Public | Anyone (paginated) |
| | `GET` | `/facility/{facility_id}` | Public | Anyone |
| | `POST` | `/facility/` | Admin | Admin only |
| | `PATCH` | `/facility/{facility_id}` | Admin | Admin only |
| | `DELETE` | `/facility/{facility_id}` | Admin *(Hidden)* | Admin only (`include_in_schema=False, deprecated=True`) |
| **Facility Availed** | `POST` | `/facility-availed/` | User / Admin | User books for self (`user_id` forced from JWT); Admin can specify `user_id` |
| | `GET` | `/facility-availed/` | User / Admin | User sees own; Admin sees all |
| | `GET` | `/facility-availed/{record_id}` | User / Admin | Owner or Admin |
| | `DELETE` | `/facility-availed/{record_id}` | User / Admin | Owner or Admin |
| **Transactions** | `POST` | `/transactions/` | User | Logged-in user (submits payment proof for self; starts `'pending'`) |
| | `GET` | `/transactions/` | User / Admin | User sees own; Admin sees all (optional `?order_status=`) |
| | `GET` | `/transactions/{transaction_id}` | User / Admin | Owner or Admin |
| | `PATCH` | `/transactions/{transaction_id}/status` | Admin | Admin only (`'pending'`, `'verified'`, `'rejected'`) |
| | `GET` | `/transactions/service/pending` | Service | `X-API-Key` header required (paginated pending logs) |
| | `PATCH` | `/transactions/service/{transaction_id}` | Service | `X-API-Key` header required (updates `order_id` & `order_status`) |

---

## 3. Detailed Endpoint Specifications

### 3.1 Health
- **`GET /`** — Public. Returns `{"message": "Catalyst API is running"}` (`200 OK`).

---

### 3.2 Authentication (`/auth`)

#### `POST /auth/google`
- **Auth:** Public
- **Body (`GoogleAuthRequest`):** `{ "id_token": "<google-id-token>" }`
- **Behavior:** Verifies Google ID token, extracts `sub`, `email`, `given_name`, `family_name`, creates or fetches the user, checks `account_status == "active"`, and returns a Catalyst JWT.
- **Response (`TokenResponse`, `200 OK`):**
  ```json
  {
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer",
    "user": {
      "id": 1,
      "uid": "10987654321",
      "email": "user@example.com",
      "first_name": "Alex",
      "last_name": "Doe",
      "phone_number": null,
      "school_name": null,
      "role": "user",
      "account_status": "active"
    }
  }
  ```
- **Errors:** `401` (invalid Google token), `400` (missing `sub`/`email`), `403` (inactive account).

#### `GET /auth/me`
- **Auth:** `get_current_user` (Bearer JWT)
- **Response (`UserPrivate`, `200 OK`):** Full private profile of the caller.

---

### 3.3 Users (`/users`)

#### Privacy Schemas
- **`UserPublic`** (returned when viewing *another* user): `id`, `first_name`, `last_name`, `role`. **Never exposes `email`, `phone_number`, `uid`, or `school_name`.**
- **`UserPrivate`** (returned for `self` or `admin`): `id`, `uid`, `email`, `first_name`, `last_name`, `phone_number`, `school_name`, `role`, `account_status`.

#### Endpoints
- **`GET /users/me`** — `get_current_user` → `UserPrivate` (`200`).
- **`PATCH /users/me`** — `get_current_user`
  - **Body (`UserProfileUpdate`):**
    - `phone_number`: required, trimmed, must match `^\d{10}$` (10 digits)
    - `school_name`: required, `1..200` chars, non-empty after strip
  - **Response:** `UserPrivate` (`200`), or `409` on conflict, `422` on validation error.
- **`GET /users/`** — `require_admin`
  - **Query:** `role` (`"user"` | `"admin"` | optional), `limit` (`1..100`), `offset` (`>= 0`).
  - **Response:** `list[UserPrivate]` (`200`).
- **`GET /users/{user_id}`** — `get_current_user`
  - **Permission:** Returns `UserPrivate` if `current_user.id == user_id` or `current_user.role == "admin"`; otherwise returns `UserPublic`.
  - **Errors:** `404` if user not found.
- **`PATCH /users/{user_id}/role`** — `require_admin`
  - **Body (`UserRoleUpdate`):** `{ "role": "user" | "admin" }`
  - **Response:** `UserPrivate` (`200`), `404` if user not found.
- **`DELETE /users/{user_id}`** — `require_admin`
  - **Response:** `204 No Content`, `404` if not found, `409` if related registrations/teams/transactions exist.

---

### 3.4 Events (`/events`)

- **`GET /events/`** — Public. Query: `category`, `status`, `limit`, `offset`. Returns `list[EventResponse]` (`200`).
- **`GET /events/{event_id}`** — Public. Returns `EventResponse` (`200`) or `404`.
- **`POST /events/`** — `require_admin`. Body: `EventCreate`. Returns `EventResponse` (`201`), `409` on constraint conflict, `422` on schema validation.
- **`PATCH /events/{event_id}`** — `require_admin`. Body: `EventUpdate`. Returns `EventResponse` (`200`), `404`, `409`.
- **`DELETE /events/{event_id}`** — `require_admin`. Returns `204`, `404`, or `409` if registrations/teams exist.

---

### 3.5 Event Registrations (`/registrations`)

- **`POST /registrations/`** — `get_current_user`
  - **Body (`RegistrationCreate`):** `{ "event_id": 1 }` (`user_id` comes from JWT).
  - **Business Rules (enforced in `RegistrationRepository.create`):**
    1. User profile must be complete (`phone_number` and `school_name` both non-null) → else `400`.
    2. Event must exist (`404`) and have `status == "published"` → else `400`.
    3. Current UTC time must be within `registration_start..registration_end` → else `400`.
    4. No duplicate `(event_id, user_id)` → else `409 Conflict`.
  - **Response:** `RegistrationResponse` (`201`).
- **`GET /registrations/`** — `get_current_user`
  - **Permission:** Admin sees all (optional `?event_id=`); standard user sees only own registrations. Paginated (`limit`, `offset`).
- **`GET /registrations/{registration_id}`** — `get_current_user`
  - **Permission:** Owner (`registration.user_id == current_user.id`) or Admin; else `403`. `404` if missing.
- **`DELETE /registrations/{registration_id}`** — `get_current_user`
  - **Permission:** Owner or Admin; else `403`. Returns `204`.

---

### 3.6 Teams (`/teams`) & Team Members (`/team-members`)

#### `TeamResponse` fields
Includes `id`, `name`, `join_code`, `event_id`, `leader_id`, plus **computed fields from the linked `Event`**:
- `min_team_size`
- `max_team_size`
- `members_count`
- `is_valid` (`members_count >= min_team_size`)
- `members` (`list[UserPublic]`)

#### Endpoints
- **`POST /teams/`** — `get_current_user`
  - **Body (`TeamCreate`):** `{ "event_id": 1, "name": "Code Ninjas" }`
  - **Business Rules:**
    1. Caller must be registered for `event_id` (`400` if not).
    2. Caller must not already be in a team for `event_id` (`409` if already in one).
    3. Server generates unique 7-char uppercase alphanumeric `join_code` (excluding `0, O, 1, I`) with collision retry.
    4. Caller is set as `leader_id` and automatically added to `team_info`.
  - **Response:** `TeamResponse` (`201`).
- **`POST /teams/join`** — `get_current_user`
  - **Body (`TeamJoin`):** `{ "join_code": "A7K9M2P" }`
  - **Business Rules:**
    1. `join_code` must exist (`404` if not).
    2. Caller must be registered for the team's event (`400` if not).
    3. Caller must not already belong to a team for that event (`409` if already in one).
    4. Current `len(team.members)` must be `< event.max_team_size` (`409` if full).
  - **Response:** `TeamResponse` (`200`).
- **`GET /teams/`** — `require_admin`. Query: `event_id`, `limit`, `offset`. Returns `list[TeamResponse]` (`200`).
- **`GET /teams/{team_id}`** — `get_current_user`. Returns `TeamResponse` (`200`) or `404`.
- **`PATCH /teams/{team_id}/leader`** — `get_current_user`
  - **Permission:** Current team leader or Admin (`403` otherwise).
  - **Body (`TeamLeaderUpdate`):** `{ "leader_id": 5 }`. New leader must already be a member of the team (`400` otherwise).
- **`DELETE /teams/{team_id}/members/{user_id}`** — `get_current_user`
  - **Permission:** Self (`user_id == current_user.id`), team leader, or Admin (`403` otherwise).
  - **Business Rule:** If the leader tries to leave while other members remain, blocked with `400` (must transfer leadership first or disband). If the leader is the sole member, the team is disbanded.
  - **Response:** `204 No Content`.
- **`DELETE /teams/{team_id}`** — `get_current_user`
  - **Permission:** Team leader or Admin (`403` otherwise). Returns `204`.
- **`GET /team-members/get_members_of_a_team/{team_id}`** — `get_current_user`. Returns `list[TeamInfoResponse]`.
- **`GET /team-members/get_team_info_of_a_user/{user_id}`** — `get_current_user`. Allowed only if `current_user.id == user_id` or Admin (`403` otherwise). Paginated.
- **`GET /team-members/`** — `require_admin`, **hidden** (`include_in_schema=False, deprecated=True`). Paginated.

---

### 3.7 Facilities (`/facility`) & Facility Availed (`/facility-availed`)

- **`GET /facility/`** — Public. Paginated `list[FacilityResponse]`.
- **`GET /facility/{facility_id}`** — Public. Returns `FacilityResponse` or `404`.
- **`POST /facility/`** — `require_admin`. Returns `FacilityResponse` (`201`).
- **`PATCH /facility/{facility_id}`** — `require_admin`. Returns `FacilityResponse` (`200`).
- **`DELETE /facility/{facility_id}`** — `require_admin`, **hidden** (`include_in_schema=False, deprecated=True`). Returns `204` or `409`.
- **`POST /facility-availed/`** — `get_current_user`. Non-admins always have `user_id` forced to `current_user.id`; admins may specify `user_id`. Returns `FacilityAvailedResponse` (`201`) or `409`.
- **`GET /facility-availed/`** — `get_current_user`. Admin sees all; user sees own. Paginated.
- **`GET /facility-availed/{record_id}`** — `get_current_user`. Owner or Admin (`403` otherwise).
- **`DELETE /facility-availed/{record_id}`** — `get_current_user`. Owner or Admin (`403` otherwise). Returns `204`.

---

### 3.8 Transactions (`/transactions`)

- **`POST /transactions/`** — `get_current_user`
  - **Body (`TransactionCreate`):** `{ "amount": 500.00, "utr": "409211234567", "payment_proof_url": "https://..." }` (`amount > 0`, `utr` unique, `payment_proof_url` optional string).
  - **Behavior:** `user_id` comes from JWT; `order_status` starts as `"pending"`. Duplicate `utr` returns `409 Conflict`.
  - **Response:** `TransactionResponse` (`201`).
- **`GET /transactions/`** — `get_current_user`
  - **Permission:** Admin sees all; user sees own. Optional `?order_status=` filter. Paginated.
- **`GET /transactions/{transaction_id}`** — `get_current_user`
  - **Permission:** Owner or Admin (`403` otherwise).
- **`PATCH /transactions/{transaction_id}/status`** — `require_admin`
  - **Body (`TransactionStatusUpdate`):** `{ "order_status": "pending" | "verified" | "rejected" }`
- **`GET /transactions/service/pending`** — `verify_service_api_key` (`X-API-Key` header)
  - Returns paginated list of `"pending"` transactions for external Apps Script polling.
- **`PATCH /transactions/service/{transaction_id}`** — `verify_service_api_key` (`X-API-Key` header)
  - **Body (`AppsScriptOrderUpdate`):** `{ "order_id": "...", "order_status": "pending" | "verified" | "rejected" }`
  - Returns `409` if `order_id` is already assigned to another transaction.

---

## 4. Operational & Security Notes

- **Required Environment Variables:** `DATABASE_URL`, `GOOGLE_CLIENT_ID`, `JWT_SECRET`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `SERVICE_API_KEY`, `CORS_ORIGINS`.
- **Important Production Checks:**
  1. Ensure `GOOGLE_CLIENT_ID`, `JWT_SECRET`, and `SERVICE_API_KEY` are explicitly set in production (never rely on empty/dev defaults in `config.py`).
  2. Be aware that `GET /teams/{team_id}` and `GET /team-members/get_members_of_a_team/{team_id}` currently allow any authenticated user (not just team members/admins) to view a team's `join_code` and roster.
  3. `POST /transactions/` stores only a `payment_proof_url` string in PostgreSQL; binary file uploads are handled client-side before submitting the URL.
