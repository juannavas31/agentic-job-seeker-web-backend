# Implementation Plan: Job Seeker Backend API

**Branch**: `001-job-seeker-api`
**Date**: 2026-12-01
**Spec**: [spec.md](./spec.md)
**Input**: Updated implementation prompt in `/speckit-prompts/plan.md`

## Summary

Implement a Python 3.12+ FastAPI backend that provides Keycloak-protected profile, resume, job-offer, cover-letter, and adapted-resume workflows. MongoDB/Beanie stores domain data, the local file system stores resume artifacts, RapidAPI providers supply job listings, and LangGraph evaluates offers and generates adapted documents. Validate JWT signature, expiration, issuer, and audience.

The repository layout starts API routes under `/api/v1`; FastAPI exposes the generated OpenAPI document at `/openapi` as required by the updated specification. Route and parameter names follow the current specification.

## Technical Context

- **Language**: Python 3.12+
- **Package management**: uv with `pyproject.toml` and `uv.lock`
- **Web framework**: FastAPI, Pydantic v2, `python-multipart`
- **Persistence**: MongoDB through Beanie
- **Authentication**: Keycloak JWT validation with `HTTPBearer`, `python-jose[cryptography]`, and `httpx`; validate signature, expiration, issuer, and audience
- **Job sources**: LinkedIn Jobs Search, Glassdoor Real-Time, and Infojobs through RapidAPI
- **Agent integration**: LangGraph SDK for offer evaluation and document generation
- **File storage**: Local filesystem
- **Document conversion**: LibreOffice, `pdf2docx`, PyMuPDF4LLM, Pandoc, and WeasyPrint to convert among PDF, DOCX, and Markdown
- **Testing**: pytest, pytest-asyncio, FastAPI test client, Testcontainers for MongoDB
- **Target platform**: Linux server

## Constitution Check

- **Authentication**: PASS. A shared FastAPI dependency validates bearer tokens, signature, expiration, issuer, audience, and Keycloak JWKS claims.
- **REST and external services**: BLOCKED pending verification that every external integration uses a RESTful API, as required by the current constitution. Keycloak JWKS retrieval uses its standard HTTP endpoint, and [rapidAPI.md](../../rapidAPI.md) documents LinkedIn and Glassdoor endpoints; Infojobs endpoint behavior and the LangGraph transport still need confirmation. Do not mark this check passed until the RESTful API behavior of every integration is verified.
- **Separation of concerns**: PASS. Controllers validate HTTP input; services coordinate domain behavior, persistence, files, and agents.
- **Testing**: PASS. Unit and integration tests cover authentication, ownership, validation, persistence, RapidAPI/agent/cache behavior, and files.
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
│       ├── rapid_api_finder.py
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
| `ISSUER` | Expected issuer, derived from the Keycloak URL and realm |
| `JWKS_URL` | Derived from the URL and realm by default |
| `KEYCLOAK_AUDIENCE` | Expected JWT audience |
| `MONGODB_URL` | MongoDB connection URL |
| `MONGODB_DB` | MongoDB database name |
| `STORAGE_ROOT` | Resume and adapted-resume storage root |
| `LANGGRAPH_URL` | LangGraph server URL |
| `LANGGRAPH_ASSISTANT_ID` | Agent or assistant identifier |
| `RAPIDAPI_KEY` | Secret key used for the supported RapidAPI providers |
| `MIN_RESUME_SCORE` | Optional score default; default `0.5` |

## Authentication and Identity

- Use `HTTPBearer` and a shared `Depends` authentication dependency.
- Extract `Authorization: Bearer <token>`.
- Fetch and cache Keycloak public keys from `JWKS_URL`; refresh keys once when an unknown `kid` is encountered.
- Verify the cryptographic signature, expiration, configured issuer, and configured audience with `python-jose[cryptography]`.
- Use `httpx` to retrieve JWKS.
- Inject verified claims as a typed user context.
- Use JWT `sub` as `userId` and JWT `email` as the ownership identifier.
- Missing, malformed, invalid, expired, wrong-issuer, or wrong-audience tokens return 401.
- Keycloak/JWKS outages return 503.

