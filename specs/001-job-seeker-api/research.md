# Phase 0 — Research and Decisions

**Feature**: `001-job-seeker-api` | **Date**: 2026-11-02 | **Updated**: 2026-11-03

This document records every decision taken while planning, the rationale, and the alternatives considered. Inputs: [spec.md](./spec.md), `/speckit-prompts/plan.md`, `/speckit-prompts/specify.md`, `/README.md`, `/.specify/memory/constitution.md` (v2.0.0).

## D1 — Package and environment management: uv

- **Decision**: Use `uv` with a root `pyproject.toml` for dependency management, locking (`uv.lock`), and running commands (`uv run ...`).
- **Rationale**: Mandated by the technical stack in `/speckit-prompts/plan.md`; fast, reproducible, and replaces pip/venv/pip-tools with one tool.
- **Alternatives**: plain pip + venv (described in README only as a minimal bootstrap), Poetry, PDM.

## D2 — JWT validation: python-jose + httpx with an in-memory JWKS cache

- **Decision**: A FastAPI dependency (`app/api/deps.py`) uses `HTTPBearer` to extract the `Authorization: Bearer <token>` header. `app/core/security.py` fetches Keycloak's public keys from `JWKS_URL` via httpx, caches them in memory, and verifies signature, expiration, issuer, and audience with python-jose. The decoded claims (`sub` → userId, `email`) are injected into controllers.
- **Rationale**: Exactly the pattern mandated by `/speckit-prompts/plan.md` and FR-014; caching avoids network latency per request.
- **Details**:
  - JWKS cache is refreshed on `kid` miss (unknown key id → refetch once, then fail) and treated as stale after a configurable TTL (default 1 h).
  - Keycloak unreachable during validation → **503 Service Unavailable** (spec edge case).
  - Expired/invalid token → **401 Unauthorized**.
- **Alternatives**: PyJWT (equivalent; python-jose is mandated), `fastapi-keycloak` (heavier, pulls in an admin client we do not need).

## D3 — Keycloak configuration via environment variables

- **Decision**: Settings (pydantic-settings, `app/core/config.py`) loaded from `.env`:

  ```text
  KEYCLOAK_URL = "http://localhost:8080"
  REALM = "my-company"
  EXPECTED_ISSUER = f"{KEYCLOAK_URL}/realms/{REALM}"   # overridable
  JWKS_URL = f"{EXPECTED_ISSUER}/protocol/openid-connect/certs"  # overridable
  EXPECTED_AUDIENCE = "account"                         # overridable
  MONGODB_URL = "mongodb://localhost:27017"
  MONGODB_DB = "job_seeker"
  STORAGE_ROOT = "resumes"
  LANGGRAPH_URL = "http://localhost:2024"
  LANGGRAPH_ASSISTANT_ID = "job_seeker"
  MAX_UPLOAD_SIZE_MB = "10"
  MIN_RESUME_SCORE = "0.5"
  ```

- **Rationale**: FR-015 names `KEYCLOAK_URL`, `REALM`, `JWKS_URL`, `EXPECTED_ISSUER`; `/speckit-prompts/plan.md` uses `ISSUER`. `EXPECTED_ISSUER` (spec naming) wins; both URLs are derivable but overridable for deployments where the external issuer URL differs from the internal fetch URL. `MIN_RESUME_SCORE` (default `0.5`) provides the default `min_score` for `GET /job-offers` when the query parameter is omitted (updated plan notes).
- **Alternatives**: hard-coding derived URLs only (rejected: container deployments often split internal/external URLs).

## D4 — MongoDB access: Beanie ODM

- **Decision**: Beanie (async, over Motor) with two `Document` classes — `Resume` (collection `resumes`) and `Job` (collection `jobs`) — registered via `init_beanie` at app startup; indexes declared in the document `Settings` and created by Beanie. The `Resume` repository class handles CRUD for both collections, as mandated by the notes.
- **Rationale**: Mandated by the stack (FR-003); async fits FastAPI; document models keep persistence details out of services (Constitution III).
- **Alternatives**: raw Motor/PyMongo (more boilerplate, weaker contracts), SQL + Alembic (rejected by the stack decision; `migrations/` stays reserved).

## D5 — Resume metadata lives in the `resumes` collection

- **Decision**: The `Resume` repository class performs CRUD on the **`resumes`** collection, as mandated by the notes: the collection is named after the resource it represents (resumes, handled at the `/resumes` endpoint). Its schema carries `userId`, `email`, `resume` (stored file name, empty string initially), and `last_updated` (ISO-8601 UTC timestamp). A `resumes` document is upserted on first resume upload.
- **Rationale**: Naming the collection after the resource it represents keeps the data model consistent with the API surface (`/resumes` endpoints).
- **Alternatives**: a `users` collection (rejected: the collection stores resume metadata keyed by user identity, so `resumes` is the consistent name).

## D6 — File-system layout

- **Decision**: Root folder `resumes/` (configurable via `STORAGE_ROOT`, default `resumes`). Each user gets a folder named after their email with `@` replaced by `-`. Paths:
  - Original resume: `resumes/{user-folder}/{file-name}` — always stored as `.pdf` (docx/md converted on upload).
  - Adapted resume: `resumes/{user-folder}/{role_title}_{company}.pdf`.
