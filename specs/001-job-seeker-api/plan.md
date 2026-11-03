# Implementation Plan: Job Seeker Backend API

**Branch**: `001-job-seeker-api` | **Date**: 2026-11-02 | **Updated**: 2026-11-03 (`location`/`presence` added to the `jobs` collection and job-offer responses, mandatory `location` query parameter on `GET /job-offers`, `min_score` defaulting to `MIN_RESUME_SCORE` and fed to the AI agent) | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-job-seeker-api/spec.md` and implementation notes from `/speckit-prompts/plan.md`

## Summary

FastAPI backend exposing a versioned REST API (`/api/v1`) that lets Keycloak-authenticated users upload, replace, and download their resume (stored as PDF on the local file system, metadata in MongoDB via Beanie), fetch job offers qualified against their resume by an external LangGraph agent — filtered by a mandatory `location` query parameter and carrying `location` and `presence` (`on-site`/`hybrid`/`remote`/`unknown`) details, persisting offers and per-user scores in MongoDB — and download agent-generated cover letters and adapted resumes. HTTP concerns stay in endpoint controllers; business logic lives in services; file-system and file-conversion concerns are encapsulated in the `Local_File` and `PDF_Conversor` helper classes.

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**: FastAPI, Uvicorn, Beanie (MongoDB ODM over Motor), Pydantic v2 + pydantic-settings, python-jose[cryptography], httpx, langgraph-sdk, python-multipart, pymupdf4llm, Markdown + WeasyPrint; packages managed with uv

**Storage**: MongoDB collections `resumes` and `jobs` (via Beanie; `jobs` is per-user and doubles as the cache store); local file system with per-user folders under `resumes/` for resume PDFs and adapted-resume PDFs

**Testing**: pytest + pytest-asyncio; unit tests with stubs; integration tests with mocks and Testcontainers (MongoDB)

**Target Platform**: Linux server

**Project Type**: Backend web service (REST API)

**Performance Goals**: Per spec success criteria — resume upload ≤ 5 s (SC-001), resume download ≤ 3 s (SC-002), job offers ≤ 30 s including agent latency (SC-003), cover letter and adapted resume ≤ 15 s (SC-004, SC-005)

**Constraints**: All endpoints protected by Keycloak JWT verified against JWKS; user email from JWT claims is the only user identifier; uploads limited to pdf/docx/md, max 10 MB; API versioned under `/api/v1`; OpenAPI document served at `GET /api/v1/openapi`

**Scale/Scope**: Single backend instance serving many users; Keycloak server and LangGraph agent are external dependencies assumed deployed and reachable

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **Principle I (User Authentication via Keycloak)**: PASS. Every endpoint is protected by a FastAPI dependency (`Depends` + `HTTPBearer`) that verifies the JWT signature against Keycloak's JWKS endpoint and injects the token claims; the email claim is the preferred user identifier (FR-004, FR-005, FR-013, FR-016).
- **Principle II (RESTful External APIs)**: PASS. The backend's only external dependencies are Keycloak (standard OIDC/JWKS REST endpoints, accessed via httpx) and the LangGraph agent (accessed via the official LangGraph SDK, which wraps the agent's REST API). Job-portal access options (`rapidAPI.md`) are agent-side concerns, out of this backend's scope.
- **Principle III (SOLID / Separation of Concerns)**: PASS. Controller-service pattern per endpoint: controllers verify authentication and validate input; services orchestrate business logic; data access is encapsulated in Beanie documents and the `Resume` repository class; file-system and conversion concerns are isolated in `Local_File` and `PDF_Conversor`.
- **Principle IV (Unit and Integration Tests Are Mandatory)**: PASS. Every endpoint gets unit tests (stubbed services/dependencies) and integration tests (Testcontainers MongoDB, mocked Keycloak JWKS and LangGraph agent).
- **Technical Constraint (FastAPI, README structure)**: PASS. Source layout follows `README.md` (`src/app/...`, `src/tests/...`) with HTTP handling separate from business logic.

*Post-Phase-1 re-check*: PASS — no design decision introduced a violation. See Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/001-job-seeker-api/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── openapi.yaml
└── tasks.md              # Generated later by /speckit.tasks
```