## Persistence and File Storage

### MongoDB collections

**`profile`**

- `userId`: Keycloak `sub`, required and immutable
- `email`: Keycloak email, required and immutable
- `credit`: optional number

**`resumes`**

- `email`: owner email
- `resume`: shared base file name or an empty string before upload; `.pdf`, `.docx`, and `.md` artifacts use this base name
- `last_updated`: UTC timestamp

**`jobs`**

- `job_offer_id`: UUID
- `email`: owner email
- `role_search_string`: original search phrase
- `search_location`: exact location criterion supplied for the search; used to scope cache queries
- `role_title`: normalized offer title
- `company`: company name
- `location`: geographical location for the provider offer
- `presence`: on-site, hybrid, remote, or unknown
- `published_date`: publication date in UTC, date only
- `description`: ZIP-compressed full job description stored as BSON Binary
- `employees`: employee count; may be absent for below-threshold evaluations
- `salary_range`: reported salary range; may be absent for below-threshold evaluations
- `score`: match score in `[0, 1]`
- `adapted_resume`: direct download URL; absent for below-threshold evaluations
- `time_stamp`: UTC time when the offer was fetched and evaluated

### Local files

Create `Local_File` with `write`, `read`, `rename`, and `delete` operations.

Store source and adapted resumes below `STORAGE_ROOT/{sanitized-user-email}/`. Replace `@` with `-` for the directory name and sanitize every name derived from user or agent content. Never allow a path to escape `STORAGE_ROOT`.

Create converter components:

- `PDF_Converter.to_docx()` and `PDF_Converter.to_md()`
- `Docx_Converter.to_pdf()` and a conversion path to Markdown
- `MD_Converter.to_pdf()` and a conversion path to DOCX

The conversion pipeline must retain the uploaded source and produce the other two supported formats before committing resume metadata. Keep all generated paths within the user's storage directory.

Use media types keyed by the exact `format` query values: `pdf` → `application/pdf`, `docx` → `application/vnd.openxmlformats-officedocument.wordprocessingml.document`, and `md` → `text/markdown`.

For resume replacement, rename the existing format files to `to_delete.pdf`, `to_delete.docx`, and `to_delete.md` rollback backups before producing the replacement variants. If a backup target already exists, fail explicitly without replacing it. On conversion failure, remove any partial replacement files, restore the previous files, and return 400. Keep backups until the new resume metadata is committed; if metadata persistence fails, remove the replacement files, restore the old metadata/files, and return 500. Remove the backups only after metadata persistence succeeds.

## Endpoint Implementation

All endpoint names below are mounted under `/api/v1` and use the shared authenticated-user dependency.

### Profile

**POST `/profile`**

- Validate `userId`, `email`, and optional `credit`.
- Confirm both identity fields match JWT claims.
- Delegate to `create_profile_service`.
- Store the profile and return the success response; surface duplicate/persistence failures explicitly.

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

- Read `UploadFile` named `resume`.
- Require a non-empty `.pdf`, `.docx`, or `.md` file.
- Return 400 for empty or unsupported content.
- Return 409 when resume metadata or file state already exists.
- Store the file and update resume metadata only after conversion succeeds.

**PUT `/resumes`**

- Read `UploadFile` named `resume`; use the authenticated JWT email as the owner and validate supported, non-empty file data.
- Return 404 when no resume exists.
- Rename existing format files to `to_delete.pdf`, `to_delete.docx`, and `to_delete.md` rollback backups, then convert and write all replacement variants.
- If conversion fails, remove partial replacement files, restore the backups, and return 400.
- Persist updated MongoDB metadata only after all replacement files succeed. If persistence fails, remove the replacement files, restore the backups and previous metadata, and return 500. Retain backups until metadata persistence succeeds, then remove them.

