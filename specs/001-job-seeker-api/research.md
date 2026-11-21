# Phase 0 — Research and Decisions

**Feature**: `001-job-seeker-api` | **Date**: 2026-11-22
**Inputs**: [spec.md](./spec.md), `/speckit-prompts/plan.md`, [README.md](../../README.md), and the project constitution.

## D1 — Python and package management

- **Decision**: Python 3.12+ with uv, a root `pyproject.toml`, and a committed lockfile.
- **Rationale**: The planning prompt explicitly selects uv and Python 3.12+; a single tool manages dependencies and reproducible commands.
- **Alternatives**: pip/venv, Poetry, PDM.

## D2 — FastAPI structure and API version

- **Decision**: Follow the README `src/app` layout. Mount business routes below `/api/v1`; expose the generated OpenAPI document at `/api/v1/openapi`.
- **Rationale**: Keeps the service versionable and complies with the documented repository structure.
- **Alternatives**: Unversioned endpoints (rejected because the planning prompt requires a v1 API).

## D3 — Authentication and identity claims

- **Decision**: A shared FastAPI dependency uses `HTTPBearer`; `security.py` fetches JWKS with httpx, caches keys in memory, and uses `python-jose[cryptography]` to validate signature, expiration, issuer (`ISSUER`), and audience (`EXPECTED_AUDIENCE`). Claims expose Keycloak `sub` as `userId` and `email` as the preferred user identifier.
- **Rationale**: Matches the updated planning prompt. Identity fields supplied by clients must match the validated claims and cannot select another user's resources.
- **Failure behavior**: Missing, malformed, invalid, expired, wrong-issuer, or wrong-audience tokens return 401. A JWKS retrieval outage returns 503; never treat an unverifiable token as authenticated.
- **JWKS caching**: Cache keys in process to avoid a remote request per API call. Refresh once when a token's `kid` is not present; if the key is still unknown, reject the token.
- **Alternatives**: Fetch keys on every request (unnecessary latency); third-party auth middleware (adds an abstraction not required by the project).

## D4 — Configuration

- **Decision**: Load settings centrally through pydantic-settings. Derive `ISSUER` from `KEYCLOAK_URL` and `REALM`, and derive `JWKS_URL` from `ISSUER`; allow explicit deployment overrides. Store only placeholders in `.env.example`.
- **Required settings**: Keycloak URL/realm/issuer/JWKS/audience, MongoDB URL/database, file storage root, LangGraph URL/assistant ID, and `MIN_RESUME_SCORE` defaulting to `0.5`.
- **Alternatives**: Hard-code endpoints or commit environment secrets (rejected).

## D5 — MongoDB and Beanie collections

- **Decision**: Initialize asynchronous Beanie documents at application startup. Use separate `profiles`, `resumes`, and `jobs` collections.
  - `profiles` is keyed by Keycloak `userId` and stores `email` and optional `credit`.
  - `resumes` is keyed by `email` and stores the PDF file name in `resume` and an ISO-8601 UTC `last_updated`.
  - `jobs` stores offers per email, including UUID offer id, query fields, agent response fields, score, ZIP-compressed description, adapted-resume URL, and discovery timestamp.
- **Rationale**: Collection names and field ownership follow the updated planning prompt. Resume bytes are stored on the file system, not duplicated in MongoDB.
- **Alternatives**: Put all user/resume data in a single collection (rejected: prompt specifies profile and resume collections); MongoDB GridFS (rejected: prompt specifies local files).

## D6 — Local files and conversion

- **Decision**: Implement `Local_File` for byte-oriented read/write/delete operations. Store original resumes as PDFs under `STORAGE_ROOT/{email-with-@-replaced}/`. Implement `PDF_Conversor` with DOCX-to-PDF, PDF-to-Markdown, and Markdown-to-PDF conversions.
- **Conversion tools**: LibreOffice headless for DOCX-to-PDF, PyMuPDF4LLM for PDF-to-Markdown, and `markdown` plus WeasyPrint for Markdown-to-PDF.
- **Rationale**: Converts all accepted uploads to the PDF form required by download endpoints and provides Markdown inputs for the LangGraph agent.
- **Replacement invariant**: Validate and convert the incoming file before removing/replacing the previous PDF; update MongoDB metadata only after the new file is safely written.
- **Alternatives**: Store files in MongoDB/GridFS or use a cloud object store (not in the requested stack).