- **Rationale**: Mandated by the notes: the "File System implementation" section defines the `/resumes/` root and every endpoint section works on `/resumes/{user-email}/...` paths, consistent with the `/resumes` API resource. Keeping the root configurable keeps test/temp storage trivial. The `@` → `-` sanitization rule is applied as specified.
- **Alternatives**: MongoDB GridFS (rejected: stack mandates file system).

## D7 — File conversion stack (`PDF_Conversor`)

- **Decision**:
  - `docx_to_pdf`: LibreOffice headless (`soffice --headless --convert-to pdf`) via subprocess — system dependency documented in quickstart.
  - `pdf_to_markdown`: `pymupdf4llm` (PyMuPDF) — pure wheel, good structure extraction.
  - `markdown_to_pdf`: `markdown` (md → HTML) + `weasyprint` (HTML → PDF).
- **Rationale**: All three are Linux-server friendly and pip-installable (except the LibreOffice binary); no Microsoft Word dependency.
- **Alternatives**: `docx2pdf` (requires Word/LibreOffice anyway, thinner control), `pandoc` (extra binary, heavier), `md2pdf`/`fpdf2` (weaker styling). Conversion failures surface as 500 with a logged cause.

## D8 — `time_range` format and query validation

- **Decision**: `time_range` matches `^\d{2}[DH]$` (e.g., `03D` = last 3 days, `12H` = last 12 hours), validated with a Pydantic pattern. `role_search_string` must be alphabetic (letters and spaces, no digits): pattern `^[A-Za-z][A-Za-z ]*$`. `location` is a mandatory free-text string with no format rules. `min_score` is a float in `[0, 1]`, optional, defaulting to the `MIN_RESUME_SCORE` environment variable (0.5) when omitted; it is fed to the AI agent on fresh fetches and applied as a filter on cache reads. `use_cache` is a boolean query parameter (accepts `true`/`false`), optional, defaulting to `false`. `job_offer_id` must be a UUID. Validation failures → **400 Bad Request**.
- **Rationale**: Formats mandated by `/speckit-prompts/plan.md`; resolves the spec's open `time_range` assumption. The notes renamed the role query parameter from `role_title` (spec wording) to `role_search_string`; the contract uses `role_search_string` and the spec's FR-010 should be read with that name. The updated notes also add the mandatory `location` parameter and the `MIN_RESUME_SCORE` default for `min_score`; the spec's FR-010 should be read with those additions.
- **Alternatives**: enum values like `last_7_days` (mentioned in spec assumptions, superseded by the plan notes).

## D8b — `get_time_stamp` helper

- **Decision**: A shared helper `get_time_stamp(time_range: str) -> str` converts a `^\d{2}[DH]$` value into seconds, subtracts them from the current Unix timestamp, and returns the result as a UTC-formatted string. Used by the job-offer service to compute the cache cutoff and to feed the agent the delta time range.
- **Rationale**: Mandated verbatim by the notes' "Common classes and functions" section.
- **Alternatives**: inlining the computation in the service (rejected: mandated as a shared function, and unit-testable in isolation).

## D9 — Response envelope and error model

- **Decision**: JSON success responses carry `status: "SUCCESS"` plus payload; errors carry `status: "FAILURE"` plus `detail`, returned with the proper HTTP status code via a consistent `HTTPException` handler. File downloads return the file as a `multipart/form-data` response part (per spec) with the success status in a companion part. Status-code matrix per endpoint follows the spec acceptance scenarios: 200 / 400 / 401 / 403 / 404 / 409 / 500 / 503.
- **Rationale**: Envelope mandated by the notes; 403 for cross-user access and 503 for Keycloak/agent outages come from the spec edge cases and FR-016.
- **Alternatives**: RFC 7807 problem+json (rejected: contradicts the mandated envelope).

## D10 — Identity comes from the JWT only

- **Decision**: `POST/PUT /resumes` accept only the file (`UploadFile` via multipart/form-data). No `user_identifier` form field is accepted (the snippet in `/speckit-prompts/specify.md` is superseded). For `GET /resumes/{user_email}` and `GET /resumes/{user_email}/job_offer/{job_offer_id}`, the path value must equal the JWT email claim, otherwise **403 Forbidden**.
- **Rationale**: FR-005 and FR-016; prevents identifier spoofing.
- **Alternatives**: trusting a form/path identifier (rejected: violates FR-016).

## D11 — LangGraph agent integration

- **Decision**: A single `agent_client.py` wraps `langgraph-sdk` (`get_client(url=LANGGRAPH_URL)`), creating a thread per request and invoking the configured assistant. Three operations: `fetch_job_offers(resume_markdown, role_search_string, location, time_range, min_score)`, `generate_cover_letter(resume_markdown, job_description, user_prompt?)`, `adapt_resume(resume_markdown, job_description, user_prompt?)`. Agent unreachable/timeout → **503**. The job-offer fetch feeds the agent the delta time range, the user's resume in markdown, `role_search_string`, `location`, and `min_score`; the agent's returned offers include `location` and `presence` per the assumed schema in the notes. Exact graph inputs/outputs are finalized in the tasks phase.
- **Rationale**: FR-006; isolating the SDK behind one client keeps services testable (stubbed in unit tests, mocked in integration tests).
- **Alternatives**: direct HTTP calls to the agent server (rejected: stack mandates the SDK).

