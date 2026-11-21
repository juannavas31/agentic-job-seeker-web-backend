# Implementation Plan: Job Seeker Backend API

**Branch**: `001-job-seeker-api` | **Date**: 2026-11-22 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification and implementation prompt in `/speckit-prompts/plan.md`.

## Summary

Build a versioned FastAPI backend (`/api/v1`) using Keycloak JWT authentication, Beanie/MongoDB persistence, and local file storage. Profiles are keyed by the Keycloak `userId` (`sub`) claim; resume metadata and job offers are associated with the validated JWT email. A LangGraph SDK client supplies and evaluates job offers and generates cover letters and adapted resumes. Endpoint controllers validate authentication and transport data; services orchestrate persistence, file conversion, and agent calls.

## Technical Context

**Language/Version**: Python 3.12+
**Package Management**: uv (`pyproject.toml`, `uv.lock`)
**API**: FastAPI, Pydantic v2, `python-multipart`
**Persistence**: MongoDB accessed asynchronously through Beanie
**Authentication**: Keycloak JWKS, `python-jose[cryptography]`, `httpx`
**Agent Integration**: `langgraph-sdk`
**Files**: Local file system; LibreOffice for DOCX-to-PDF, PyMuPDF4LLM for PDF-to-Markdown, Markdown + WeasyPrint for Markdown-to-PDF
**Testing**: pytest, pytest-asyncio, FastAPI/httpx test client, dependency stubs and Testcontainers for MongoDB integration tests
**Target Platform**: Linux server
**API Versioning**: `/api/v1`; generated OpenAPI document at `/api/v1/openapi`

### Configuration

Centralize settings in `app/core/config.py` using pydantic-settings. `.env.example` contains placeholders only; `.env` is not committed.

| Variable | Purpose |
|---|---|
| `KEYCLOAK_URL` | Keycloak base URL |
| `REALM` | Keycloak realm |
| `ISSUER` | Expected issuer, derived from URL and realm |
| `JWKS_URL` | Realm public-key endpoint, derived from issuer |
| `EXPECTED_AUDIENCE` | Expected JWT audience |
| `MONGODB_URL` | MongoDB connection URL |
| `MONGODB_DB` | Database name |
| `STORAGE_ROOT` | Root for resume and adapted-resume files; defaults to `resumes/` |
| `LANGGRAPH_URL` | LangGraph server URL |
| `LANGGRAPH_ASSISTANT_ID` | Agent/assistant identifier |
| `MIN_RESUME_SCORE` | Default `min_score`, `0.5` |

No upload-size limit is introduced by this plan; one requires a separate product decision.

## Constitution Check

*Gate: verify before design and again before implementation.*

- **I. Keycloak authentication — PASS**: Protected API operations use a shared FastAPI dependency to validate JWT signature, expiration, issuer, and audience against Keycloak JWKS; services receive the verified `userId` and email claims.
- **II. RESTful external APIs — PASS**: Keycloak uses its OIDC/JWKS HTTP endpoints. The LangGraph SDK is the required client for the external agent service.
- **III. SOLID and separation of concerns — PASS**: Endpoint modules handle HTTP concerns; services implement business workflows; Beanie documents/repositories own persistence; `Local_File`, `PDF_Conversor`, and `agent_client` isolate infrastructure boundaries.
- **IV. Tests — PASS**: Add focused unit tests and integration tests for every implemented user story. Integration tests use Testcontainers MongoDB and mock Keycloak JWKS and LangGraph.
- **README structure — PASS**: Source modules follow the repository's `src/app` and `src/tests` layout.

## Architecture and Project Structure

```text
src/
├── app/
│   ├── main.py
│   ├── api/
│   │   ├── deps.py
│   │   └── v1/
│   │       ├── router.py
│   │       └── endpoints/
│   │           ├── profiles.py
│   │           ├── resumes.py
│   │           ├── job_offers.py
│   │           └── cover_letters.py
│   ├── core/
│   │   ├── config.py
│   │   ├── security.py
│   │   └── logging.py
│   ├── db/
│   │   └── mongo.py
│   ├── models/
│   │   ├── profile.py
│   │   ├── resume.py
│   │   └── job.py
│   ├── schemas/
│   │   ├── common.py
│   │   ├── profiles.py
│   │   ├── resumes.py
│   │   └── job_offers.py
│   └── services/
│       ├── local_file.py
│       ├── pdf_conversor.py
│       ├── time_utils.py
│       ├── agent_client.py
│       ├── profile_service.py
│       ├── resume_service.py
│       ├── job_offer_service.py
│       └── cover_letter_service.py
├── migrations/                 # reserved; Beanie creates configured indexes
└── tests/
    ├── unit/
    └── integration/
```

`main.py` initializes settings, MongoDB/Beanie, exception handlers, and the versioned router. The OpenAPI document is served at `/api/v1/openapi`. `/docs` may remain available for interactive API documentation.

### Identity and data ownership

- `userId` is the Keycloak JWT `sub` claim and the key for the `profiles` collection.
- `email` is the validated JWT email claim and the ownership/search key for resume and job records.
- `POST /profile` requires the submitted immutable `userId` and email to match the verified claims.
- Resume upload `user_email` form data and email path parameters must match the JWT email; otherwise return 403.
- Never use caller-supplied identity values to select another user's records.

### Persistence and file storage

MongoDB contains three Beanie collections:

- `profiles`: `userId`, `email`, and optional `credit`.
- `resumes`: `email`, stored PDF file name in `resume` (empty string before upload), and `last_updated`.
- `jobs`: offer id, owner email, search terms, normalized offer fields, ZIP-compressed description, score, adapted-resume URL, and UTC discovery timestamp.

