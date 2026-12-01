# Phase 0 — Research and Decisions

**Feature**: `001-job-seeker-api` | **Date**: 2026-12-01
**Inputs**: [spec.md](./spec.md), `/speckit-prompts/plan.md`, [README.md](../../README.md), and the project constitution.

## D1 — Python and package management

- **Decision**: Python 3.12+ with uv, a root `pyproject.toml`, and a committed lockfile.
- **Rationale**: The planning prompt explicitly selects uv and Python 3.12+; a single tool manages dependencies and reproducible commands.
- **Alternatives**: pip/venv, Poetry, PDM.

## D2 — FastAPI structure and API version

- **Decision**: Follow the README `src/app` layout. Mount business routes below `/api/v1`; expose the generated OpenAPI document at `/openapi`.
- **Rationale**: Keeps the service versionable and complies with the documented repository structure.
- **Alternatives**: Unversioned endpoints (rejected because the planning prompt requires a v1 API).

## D3 — Authentication and identity claims

- **Decision**: A shared FastAPI dependency uses `HTTPBearer`; `security.py` fetches JWKS with httpx, caches keys in memory, and uses `python-jose[cryptography]` to validate signature, expiration, issuer (`ISSUER`), and audience (`KEYCLOAK_AUDIENCE`). Claims expose Keycloak `sub` as `userId` and `email` as the preferred user identifier.
- **Rationale**: Matches the updated planning prompt. Identity fields supplied by clients must match the validated claims and cannot select another user's resources.
- **Failure behavior**: Missing, malformed, invalid, expired, wrong-issuer, or wrong-audience tokens return 401. A JWKS retrieval outage returns 503; never treat an unverifiable token as authenticated.
- **JWKS caching**: Cache keys in process to avoid a remote request per API call. Refresh once when a token's `kid` is not present; if the key is still unknown, reject the token.
- **Alternatives**: Fetch keys on every request (unnecessary latency); third-party auth middleware (adds an abstraction not required by the project).

## D4 — Configuration

- **Decision**: Load settings centrally through pydantic-settings. Derive `ISSUER` from `KEYCLOAK_URL` and `REALM`, derive `JWKS_URL` from the issuer, and require `KEYCLOAK_AUDIENCE` to validate JWT audiences. Store only placeholders in `.env.example`.
- **Required settings**: Keycloak URL/realm/issuer/JWKS/audience, MongoDB URL/database, file storage root, RapidAPI key, LangGraph URL/assistant ID, and `MIN_RESUME_SCORE` defaulting to `0.5`.
- **Alternatives**: Hard-code endpoints or commit environment secrets (rejected).

## D5 — MongoDB and Beanie collections

- **Decision**: Initialize asynchronous Beanie documents at application startup. Use the `profile`, `resumes`, and `jobs` collections.
  - `profile` is keyed by Keycloak `userId` and stores `email` and optional `credit`.
  - `resumes` is keyed by `email` and stores the shared base file name in `resume` and an ISO-8601 UTC `last_updated`; the filesystem holds PDF, DOCX, and Markdown variants.
  - `jobs` stores offers per email, including UUID offer id, `role_search_string`, query `search_location`, provider `location`, `role_title`, `presence`, `published_date`, ZIP-compressed `description`, score, optional salary/employee/adapted-resume fields, and discovery timestamp.
- **Rationale**: Collection names and field ownership follow the updated planning prompt. Resume bytes are stored on the file system, not duplicated in MongoDB.
- **Alternatives**: Put all user/resume data in a single collection (rejected: prompt specifies profile and resume collections); MongoDB GridFS (rejected: prompt specifies local files).

## D6 — Local files and conversion

- **Decision**: Implement `Local_File` for byte-oriented read/write/delete operations. Store resumes under `STORAGE_ROOT/{email-with-@-replaced}/`. Implement conversion paths that produce PDF, DOCX, and Markdown variants from any supported upload.
- **Conversion tools**: LibreOffice headless for DOCX-to-PDF, `pdf2docx` for PDF-to-DOCX, PyMuPDF4LLM for PDF-to-Markdown, Pandoc for Markdown/DOCX conversion, and Markdown plus WeasyPrint for Markdown-to-PDF.
- **Rationale**: Supports every accepted upload and download format and provides Markdown inputs for the LangGraph agent.
- **Replacement invariant**: Rename the previous variants to `to_delete.pdf`, `to_delete.docx`, and `to_delete.md` rollback backups before conversion, failing explicitly rather than overwriting existing backup targets. If conversion fails, remove partial new variants and restore the old files. Commit new MongoDB metadata only after all variants exist; if persistence fails, remove the new variants, restore the previous metadata/files, and return 500. Retain backups until the commit succeeds.
- **Alternatives**: Store files in MongoDB/GridFS or use a cloud object store (not in the requested stack).