## D7 — Job search validation and time range

- **Decision**: Require `role_search_string`, `location`, and `time_range`. Accept letters and spaces for role search; accept free text for location; match time range against `^\d{2}[DH]$`. `D` denotes days and `H` hours. `min_score` is a float in `[0, 1]`, defaulting to `MIN_RESUME_SCORE=0.5`; `use_cache` defaults to false.
- **Time helper**: `get_time_stamp(time_range: str) -> str` converts the interval to seconds, subtracts it from current UTC time, and returns a UTC-formatted timestamp for cache cutoff comparisons.
- **Rationale**: These names, validation rules, and defaults are specified in the updated planning prompt and now reflected in the spec.
- **Alternatives**: `role_title`, named ranges such as `last_7_days`, or an unconstrained score (superseded by the updated prompt).

## D8 — Agent integration and offer caching

- **Decision**: Wrap `langgraph-sdk` in a single `agent_client.py`. Services pass resume Markdown, role search, location, time range/minimum score, job description, and optional user guidance as appropriate. Exact graph-specific input/output keys remain for the implementation tasks.
- **Fresh-fetch flow**: Load the user's resume PDF, convert to Markdown, call the agent, convert adapted resume Markdown to PDF, compress descriptions, persist normalized jobs, then build the response through the cache query path.
- **Cache flow**: When `use_cache=true`, do not call the agent. Query `jobs` for matching owner, role search, location, and time window; apply the minimum score filter.
- **Offer IDs**: Generate a UUID for each persisted result and include it in the API response so cover-letter and adapted-resume requests can resolve the offer.
- **Alternatives**: Return raw agent responses (rejected: persisted cache and normalized response are required); call the agent on cache misses (rejected: cache mode must avoid agent calls).

## D9 — Request/response contracts

- **Decision**: JSON endpoints use a `SUCCESS` envelope and errors use `FAILURE` plus `detail` and the matching HTTP status. File endpoints return multipart/form-data with a status part and a file part. Job descriptions are ZIP-compressed for storage and base64-encoded in the JSON offer representation.
- **Rationale**: The updated planning prompt requires status envelopes and multipart file returns; JSON cannot directly carry BSON binary data.
- **Alternatives**: Bare JSON lists or RFC 7807 problem responses (rejected because they conflict with the prompt's envelope).

## D10 — File metadata and ownership

- **Decision**: The `profiles` collection owns stable profile data (`userId`, email, credit). The `resumes` collection owns resume metadata (`email`, file name, last-updated time); resume uploads do not add resume metadata fields to the profile document. The JWT email is authoritative for file paths and job ownership.
- **Rationale**: Aligns the updated spec with the updated planning prompt and separates profile identity from resume state.

## D11 — Error handling

- **Decision**: Use consistent HTTP errors: 400 invalid request, 401 authentication failure, 403 ownership mismatch, 404 missing resource, 409 duplicate initial upload, 500 MongoDB/filesystem inconsistency, and 503 Keycloak or agent unavailable.
- **Rationale**: Implements specified scenario outcomes and makes infrastructure failures explicit.

## D12 — Tests

- **Decision**: Use pytest and pytest-asyncio. Unit tests stub services, repositories, file/conversion helpers, and the auth dependency. Integration tests exercise API routes with Testcontainers MongoDB and mocked Keycloak JWKS/LangGraph calls.
- **Rationale**: Required by Constitution IV and the planning prompt.
- **Alternatives**: Mock MongoDB for integration tests (rejected: Testcontainers exercises real MongoDB/Beanie behavior).