**GET `/resumes/{email}`**

- Confirm path `email` equals the JWT email.
- Accept optional `format=pdf|docx|md`, default `pdf`.
- Accept `download=true|false`, default `true`.
- Reject an explicitly supplied `format` with `download=false` using 400.
- Return the requested file directly with its format-specific media type, or only the resume file name and last-updated date when `download=false`.
- Convert the ISO-8601 UTC `last_updated` value to an HTTP-date using `datetime.fromisoformat` and `email.utils.format_datetime(..., usegmt=True)`; set that value in the `Last-Modified` response header for file downloads.
- Return 404 for missing metadata, and 500 for metadata that contradicts missing file state.

### Job Offers

**GET `/job-offers`**

Controller validation:

- Require `role_search_string`, `time_range`, and `location`.
- Do not apply additional format validation to `role_search_string` or `location`.
- Validate `time_range` against `^\d{2}[DH]$`.
- Validate `min_score` as `[0, 1]`, defaulting from `MIN_RESUME_SCORE`.
- Parse `use_cache` as boolean, defaulting to `false`.

Service behavior:

- Verify the user has resume metadata and source content.
- Missing resume or source file: return 404 or 500 according to whether metadata exists.
- When `use_cache=false`, search LinkedIn Jobs Search, Glassdoor Real-Time, and Infojobs through RapidAPI; consolidate duplicate listings; evaluate each listing with LangGraph; generate and store adapted resumes for offers scoring at least `min_score`; and persist normalized jobs.
- Implement `Rapid_API_Finder` methods for each provider (`get_linkedIn_jobs`, `get_glassdoor_jobs`, `get_infojobs_jobs`) and `consolidate_jobs`; keep provider hosts and request details aligned with `rapidAPI.md`.
- Persist below-threshold evaluations with their score and core offer data, omitting `employees`, `salary_range`, and `adapted_resume`.
- Store the requested geographical search criterion separately as `search_location`; preserve the provider's geographical offer value in `location`.
- When `use_cache=true`, query MongoDB only and never call RapidAPI or LangGraph.
- Query cached jobs only for the authenticated email, exact role and `search_location` criteria, and time window.
- Apply `min_score` inclusively so only offers scoring at least the threshold are returned.
- Return an empty list with HTTP 200 and success status when no offers match.
- Return `job_offer_id`, `role_title`, `company`, `location`, `presence`, `published_date`, `description`, `employees`, `salary_range`, `score`, and `adapted_resume`. Serialize ZIP description bytes as base64 in the JSON response.
- Wrap the list in `{status: "SUCCESS", job_offers: [...]}`; empty results use the same envelope with an empty list.
- Set `adapted_resume` to the direct route URL `/api/v1/resumes/{user-email}/job-offer/{job_offer_id}?format=pdf`.

`get_time_stamp(time_range)` returns the UTC cutoff: current UTC seconds minus the parsed day or hour interval.

Response fields:

```text
job_offer_id
role_title
company
location
presence
published_date
description
employees
salary_range
score
adapted_resume
```

### Cover Letter

**GET `/cover-letter/{job_offer_id}`**

- Validate `job_offer_id` as a UUID and resolve the offer by that path parameter.
- Accept optional `user_prompt`.
- Find the offer and verify it belongs to the authenticated email; return 403 for another user's offer.
- Find and read the user's resume.
- Convert the resume to Markdown if needed.
- Ask LangGraph to generate plain text using the job description and optional `user_prompt`.
- The service returns generated text; stage it for `FileResponse` with `Content-Type: text/plain` and clean up the temporary artifact after the response is sent.

### Adapted Resume

**GET `/resumes/{user-email}/job-offer/{job_offer_id}`**

