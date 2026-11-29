# Catalyst API test report

**Test date:** 2026-11-30 (Asia/Kolkata)  
**Target:** `http://localhost:8000`  
**Method:** Read-only HTTP checks against the running API and its live OpenAPI document. No application records were created or changed.

## Summary

The API is reachable and serves its OpenAPI schema. Public health and catalog reads work. Protected routes reject unauthenticated requests with `401` as expected. The payment service endpoints are currently blocked by missing `SERVICE_API_KEY` configuration and return `500`.

## Results

| Check | Result | Notes |
|---|---:|---|
| `GET /openapi.json` | PASS — `200` | Title `Catalyst API`, version `1.0.0`; documented routes loaded |
| `GET /` | PASS — `200` | Returns `{"message":"Catalyst API is running"}` |
| `GET /events/` | PASS — `200` | Empty list; no event records seeded |
| `GET /facility/` | PASS — `200` | Empty list; no facility records seeded |
| `GET /events/999999` | PASS — `404` | Missing event handled as not found |
| `GET /facility/999999` | PASS — `404` | Missing facility handled as not found |
| Protected reads without bearer token | PASS — `401` | Checked `/users/me`, `/users/`, `/auth/me`, `/registrations/`, `/registrations/me`, `/teams/`, `/teams/me`, `/team-members/get_members_of_a_team/1`, `/facility-availed/`, `/transactions/`, `/transactions/me` |
| Protected create calls without bearer token | PASS — `401` | Checked checkout, registration, team, and facility-claim routes; no rows created |
| `POST /auth/google` with malformed/invalid token | PASS — `401` | Expected rejection; no valid Google ID token was supplied |
| `GET /transactions/service/pending` | FAIL — `500` | Response detail: `SERVICE_API_KEY is not configured` |
| `POST /transactions/external-submit` | FAIL — `500` | Same missing service API key configuration |
| `PATCH /transactions/service/999999` | FAIL — `500` | Same missing service API key configuration; authorization dependency fails before transaction lookup |

## Not exercised

Authenticated CRUD and business workflows (event creation, registration, teams, payment submission/review, profile changes, facility claims) require a valid user/admin JWT and seeded data. Those credentials/data were not available during this pass, so these operations were not attempted. This avoids creating test records in the running database.

The Google Drive/Sheets mirror was not triggered by these checks. A previous dedicated dummy integration test reported success, but this run did not repeat it because the live payment submission route requires a valid checkout and user identity.

## Required follow-up

Configure `SERVICE_API_KEY` in the environment used by the running backend and restart it. The key must match the caller configured for the external payment service. Then retest `/transactions/service/pending`, `/transactions/external-submit`, and `/transactions/service/{transaction_id}` with the `X-API-Key` header.

Use a dedicated local test account and disposable event/payment data to exercise authenticated workflows end to end. Remove that test data afterward using normal application APIs.