### Source Code (repository root)

```text
src/
├── app/
│   ├── main.py                      # FastAPI app, router registration, exception handlers, openapi_url
│   ├── api/
│   │   ├── deps.py                  # JWT auth dependency (HTTPBearer + JWKS verification), current-user claims
│   │   └── v1/
│   │       ├── router.py            # combines v1 endpoint routers under /api/v1
│   │       └── endpoints/
│   │           ├── resumes.py       # POST/PUT /resumes, GET /resumes/{user_email},
│   │           │                    # GET /resumes/{user_email}/job_offer/{job_offer_id}
│   │           ├── job_offers.py    # GET /job-offers
│   │           └── cover_letters.py # GET /cover-letter
│   ├── core/
│   │   ├── config.py                # pydantic-settings: Keycloak, MongoDB, storage, agent env vars
│   │   ├── security.py              # JWKS fetch + in-memory cache, python-jose token verification
│   │   └── logging.py
│   ├── db/
│   │   └── mongo.py                 # Motor client + init_beanie document registration
│   ├── models/
│   │   ├── resume.py                # Resume document (resumes collection) + Resume repository class
│   │   └── job.py                   # Job document (jobs collection, per-user, cache store)
│   ├── schemas/
│   │   ├── common.py                # SUCCESS/FAILURE response envelope, error schema
│   │   ├── resumes.py
│   │   └── job_offers.py
│   └── services/
│       ├── local_file.py            # Local_File: read/write/delete on the file system
│       ├── pdf_conversor.py         # PDF_Conversor: docx_to_pdf, pdf_to_markdown, markdown_to_pdf
│       ├── time_utils.py            # get_time_stamp(time_range) -> UTC timestamp string
│       ├── agent_client.py          # LangGraph SDK wrapper (job offers, cover letter, adapted resume)
│       ├── resume_service.py
│       ├── job_offer_service.py
│       └── cover_letter_service.py
├── migrations/                      # reserved; MongoDB indexes are created by Beanie at startup
└── tests/
    ├── unit/
    └── integration/
```

**Structure Decision**: Follow the repository README layout (`src/app`, `src/tests`) with one endpoint module per API area and one service module per business capability, per the controller-service pattern mandated by `speckit-prompts/plan.md`. Shared infrastructure classes (`Local_File`, `PDF_Conversor`, `agent_client`) live in `services/` and are injected into the domain services.

## Phase 0: Research and Decisions

See [research.md](./research.md). Resolved unknowns include: the file-conversion stack (docx↔pdf↔markdown), JWKS caching strategy, the file-system layout under the `resumes/` root folder, the `time_range` format and `get_time_stamp` helper, the `use_cache` flow (cache read vs AI-agent fetch over the per-user `jobs` collection), the SUCCESS/FAILURE response envelope, and the adapted-resume endpoint design (US7).

## Phase 1: Design Outputs

- Data model: [data-model.md](./data-model.md)
- API contract: [contracts/openapi.yaml](./contracts/openapi.yaml)
- Quickstart and validation steps: [quickstart.md](./quickstart.md)

## Phase 2 Preview (for /speckit.tasks)

Task decomposition should prioritize:

1. Project scaffolding: uv/pyproject, settings, logging, MongoDB/Beanie init, `Local_File`, `PDF_Conversor`, `get_time_stamp`.
2. Authentication: JWKS cache + JWT dependency + tests.
3. Resume endpoints and services (US1, US2, US3) + tests.
4. Job-offers endpoint (US4, US5): mandatory `location` query parameter, `min_score` defaulting to `MIN_RESUME_SCORE`, agent client fed with `location` + `min_score`, `get_job_offers_from_ai_agent`, location-aware `get_job_offers_from_cache`, persistence in `jobs` with `location`/`presence`, response mapping + tests.
5. Cover-letter endpoint (US6) + tests.
6. Adapted-resume endpoint (US7) + tests.
7. OpenAPI endpoint behavior, error-envelope consistency, quickstart validation.

## Complexity Tracking

No constitution violations identified.