## D12 — Job-offer persistence, cache flow, and response mapping

- **Decision**: The `jobs` collection is per-user and self-sufficient (no `jobs_scored` collection): each document stores `job_offer_id` (UUID generated at creation), `user_email`, `role_search_string`, `role_title`, `company`, `location`, `presence` (`on-site` | `hybrid` | `remote` | `unknown`), `published_date`, zip-compressed `description` (BinData), `employees`, `salary_range`, `score`, `adapted_resume` (download URL), and `time_stamp` (when the offer was found, UTC).
  - `get_job_offers_from_cache(user_email, role_search_string, location, time_range)`: queries `jobs` for the user + search string + location with `time_stamp >= get_time_stamp(time_range)`, applying the `min_score` filter (which defaults to `MIN_RESUME_SCORE` when the query parameter is omitted).
  - `get_job_offers_from_ai_agent(user_email, role_search_string, location, time_range, min_score)`: loads the user's resume, converts it to markdown, feeds the agent (delta time range + resume markdown + `role_search_string` + `location` + `min_score`) via the LangGraph SDK, then for each returned offer: converts `adapted_resume` (markdown bytes) to PDF and stores it per D6, generates its download URL, zip-compresses `description`, and inserts a `jobs` document (including `location` and `presence`).
  - The service (`user_email`, `role_search_string`, `time_range`, `location`, `min_score`, `use_cache`) first reads the user's `resumes` document and returns 404 when its `resume` property is empty. It always returns via `get_job_offers_from_cache` — directly when `use_cache=true`, and after the agent fetch (which populates `jobs`) when `use_cache=false` — so the response is uniformly sourced from MongoDB. The compressed description is returned as base64 (`format: binary` in the contract). Response items include `location` and `presence`.
- **Rationale**: Matches the mandated merged schema and the cache/AI-agent flow; base64 keeps the response valid JSON while preserving the binary payload.
- **Alternatives**: separate `jobs_scored` collection (superseded: the notes merged score into `jobs`), returning agent results directly (rejected: the notes mandate returning from the cache read).

## D13 — Adapted-resume endpoint (US7) design

- **Decision**: `GET /resumes/{user_email}/job_offer/{job_offer_id}` is implemented in the resumes endpoint module. The controller verifies the JWT and that the path email matches the JWT email claim (403 otherwise), and accepts the optional `prompt` query parameter. The service: looks up the job in `jobs` (404 if missing), looks up the resume file name in `resumes` (404 if missing), and loads the resume file (500 if missing on disk). If `prompt` is missing or empty → return the adapted-resume PDF **pointed to by the job document's `adapted_resume` property**, read from the file system; if that file is missing → 500 Internal Server Error advising the client to generate a new adapted resume with a specific prompt. If `prompt` is not empty → convert the resume PDF to markdown, call the agent with resume markdown + job description + prompt, convert the returned markdown to PDF, and return it.
- **Rationale**: Fully specified by the notes; reusing the stored adapted-resume artifact avoids needless agent calls and latency (SC-005). The notes name the query parameter `prompt`; the spec's FR-012 calls it `user_prompt` — the contract exposes `user_prompt` (spec naming) and the spec should be read with that name.
- **Alternatives**: returning the original resume PDF when no prompt is given (rejected: the notes explicitly resolve to the job's `adapted_resume` file); always regenerate (rejected: slower, costs agent calls, and the job-offers flow already stores the adapted PDF).

## D14 — Testing strategy

- **Decision**: pytest + pytest-asyncio.
  - **Unit tests** (`src/tests/unit/`): controllers with stubbed services and stubbed auth dependency; services with stubbed `Local_File`/`PDF_Conversor`/agent client/repositories.
  - **Integration tests** (`src/tests/integration/`): httpx `AsyncClient` against the FastAPI app; MongoDB via Testcontainers (`testcontainers-python`); Keycloak JWKS mocked (httpx mock / respx) with locally signed test JWTs; LangGraph agent mocked at `agent_client` boundary.
- **Rationale**: Constitution IV and the notes' Tests section.
- **Alternatives**: `mongomock` (rejected for integration fidelity — Testcontainers runs real MongoDB).

## D15 — OpenAPI endpoint

- **Decision**: FastAPI is configured with `openapi_url="/api/v1/openapi"` so `GET /api/v1/openapi` returns the generated OpenAPI document; interactive docs stay at `/docs`. `contracts/openapi.yaml` is the design-time contract the implementation must match.
- **Rationale**: FR-002/SC-008 require `GET /openapi`; the versioned prefix follows the README's `/api/v1` decision.
- **Alternatives**: default `/openapi.json` (kept disabled in favor of the spec'd path).
