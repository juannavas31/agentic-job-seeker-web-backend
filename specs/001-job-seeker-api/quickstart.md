# Phase 1 — Quickstart and Validation

**Feature**: `001-job-seeker-api` | **Date**: 2026-11-02 | **Updated**: 2026-11-03

## Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- MongoDB 6+ (e.g. `docker run -d -p 27017:27017 mongo:7`)
- Keycloak with a configured realm and client (for real JWTs)
- LibreOffice (`soffice`) on the PATH — required for `.docx` → PDF conversion
- A running LangGraph agent server reachable at `LANGGRAPH_URL`

## Setup

```bash
uv sync                      # creates .venv and installs locked dependencies
cp .env.example .env         # fill in real values; .env is git-ignored
```

Environment variables (see [research.md](./research.md) D3):

| Variable | Example | Notes |
|---|---|---|
| `KEYCLOAK_URL` | `http://localhost:8080` | Keycloak base URL |
| `REALM` | `my-company` | Keycloak realm |
| `EXPECTED_ISSUER` | derived: `{KEYCLOAK_URL}/realms/{REALM}` | overridable |
| `JWKS_URL` | derived: `{EXPECTED_ISSUER}/protocol/openid-connect/certs` | overridable |
| `EXPECTED_AUDIENCE` | `account` | JWT `aud` claim |
| `MONGODB_URL` | `mongodb://localhost:27017` | |
| `MONGODB_DB` | `job_seeker` | |
| `STORAGE_ROOT` | `resumes` | file-system root for user files |
| `LANGGRAPH_URL` | `http://localhost:2024` | agent server |
| `LANGGRAPH_ASSISTANT_ID` | `job_seeker` | agent assistant/graph id |
| `MAX_UPLOAD_SIZE_MB` | `10` | upload limit |
| `MIN_RESUME_SCORE` | `0.5` | default `min_score` for `GET /job-offers` |

## Run

```bash
cd src
uv run uvicorn app.main:app --reload
```

- API base: `http://127.0.0.1:8000/api/v1`
- OpenAPI document: `http://127.0.0.1:8000/api/v1/openapi` (SC-008)
- Interactive docs: `http://127.0.0.1:8000/docs`

## Test

```bash
uv run pytest src/tests/unit          # fast, stubbed dependencies
uv run pytest src/tests/integration   # Testcontainers MongoDB, mocked Keycloak/agent
```

Integration tests require Docker (Testcontainers starts a throwaway MongoDB).

## Validation flows (per user story)

Obtain a JWT from Keycloak (password grant or token exchange) and export it:

```bash
export TOKEN="<keycloak-jwt>"
export EMAIL="<jwt-email-claim>"
export BASE="http://127.0.0.1:8000/api/v1"
```

### US1 — Upload a resume

```bash
curl -X POST "$BASE/resumes" -H "Authorization: Bearer $TOKEN" \
  -F "file=@resume.pdf"                       # → 200 {"status":"SUCCESS", ...}
curl -X POST "$BASE/resumes" -F "file=@resume.pdf"   # no token → 401
curl -X POST "$BASE/resumes" -H "Authorization: Bearer $TOKEN" \
  -F "file=@notes.txt"                        # → 400 (unsupported format)
curl -X POST "$BASE/resumes" -H "Authorization: Bearer $TOKEN" \
  -F "file=@resume.pdf"                       # again → 409
```

### US2 — Replace a resume

```bash
curl -X PUT "$BASE/resumes" -H "Authorization: Bearer $TOKEN" \
  -F "file=@resume_v2.md"                     # → 200, stored as PDF
# with no prior upload → 404
```

### US3 — Download own resume

```bash
curl "$BASE/resumes/$EMAIL" -H "Authorization: Bearer $TOKEN" -OJ   # → 200 PDF
curl "$BASE/resumes/other@example.com" -H "Authorization: Bearer $TOKEN"  # → 403
# with no prior upload → 404
```

### US4 / US5 — Get qualified job offers (fresh from the AI agent / from cache)

```bash
curl "$BASE/job-offers?role_search_string=software%20engineer&location=Barcelona&time_range=03D&min_score=0.6&use_cache=false" \
  -H "Authorization: Bearer $TOKEN"           # → 200 {"status":"SUCCESS","job_offers":[...]} (agent fetch)
curl "$BASE/job-offers?role_search_string=software%20engineer&location=Barcelona&time_range=03D&use_cache=true" \
  -H "Authorization: Bearer $TOKEN"           # → 200 built from cached data, no agent call
curl "$BASE/job-offers?time_range=03D" -H "Authorization: Bearer $TOKEN"   # → 400 (missing role_search_string and location)
curl "$BASE/job-offers?role_search_string=dev&location=Barcelona&time_range=7days" -H "Authorization: Bearer $TOKEN"  # → 400 (bad time_range)
# omitting min_score → defaults to MIN_RESUME_SCORE (0.5)
# with no prior upload → 404; agent down (use_cache=false) → 503
```

### US6 — Download a cover letter

```bash
curl "$BASE/cover-letter?job_offer_id=<uuid>" -H "Authorization: Bearer $TOKEN" -OJ  # → 200 text file
curl "$BASE/cover-letter" -H "Authorization: Bearer $TOKEN"             # → 400
curl "$BASE/cover-letter?job_offer_id=<unknown-uuid>" -H "Authorization: Bearer $TOKEN"  # → 404
```

### US7 — Download an adapted resume

```bash
curl "$BASE/resumes/$EMAIL/job_offer/<uuid>" -H "Authorization: ******" -OJ   # → 200 PDF (stored adapted resume)
curl "$BASE/resumes/$EMAIL/job_offer/<uuid>?user_prompt=emphasize%20python" \
  -H "Authorization: ******" -OJ       # → 200 regenerated PDF
curl "$BASE/resumes/$EMAIL/job_offer/<unknown-uuid>" -H "Authorization: ******"  # → 404
curl "$BASE/resumes/other@example.com/job_offer/<uuid>" -H "Authorization: ******"  # → 403
# stored adapted-resume file missing on disk → 500 (regenerate with user_prompt)
```

## Definition of done (per constitution)

- All unit and integration tests pass.
- Every endpoint returns 401 without a token and the spec'd 400/403/404/409/503 codes (SC-006, SC-007).
- `GET /api/v1/openapi` returns a valid OpenAPI document matching `contracts/openapi.yaml`.