- Confirm path `user-email` equals JWT email, otherwise return 403.
- Validate optional `user_prompt` and `format=pdf|docx|md`.
- Find the offer and verify ownership.
- Without `user_prompt`, return the stored PDF when `format=pdf`; convert it to DOCX or Markdown when another supported format is requested.
- With `user_prompt`, pass the user's resume, job description, and prompt to LangGraph, convert the result to the requested format, and return the file.
- Missing offer or resume metadata returns 404; missing source or generated files that contradict metadata return 500.

## Agent Integration

Encapsulate all LangGraph SDK access in `agent_client.py`; keep RapidAPI provider access and normalization in `rapid_api_finder.py`.

Isolation boundaries must allow test doubles to replace:

- Each RapidAPI provider request and cross-provider consolidation
- Offer evaluation
- Adapted-resume generation
- Cover-letter generation

Do not expose provider or agent results directly. Normalize provider listings before evaluation, validate LangGraph output, and persist mapped fields. Treat RapidAPI or LangGraph unavailability as explicit service failures with 503 responses.

## Response and Error Handling

- JSON success responses contain `status: "SUCCESS"`.
- JSON errors contain `status: "FAILURE"` and a descriptive `detail`.
- File endpoints return the requested file content directly with an appropriate media type and filename; `GET /resumes/{email}?download=false` returns JSON metadata only.
- 400: missing or invalid input.
- 401: missing, malformed, invalid, expired, wrong-issuer, or wrong-audience JWT.
- 403: authenticated user requests another user's resource.
- 404: missing profile, resume, or offer.
- 409: duplicate initial resume upload.
- 500: resume metadata persistence failure or metadata/filesystem inconsistency.
- 503: Keycloak JWKS, RapidAPI, or LangGraph unavailable.

## Phase 0: Research

See [research.md](./research.md). It covers:

- uv and Python 3.12+
- FastAPI project structure and route versioning
- Keycloak JWKS caching and claim validation
- Beanie and MongoDB collection boundaries
- Local files and conversion choices
- RapidAPI provider contracts and consolidation
- Time-range calculation
- LangGraph evaluation, document generation, and cache behavior
- File response formats and ownership checks
- Testing with mocks and Testcontainers

## Phase 1: Design Artifacts

- Data model: [data-model.md](./data-model.md)
- API contract: [contracts/openapi.yaml](./contracts/openapi.yaml)
- Quickstart: [quickstart.md](./quickstart.md)

Update these artifacts from the existing stale planning prompt details:

- Use the `resume` multipart field for resume POST/PUT; resume metadata retrieval uses `GET /resumes/{email}`.
- Use `/resumes/{email}`, `/cover-letter/{job_offer_id}`, and `/resumes/{user-email}/job-offer/{job_offer_id}` route names.
- Use a `{status: "SUCCESS", job_offers: [...]}` response envelope, with `job_offer_id`, `role_title`, `company`, `location`, `presence`, `published_date`, ZIP-compressed `description`, `employees`, `salary_range`, `score`, and `adapted_resume` fields for qualified offers.
- Use the prompt's `/api/v1/resumes/{user-email}/job-offer/{job_offer_id}?format=pdf` URL for `adapted_resume`.
- Use `format` and `download` for resume downloads; specifying `format` with `download=false` is invalid.
- Use `user_prompt` for cover letters and adapted resumes; cover letters are returned as `text/plain` files.
- Validate JWT audience using the configured `KEYCLOAK_AUDIENCE`.
- Keep cache requests independent of RapidAPI and LangGraph calls.

## Implementation Sequence

1. Scaffold uv, settings, logging, FastAPI application, MongoDB/Beanie startup, and common error handling.
2. Implement and test Keycloak JWKS authentication and claim ownership.
3. Implement `Local_File`, converters, and time-range utilities.
4. Implement profile model, service, controller, and tests.
5. Implement resume model, service, multipart upload/replacement/download, and tests.
6. Implement job model, RapidAPI provider clients and consolidation, agent evaluation, fresh search, cache query, and tests.
7. Implement cover-letter and adapted-resume workflows and tests.
8. Conform OpenAPI artifacts and run unit and integration validation.