The local storage root defaults to `resumes/`. Each user's directory is based on their email with `@` replaced by `-`. Original resumes are stored as PDFs. DOCX and Markdown inputs are converted to PDF before storage. Adapted PDFs use a filesystem-safe name derived from role and company; sanitize external text and prevent path traversal/collisions.

Implement `Local_File` with read/write/delete operations over bytes and paths. Implement `PDF_Conversor` with `docx_to_pdf`, `pdf_to_markdown`, and `markdown_to_pdf`. Convert and validate a replacement before removing the old file so a conversion error does not destroy a valid resume. MongoDB metadata is updated after the file operation succeeds.

### Authentication

Use `HTTPBearer` and a shared `Depends` dependency. `security.py` fetches JWKS with httpx, caches keys in memory, refreshes on an unknown `kid`, and verifies signature, expiration, issuer, and audience with python-jose. Invalid or expired tokens return 401. A Keycloak/JWKS outage returns 503 rather than treating an unverified token as authenticated.

## Endpoint and Service Design

All paths below are mounted below `/api/v1`; protected endpoints use the shared authenticated-user dependency.

| Endpoint | Controller/service responsibilities |
|---|---|
| `POST /profile` | Validate request identity against claims; create profile keyed by `userId`; return success envelope. |
| `PATCH /profile` | Update optional credit for the authenticated `userId`; resume metadata is managed by resume workflows, not this request schema. |
| `GET /profile` | Fetch the authenticated user's profile by `userId`. |
| `POST /resumes` | Require multipart `file` and `user_email`; validate ownership, non-empty supported file, and no existing resume; convert to PDF, store file, write metadata. Existing resume returns 409. |
| `PUT /resumes` | Validate file and ownership; require existing resume metadata/file (404 otherwise); convert then replace PDF and update metadata. |
| `GET /resumes/{user_email}` | Require path email to match claims; read metadata and PDF. Missing metadata/file returns 404/500 respectively. |
| `GET /job-offers` | Validate `role_search_string`, `location`, `time_range`, `min_score`, and `use_cache`; ensure resume exists; use agent or cache service; return `job_offers` in the common success envelope. |
| `GET /cover-letter` | Validate UUID offer id; find offer and user's resume; convert resume to Markdown; invoke agent with resume, job description, and optional `user_prompt`; return plain-text file. |
| `GET /resumes/{user_email}/job-offer/{job_offer_id}` | Verify ownership; find offer and resume. Without `prompt`, read the stored adapted PDF; with `prompt`, invoke agent with resume Markdown, description, and prompt, convert output to PDF, and return it. |

### Job-offer flow

`role_search_string` must contain alphabetic characters and spaces only. `location` is required free text. `time_range` matches `^\d{2}[DH]$`, where `D` means days and `H` means hours. `min_score` is a float in `[0, 1]`, defaulting to `MIN_RESUME_SCORE` (`0.5`); apply it to agent output and cache results. `use_cache` defaults to false.

- `get_time_stamp(time_range)` converts the interval to seconds, subtracts it from current UTC time, and returns a UTC timestamp for cache filtering.
- For `use_cache=false`, `get_job_offers_from_ai_agent` loads the user's stored PDF, converts it to Markdown, calls LangGraph with resume, role search, location, time range, and minimum score, then stores adapted PDFs and job records.
- For `use_cache=true`, do not call the agent.
- Both modes return through `get_job_offers_from_cache`, filtering by owner email, role search, location, time window, and minimum score.
- Persist a UUID `job_offer_id` for each result so subsequent cover-letter/adapted-resume requests can resolve it.
- Zip the full description for MongoDB storage. Encode compressed bytes as base64 in JSON responses.

Agent request/response field mapping should be isolated in `agent_client.py`; exact graph inputs remain a task-phase integration detail.

### Response and error handling

JSON operations use `{"status":"SUCCESS", ...}`; errors use `{"status":"FAILURE","detail":"..."}` and the corresponding HTTP status. File endpoints return a multipart/form-data response with a status part and file part. Use 400 for invalid input, 401 for invalid authentication, 403 for ownership mismatch, 404 for missing resources, 409 for duplicate initial resume upload, 500 for metadata/filesystem inconsistency, and 503 for Keycloak or agent unavailability.

## Phase 0: Research

See [research.md](./research.md) for choices and trade-offs covering package management, JWT/JWKS handling, Beanie collections, filesystem isolation, conversion tools, time-range calculation, agent integration, cache behavior, multipart responses, and testing.

## Phase 1: Design Artifacts

- Data model: [data-model.md](./data-model.md)
- API contract: [contracts/openapi.yaml](./contracts/openapi.yaml)
- Quickstart and validation: [quickstart.md](./quickstart.md)

These artifacts must use the contract names and routes in [spec.md](./spec.md). The implementation prompt's profile collection and `userId`, job query validation, response field mapping, and route names are incorporated into the refreshed spec.

## Phase 2 Preview: Task Ordering

1. Scaffold uv project, settings, logging, API app, MongoDB/Beanie initialization, and common response schemas.
2. Implement Keycloak JWKS cache and authentication dependency; test claims and failure cases.
3. Implement `Local_File`, PDF conversion, `time_utils`, and their unit tests.
4. Implement profile model, schemas, service, and endpoints.
5. Implement resume model/service and POST, PUT, GET endpoints.
6. Implement job model, agent client, cache flow, and job-offer endpoint.
7. Implement cover-letter and adapted-resume workflows.
8. Complete OpenAPI contract conformance, integration tests, and quickstart validation.

Each user story includes unit and integration test tasks, as required by Constitution IV.
