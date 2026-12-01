# Phase 1 — Quickstart and Validation

**Feature**: `001-job-seeker-api` | **Date**: 2026-12-01

## Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- MongoDB
- Keycloak realm configured for this API
- LibreOffice (`soffice`) available for DOCX-to-PDF conversion
- Pandoc available for Markdown/DOCX conversion
- RapidAPI access for LinkedIn Jobs Search, Glassdoor Real-Time, and Infojobs
- LangGraph agent server reachable at `LANGGRAPH_URL`
- Docker for Testcontainers integration tests

## Setup

```bash
uv sync
cp .env.example .env
```

Configure `.env` with local service endpoints and non-production credentials. Do not commit `.env`; `.env.example` contains placeholders.

| Variable | Example | Notes |
|---|---|---|
| `KEYCLOAK_URL` | `http://localhost:8080` | Keycloak base URL |
| `REALM` | `my-company` | Realm name |
| `ISSUER` | `{KEYCLOAK_URL}/realms/{REALM}` | Expected JWT issuer |
| `JWKS_URL` | `{ISSUER}/protocol/openid-connect/certs` | Public key endpoint |
| `KEYCLOAK_AUDIENCE` | `your-api-audience` | Expected JWT audience |
| `MONGODB_URL` | `mongodb://localhost:27017` | MongoDB connection |
| `MONGODB_DB` | `job_seeker` | Database name |
| `STORAGE_ROOT` | `resumes` | Local file root |
| `LANGGRAPH_URL` | `http://localhost:2024` | LangGraph server |
| `LANGGRAPH_ASSISTANT_ID` | `job_seeker` | Assistant/graph id |
| `RAPIDAPI_KEY` | `<your-key>` | RapidAPI credential; keep it secret |
| `MIN_RESUME_SCORE` | `0.5` | Default minimum job-offer score |

## Run

From the repository root:

```bash
uv run uvicorn app.main:app --app-dir src --reload
```

- API base: `http://127.0.0.1:8000/api/v1`
- OpenAPI document: `http://127.0.0.1:8000/openapi`
- Interactive docs: `http://127.0.0.1:8000/docs`

## Test

From the repository root:

```bash
uv run pytest src/tests/unit
uv run pytest src/tests/integration
```

Integration tests require Docker; Testcontainers starts a temporary MongoDB instance. Keycloak, RapidAPI, and LangGraph are mocked at their HTTP/client boundaries.

## Validation flows

Use an authorized Keycloak test token. Do not put a real token in source control or shared logs.

```bash
export TOKEN="<test-jwt>"
export EMAIL="<jwt-email-claim>"
export USER_ID="<jwt-sub-claim>"
export BASE="http://127.0.0.1:8000/api/v1"
```

### Profile

```bash
curl -X POST "$BASE/profile" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"userId\":\"$USER_ID\",\"email\":\"$EMAIL\",\"credit\":0}"
curl "$BASE/profile" -H "Authorization: Bearer $TOKEN"
curl -X PATCH "$BASE/profile" -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"credit":5}'
```

### Resume upload, replacement, and download

```bash
curl -X POST "$BASE/resumes" -H "Authorization: Bearer $TOKEN" \
  -F "resume=@resume.pdf"
# A second initial upload returns 409.
curl -X PUT "$BASE/resumes" -H "Authorization: Bearer $TOKEN" \
  -F "resume=@resume_v2.md"
curl "$BASE/resumes/$EMAIL?format=pdf&download=true" \
  -H "Authorization: Bearer $TOKEN" -o resume.pdf
# Metadata only.
curl "$BASE/resumes/$EMAIL?download=false" \
  -H "Authorization: Bearer $TOKEN"
# Supplying format with download=false returns 400.
```

### Job offers

`time_range` is two digits followed by `D` or `H`, such as `03D` or `12H`.

```bash
curl --get "$BASE/job-offers" \
  -H "Authorization: Bearer $TOKEN" \
  --data-urlencode "role_search_string=software engineer" \
  --data-urlencode "location=Barcelona" \
  --data-urlencode "time_range=03D" \
  --data-urlencode "min_score=0.6" \
  --data-urlencode "use_cache=false"
curl --get "$BASE/job-offers" \
  -H "Authorization: Bearer $TOKEN" \
  --data-urlencode "role_search_string=software engineer" \
  --data-urlencode "location=Barcelona" \
  --data-urlencode "time_range=03D" \
  --data-urlencode "use_cache=true"
```

Omitting `min_score` uses `MIN_RESUME_SCORE`; offers scoring equal to the threshold are included. `role_search_string` and `location` are required but have no additional format validation. A fresh request fetches and consolidates listings from all three RapidAPI providers before LangGraph evaluation. A cache request must not invoke RapidAPI or the agent. Offer descriptions are ZIP-compressed and base64-encoded in the JSON response.

### Cover letter and adapted resume

```bash
curl "$BASE/cover-letter/<uuid>?user_prompt=concise" \
  -H "Authorization: Bearer $TOKEN" -o cover-letter.txt
curl "$BASE/resumes/$EMAIL/job-offer/<uuid>" \
  -H "Authorization: Bearer $TOKEN" -o adapted-resume.pdf
curl "$BASE/resumes/$EMAIL/job-offer/<uuid>?user_prompt=emphasize%20Python&format=pdf" \
  -H "Authorization: Bearer $TOKEN" -o adapted-resume.pdf
```

File responses contain the raw document bytes and use the matching media type.

## Definition of done

- Unit and integration tests pass.
- Protected routes enforce JWT authentication and ownership.
- Resume conflict/format/resource errors and job query validation match the spec.
- `GET /openapi` returns the document matching `contracts/openapi.yaml`.
