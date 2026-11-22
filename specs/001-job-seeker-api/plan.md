# Implementation Plan: Job Seeker Backend API

**Branch**: `001-job-seeker-api`
**Date**: 2026-11-22
**Spec**: [spec.md](./spec.md)
**Input**: Updated implementation prompt in `/speckit-prompts/plan.md`

## Summary

Implement a Python 3.12+ FastAPI backend that provides Keycloak-protected profile, resume, job-offer, cover-letter, and adapted-resume workflows. MongoDB/Beanie stores domain data, the local file system stores resume artifacts, and LangGraph provides external job-search and document-generation capabilities.

The repository layout starts API routes under `/api/v1`; FastAPI exposes the generated OpenAPI document at `/openapi` as required by the updated specification. Route and parameter names follow the current specification.

## Technical Context

- **Language**: Python 3.12+
- **Package management**: uv with `pyproject.toml` and `uv.lock`
- **Web framework**: FastAPI, Pydantic v2, `python-multipart`
- **Persistence**: MongoDB through Beanie
- **Authentication**: Keycloak JWT validation with `HTTPBearer`, `python-jose[cryptography]`, and `httpx`
- **Agent integration**: LangGraph SDK
- **File storage**: Local filesystem
- **Document conversion**: LibreOffice for DOCX/PDF conversion, a PDF-to-Markdown converter, and Markdown-to-PDF conversion
- **Testing**: pytest, pytest-asyncio, FastAPI test client, Testcontainers for MongoDB
- **Target platform**: Linux server

## Constitution Check

- **Authentication**: PASS. A shared FastAPI dependency validates bearer tokens, signature, expiration, issuer, and Keycloak JWKS claims.
- **REST and external services**: PASS. HTTP endpoints use Keycloak OIDC/JWKS and LangGraph SDK integration.
- **Separation of concerns**: PASS. Controllers validate HTTP input; services coordinate domain behavior, persistence, files, and agents.
- **Testing**: PASS. Unit and integration tests cover authentication, ownership, validation, persistence, agent/cache behavior, and files.
- **Repository structure**: PASS. The implementation follows `src/app`, `src/tests`, and the README module layout.

## Architecture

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
│       ├── converters.py
│       ├── time_utils.py
│       ├── agent_client.py
│       ├── profile_service.py
│       ├── resume_service.py
│       ├── job_offer_service.py
│       └── cover_letter_service.py
└── tests/
    ├── unit/
    └── integration/
```

`main.py` initializes settings and Beanie, installs error handlers, and mounts the versioned router. The generated OpenAPI schema is available at `/openapi`.

## Configuration

Centralize settings in `app/core/config.py` using pydantic-settings. Add placeholders only to `.env.example`; never commit `.env`.

| Variable | Purpose |
|---|---|
| `KEYCLOAK_URL` | Keycloak base URL, for example `http://localhost:8080` |
| `REALM` | Keycloak realm |
| `JWKS_URL` | Derived from the URL and realm by default |
| `EXPECTED_ISSUER` | Derived expected issuer |
| `MONGODB_URL` | MongoDB connection URL |
| `MONGODB_DB` | MongoDB database name |
| `STORAGE_ROOT` | Resume and adapted-resume storage root |
| `LANGGRAPH_URL` | LangGraph server URL |
| `LANGGRAPH_ASSISTANT_ID` | Agent or assistant identifier |
| `MIN_RESUME_SCORE` | Optional score default; default `0.5` |

## Authentication and Identity

- Use `HTTPBearer` and a shared `Depends` authentication dependency.
- Extract `Authorization: Bearer <token>`.
- Fetch and cache Keycloak public keys from `JWKS_URL`; refresh keys once when an unknown `kid` is encountered.
- Verify the cryptographic signature, expiration, issuer, and configured audience with `python-jose[cryptography]`.
- Use `httpx` to retrieve JWKS.
- Inject verified claims as a typed user context.
- Use JWT `sub` as `userId` and JWT `email` as the ownership identifier.
- Missing, malformed, invalid, expired, wrong-issuer, or wrong-audience tokens return 401.
- Keycloak/JWKS outages return 503.