## D7 — Job search validation and time range

- **Decision**: Require `role_search_string`, geographical search `location`, and `time_range`, with no additional format validation for the search string or location. Store the query location as `search_location` separately from each provider offer's `location`; this keeps cache scoping exact while preserving provider data. Match time range against `^\d{2}[DH]$`. `D` denotes days and `H` hours. `min_score` is a float in `[0, 1]`, defaulting to `MIN_RESUME_SCORE=0.5`; `use_cache` defaults to false.
- **Time helper**: `get_time_stamp(time_range: str) -> str` converts the interval to seconds, subtracts it from current UTC time, and returns a UTC-formatted timestamp for cache cutoff comparisons.
- **Rationale**: These names, validation rules, and defaults are specified in the updated planning prompt and now reflected in the spec.
- **Alternatives**: Named ranges such as `last_7_days`, or an unconstrained score (superseded by the updated prompt).

## D8 — RapidAPI sourcing, agent integration, and offer caching

- **Decision**: Isolate LinkedIn Jobs Search, Glassdoor Real-Time, and Infojobs requests and duplicate consolidation in `rapid_api_finder.py`. Wrap `langgraph-sdk` in `agent_client.py`. Services pass resume Markdown, role search, location, time range/minimum score, job description, and optional user guidance as appropriate. Exact graph-specific input/output keys remain for the implementation tasks.
- **Constitution gate**: The current constitution requires RESTful external APIs, not OpenAPI documentation. Keycloak JWKS retrieval uses its standard HTTP endpoint, and `rapidAPI.md` documents LinkedIn and Glassdoor endpoints; Infojobs endpoint behavior and the LangGraph transport still need confirmation as RESTful. Verify the RESTful behavior of every external integration before implementation; this remains a blocking research item.
- **Fresh-fetch flow**: After the external-service RESTfulness gate passes, fetch and consolidate listings; load the user's resume and convert it to Markdown; evaluate each listing with the agent; convert eligible adapted-resume Markdown to PDF; ZIP-compress the full description and persist normalized jobs, including below-threshold scores; then build `{status: "SUCCESS", job_offers: [...]}` through the cache query path.
- **Cache flow**: When `use_cache=true`, do not call RapidAPI or LangGraph. Query `jobs` for matching owner, role search, exact `search_location`, and time window; apply the inclusive minimum-score filter.
- **Offer IDs and adapted-resume URLs**: Generate a UUID for each persisted result and include it in the API response. Store `adapted_resume` as `/api/v1/resumes/{user-email}/job-offer/{job_offer_id}?format=pdf`, which resolves the generated PDF through the protected route.
- **Alternatives**: Return raw provider/agent responses (rejected: persistence and normalized response are required); invoke external services on cache reads (rejected: cache mode must be offline from both providers and agent).

## D9 — Request/response contracts

- **Decision**: JSON endpoints use a `SUCCESS` envelope and errors use `FAILURE` plus `detail` and the matching HTTP status. File endpoints return requested file content with its format-appropriate media type; cover letters use `text/plain` through `FileResponse`. The ZIP-compressed job description is returned as base64-encoded bytes in JSON.
- **Rationale**: Matches the prompt's direct file-response and compressed-description requirements while preserving explicit JSON error outcomes.
- **Alternatives**: Multipart-wrapped files, bare JSON lists, or RFC 7807 problem responses (rejected because they conflict with the updated prompt or response envelope).

## D10 — File metadata and ownership

- **Decision**: The `profile` collection owns stable profile data (`userId`, email, credit). The `resumes` collection owns resume metadata (`email`, file name, last-updated time); resume uploads do not add resume metadata fields to the profile document. The JWT email is authoritative for file paths and job ownership.
- **Rationale**: Aligns the updated spec with the updated planning prompt and separates profile identity from resume state.

## D11 — Error handling

- **Decision**: Use consistent HTTP errors: 400 invalid request, 401 authentication failure, 403 ownership mismatch, 404 missing resource, 409 duplicate initial upload, 500 MongoDB persistence failure or filesystem inconsistency, and 503 Keycloak, RapidAPI, or agent unavailable.
- **Rationale**: Implements specified scenario outcomes and makes infrastructure failures explicit.

## D12 — Tests

- **Decision**: Use pytest and pytest-asyncio. Unit tests stub services, repositories, file/conversion helpers, provider clients, and the auth dependency. Integration tests exercise API routes with Testcontainers MongoDB and mocked Keycloak JWKS, RapidAPI, and LangGraph calls.
- **Rationale**: Required by Constitution IV and the planning prompt.
- **Alternatives**: Mock MongoDB for integration tests (rejected: Testcontainers exercises real MongoDB/Beanie behavior).