## Persistence and File Storage

### MongoDB collections

**Profile**

- `userId`: Keycloak `sub`, required and immutable
- `email`: Keycloak email, required and immutable
- `credit`: optional number

**Resume**

- `email`: owner email
- `resume`: stored file name or an empty string before upload
- `last_updated`: UTC timestamp

**Job**

- `job_offer_id`: UUID
- `email`: owner email
- `role_search_string`: original search phrase
- `time_range`: requested time range
- `job_title`: offer title
- `company`: company name
- `date`: publication date
- `job_description`: full description
- `salaries_range`: salary range
- `employees`: employee count
- `score`: match score in `[0, 1]`
- `adapted_resume`: download URL
- `time_stamp`: UTC discovery timestamp

### Local files

Create `Local_File` with `write`, `read`, and `delete` operations.

Store source and adapted resumes below `STORAGE_ROOT/{sanitized-user-email}/`. Replace `@` with `-` for the directory name and sanitize every name derived from user or agent content. Never allow a path to escape `STORAGE_ROOT`.

Create converter components:

- `PDF_Converter.to_docx()` and `PDF_Converter.to_md()`
- `Docx_Converter.to_pdf()`
- `MD_Converter.to_pdf()`

Markdown and DOCX uploads are converted to or stored in supported downloadable formats according to the endpoint contract. Validate and convert a replacement before removing the old resume.

## Endpoint Implementation

All endpoint names below are mounted under `/api/v1` and use the shared authenticated-user dependency.

### Profile

**POST `/profile`**

- Validate `userId`, `email`, and optional `credit`.
- Confirm both identity fields match JWT claims.
- Delegate to `create_profile_service`.
- Store or return a conflict as defined by the service contract.

**PATCH `/profile`**

- Accept optional numeric `credit`.
- Update the profile selected by the JWT `userId`.
- Delegate to `update_profile_service`.
- Return 404 for a missing profile.

**GET `/profile`**

- Fetch the profile for the JWT `userId`.
- Return 404 for a missing profile.

### Resumes

**POST `/resumes`**

- Read `UploadFile` named `file`.
- Require a non-empty `.pdf`, `.docx`, or `.md` file.
- Return 400 for empty or unsupported content.
- Return 409 when resume metadata or file state already exists.
- Store the file and update resume metadata only after conversion succeeds.

**PUT `/resumes`**

- Validate ownership and supported, non-empty file data.
- Return 404 when no resume exists.
- Convert and write the replacement before removing or replacing the old artifact.
- Update MongoDB metadata after filesystem success.

**GET `/resumes/{user-email}`**

- Confirm path email equals the JWT email.
- Accept `format=pdf|docx|md`, default `pdf`.
- Accept `download=true|false`, default `true`.
- Return the requested file for download or the resume metadata when `download=false`.
- Return 404 for missing metadata, and 500 for metadata that contradicts missing file state.

### Job Offers

**GET `/job-offers`**

Controller validation:

- Require `role_search_string`, `time_range`, and `location`.
- Validate `role_search_string` using alphabetic characters and spaces only.
- Validate `location` as free text.
- Validate `time_range` against `^\d{2}[DH]$`.
- Validate `min_score` as `[0, 1]`, defaulting from `MIN_RESUME_SCORE`.
- Parse `use_cache` as boolean, defaulting to `false`.

Service behavior:

- Verify the user has resume metadata and source content.
- Missing resume or source file: return 404 or 500 according to whether metadata exists.
- When `use_cache=false`, call LangGraph, evaluate returned offers, generate/store adapted resumes, and persist jobs.
- When `use_cache=true`, never call LangGraph.
- Query cached jobs only for the authenticated email and matching search criteria and time window.
- Apply `min_score`.
- Return an empty list with HTTP 200 and success status when no offers match.

`get_time_stamp(time_range)` returns the UTC cutoff: current UTC seconds minus the parsed day or hour interval.

Response fields:

```text
job_offer_id
job_title
company
date
job_description
salaries_range
employees
score
adapted_resume
```

### Cover Letter

**GET `/cover_letter`**

- Require `job_offer_id`.
- Accept optional `user_prompt`.
- Find the offer and verify it belongs to the authenticated email.
- Find and read the user's resume.
- Convert the resume to Markdown if needed.
- Ask LangGraph to generate plain text using the offer description and optional `user_prompt`.
- Return the generated text as a plain-text file.

### Adapted Resume

**GET `/resumes/{user-email}/job_offer/{job_offer_id}`**

- Confirm path email equals JWT email, otherwise return 403.
- Validate optional `user_prompt` and `format=pdf|docx|md`.
- Find the offer and verify ownership.
- Without `user_prompt`, return the adapted resume stored for the offer.
- With `user_prompt`, pass the user's resume, job description, and prompt to LangGraph, convert the result to the requested format, and return the file.
- Missing offer or resume metadata returns 404; missing source or generated files that contradict metadata return 500.

## Agent Integration

Encapsulate LangGraph access in `agent_client.py`.

Isolation boundaries must allow test doubles to replace:

- Resume/offer fetch
- Offer evaluation
- Adapted-resume generation
- Cover-letter generation

Do not expose a LangGraph result directly. Normalize agent output into persisted job fields and API response fields. Treat agent unavailable or invalid graph responses as explicit service failures, with 503 for service availability failures.

## Response and Error Handling

- JSON success responses contain `status: "SUCCESS"`.
- JSON errors contain `status: "FAILURE"` and a descriptive `detail`.
- File endpoints return the requested file content with an appropriate media type and filename.
- 400: missing or invalid input.
- 401: missing, malformed, invalid, or expired JWT.
- 403: authenticated user requests another user's resource.
- 404: missing profile, resume, or offer.
- 409: duplicate initial resume upload.
- 500: metadata/filesystem inconsistency.
- 503: Keycloak JWKS or LangGraph unavailable.

## Phase 0: Research

See [research.md](./research.md). It covers:

- uv and Python 3.12+
- FastAPI project structure and route versioning
- Keycloak JWKS caching and claim validation
- Beanie and MongoDB collection boundaries
- Local files and conversion choices
- Time-range calculation
- LangGraph integration and cache behavior
- File response formats and ownership checks
- Testing with mocks and Testcontainers

## Phase 1: Design Artifacts

- Data model: [data-model.md](./data-model.md)
- API contract: [contracts/openapi.yaml](./contracts/openapi.yaml)
- Quickstart: [quickstart.md](./quickstart.md)

Update these artifacts from the existing stale planning prompt details:

- Remove `user_email` from resume POST/PUT multipart contracts.
- Use `/cover_letter` and `/resumes/{user-email}/job_offer/{job_offer_id}` route names.
- Use `job_offer_id`, `job_title`, `company`, `date`, `job_description`, `salaries_range`, `employees`, `score`, and `adapted_resume` for offer responses.
- Use `format` and `download` for resume downloads.
- Use `user_prompt` for cover letters and adapted resumes.
- Keep cache requests independent of LangGraph calls.

## Implementation Sequence

1. Scaffold uv, settings, logging, FastAPI application, MongoDB/Beanie startup, and common error handling.
2. Implement and test Keycloak JWKS authentication and claim ownership.
3. Implement `Local_File`, converters, and time-range utilities.
4. Implement profile model, service, controller, and tests.
5. Implement resume model, service, multipart upload/replacement/download, and tests.
6. Implement job model, agent client, fresh search, cache query, and tests.
7. Implement cover-letter and adapted-resume workflows and tests.
8. Conform OpenAPI artifacts and run unit and integration validation.
