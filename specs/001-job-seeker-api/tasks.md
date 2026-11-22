# Tasks: Job Seeker Backend API

**Feature**: `001-job-seeker-api`
**Branch**: `001-job-seeker-api`
**Inputs**: [spec.md](./spec.md), [plan.md](./plan.md), [data-model.md](./data-model.md), [contracts/openapi.yaml](./contracts/openapi.yaml)

## Phase 1: Setup

- [ ] T001 Create the uv-managed Python 3.12+ project in `pyproject.toml` and commit `uv.lock`.
- [ ] T002 Create the application and test directory scaffold in `src/app/` and `src/tests/`.
- [ ] T003 Add the `.env.example` file with Keycloak, MongoDB, storage, LangGraph, and `MIN_RESUME_SCORE` settings.
- [ ] T004 [P] Add central pydantic-settings configuration in `src/app/core/config.py`.
- [ ] T005 [P] Add structured logging setup in `src/app/core/logging.py`.
- [ ] T006 Create the FastAPI app, exception handlers, and `/openapi` configuration in `src/app/main.py`.
- [ ] T007 Create the versioned API router and mount it under `/api/v1` in `src/app/api/v1/router.py`.

## Phase 2: Foundational Infrastructure

- [ ] T008 Implement MongoDB startup/shutdown initialization and Beanie document registration in `src/app/db/mongo.py`.
- [ ] T009 [P] Implement Beanie `Profile`, `Resume`, and `Job` persistence models in `src/app/models/`.
- [ ] T010 [P] Implement common Pydantic success/error schemas in `src/app/schemas/common.py`.
- [ ] T011 Implement a shared Keycloak bearer-token dependency in `src/app/api/deps.py`.
- [ ] T012 Implement JWKS retrieval and caching, signature verification, expiration and issuer validation in `src/app/core/security.py`.
- [ ] T013 Implement ownership helpers that compare JWT `sub`/`email` claims with submitted or path identities.
- [ ] T014 Implement `Local_File` read, write, and delete operations in `src/app/services/local_file.py`.
- [ ] T015 Implement PDF, DOCX, and Markdown converter components in `src/app/services/converters.py`.
- [ ] T016 Implement `get_time_stamp(time_range)` and time-range validation in `src/app/services/time_utils.py`.
- [ ] T017 Implement LangGraph client boundaries and testable adapter functions in `src/app/services/agent_client.py`.
- [ ] T018 [P] Add unit tests for settings, logging, JWT dependencies, ownership checks, and error responses in `src/tests/unit/`.
- [ ] T019 [P] Add unit tests for filesystem operations, converters, and time-range calculations in `src/tests/unit/`.
- [ ] T020 Add Testcontainers MongoDB fixtures and mocked Keycloak/LangGraph fixtures in `src/tests/integration/`.

**Checkpoint**: Application setup, persistence, authentication, file, time, and agent boundaries are available for user-story implementation.

## Phase 3: User Story 1-3 — Profile Management (Priority: P1)

**Goal**: Create, update, and retrieve the authenticated user's profile.

**Independent Test**: Authenticate a test user, create a profile, patch credit, retrieve it, and verify ownership and 401/403/404 behavior.

- [ ] T021 [P] [US1] Implement profile request/response Pydantic schemas in `src/app/schemas/profiles.py`.
- [ ] T022 [P] [US1] Implement profile Beanie CRUD operations in `src/app/services/profile_service.py`.
- [ ] T023 [US1] Implement protected `POST /api/v1/profile` and `POST /profile` route behavior in `src/app/api/v1/endpoints/profiles.py`.
- [ ] T024 [US2] Implement protected `PATCH /api/v1/profile` with optional numeric credit in `src/app/services/profile_service.py` and `src/app/api/v1/endpoints/profiles.py`.
- [ ] T025 [US3] Implement protected `GET /api/v1/profile` selected by JWT `userId` in `src/app/api/v1/endpoints/profiles.py`.
- [ ] T026 [P] [US1] Add profile unit tests for creation, identity mismatches, unauthenticated requests, and persistence calls.
- [ ] T027 [P] [US2] Add profile unit tests for credit updates and missing-profile 404 behavior.
- [ ] T028 [P] [US3] Add profile integration tests for creation, update, retrieval, authentication, and ownership.

**Checkpoint**: Profile stories are independently usable and tested.

## Phase 4: User Story 4-6 — Resume Upload, Replacement, and Download (Priority: P1/P2)

**Goal**: Upload, replace, and download PDF/DOCX/Markdown resumes without allowing cross-user access.

**Independent Test**: Upload a supported resume, replace it, download it in each format, and verify empty/unsupported/duplicate/missing/403 behavior.

- [ ] T029 [P] [US4] Implement resume request schemas and metadata mapping in `src/app/schemas/resumes.py`.
- [ ] T030 [P] [US4] Implement resume metadata CRUD in `src/app/services/resume_service.py`.
- [ ] T031 [US4] Implement protected multipart `POST /api/v1/resumes` with non-empty PDF/DOCX/MD validation and 409 duplicate handling.
- [ ] T032 [US5] Implement protected multipart `PUT /api/v1/resumes` that validates before replacement and returns 404 for missing resume.
- [ ] T033 [US6] Implement protected `GET /api/v1/resumes/{user-email}` with ownership validation, `format` validation, and `download` behavior.
- [ ] T034 [US6] Implement resume format conversion and direct file responses for PDF, DOCX, and Markdown downloads.
- [ ] T035 [US6] Implement 500 metadata/filesystem inconsistency handling for missing resume artifacts.
- [ ] T036 [P] [US4] Add unit tests for supported/unsupported/empty uploads and duplicate initial uploads.
- [ ] T037 [P] [US5] Add unit tests for safe replacement and missing-prior-resume 404 behavior.
- [ ] T038 [P] [US6] Add unit/integration tests for PDF/DOCX/MD downloads, inline mode, missing files, and ownership mismatches.

**Checkpoint**: Resume workflows are complete and independently testable.

## Phase 5: User Stories 7-8 — Fresh and Cached Job Offers (Priority: P2)

**Goal**: Find and evaluate offers through LangGraph or return matching cached offers without agent calls.

**Independent Test**: Seed a resume, run fresh and cache searches, verify offer fields/filters, empty success responses, and that cached mode never invokes LangGraph.

- [ ] T039 [P] [US7] Implement job-offer Pydantic query and response schemas in `src/app/schemas/job_offers.py`.
- [ ] T040 [P] [US7] Implement job Beanie persistence and cache query operations in `src/app/models/job.py` and `src/app/services/job_offer_service.py`.
- [ ] T041 [US7] Implement mandatory query validation for `role_search_string`, `location`, and `time_range`.
- [ ] T042 [US7] Implement optional `min_score` and `use_cache` parsing with defaults.
- [ ] T043 [US7] Implement fresh LangGraph search, offer normalization, adapted-resume generation, and job persistence.
- [ ] T044 [US8] Implement cache-only search that filters by owner, role, location, time cutoff, and minimum score.
- [ ] T045 [US7] Implement protected `GET /api/v1/job-offers` and service dispatch for fresh versus cache modes.
- [ ] T046 [US7] Implement 404 missing-resume behavior and 503 LangGraph failure handling.
- [ ] T047 [US7] Add unit tests for query validation, time windows, score filtering, fresh agent dispatch, and empty success responses.
- [ ] T048 [US8] Add integration tests proving cache mode does not invoke LangGraph for cache hits and cache misses.

**Checkpoint**: Fresh and cached job-offer flows are independently functional and verified.

## Phase 6: User Story 9 — Cover Letters (Priority: P3)

**Goal**: Generate a plain-text cover letter for an owned job offer using the user's resume and optional prompt.

**Independent Test**: Seed an offer and resume, call `GET /cover_letter`, and verify text content, prompt forwarding, missing offer/resume, invalid ID, and authentication outcomes.

- [ ] T049 [US9] Implement `GET /api/v1/cover_letter` controller validation for `job_offer_id` and `user_prompt`.
- [ ] T050 [US9] Implement cover-letter service offer/ownership/resume lookups and LangGraph generation in `src/app/services/cover_letter_service.py`.
- [ ] T051 [US9] Implement plain-text file response handling and 404/500/503 failures.
- [ ] T052 [P] [US9] Add unit tests for missing/invalid offer ID, missing resume, prompt forwarding, and generated text.
- [ ] T053 [P] [US9] Add integration tests for authenticated cover-letter downloads and unauthorized/forbidden cases.

**Checkpoint**: Cover-letter generation is complete and independently testable.

## Phase 7: User Story 10 — Adapted Resumes (Priority: P3)

**Goal**: Download the pre-generated adapted resume or generate a prompted variant in the requested format.

**Independent Test**: Seed an owned adapted resume and offer, download it unchanged, regenerate it with `user_prompt`, verify format conversion and 403/404/401 outcomes.

- [ ] T054 [US10] Implement `GET /api/v1/resumes/{user-email}/job_offer/{job_offer_id}` controller validation.
- [ ] T055 [US10] Implement adapted-resume lookup and ownership checks in `src/app/services/resume_service.py`.
- [ ] T056 [US10] Implement prompted LangGraph regeneration and PDF/DOCX/Markdown conversion.
- [ ] T057 [US10] Implement direct file responses and 404/500/503 error handling.
- [ ] T058 [P] [US10] Add unit tests for stored-file reuse, prompt-driven generation, format conversion, and ownership mismatches.
- [ ] T059 [P] [US10] Add integration tests for adapted-resume downloads, nonexistent offers, another user's email, and invalid JWTs.

**Checkpoint**: Adapted-resume workflows are complete and independently testable.

## Phase 8: Polish and Cross-Cutting Conformance

- [ ] T060 Add final OpenAPI route conformance checks against `contracts/openapi.yaml`, including `/openapi` and `/api/v1` server behavior.
- [ ] T061 [P] Verify route names and parameters use `cover_letter`, `job_offer`, `user_prompt`, `format`, `download`, and `use_cache`.
- [ ] T062 [P] Verify success/error envelopes and HTTP statuses across all endpoints.
- [ ] T063 [P] Add security tests for missing, malformed, invalid, expired, and wrong-issuer JWTs.
- [ ] T064 Run the smallest targeted unit and integration suites, then address failures.
- [ ] T065 Update the quickstart and README with final commands and environment variables.
- [ ] T066 Perform final cross-artifact validation for spec, plan, data model, OpenAPI contract, and quickstart consistency.

## Dependencies

1. Setup (T001-T007) and foundational infrastructure (T008-T020) must be complete before endpoint stories.
2. Profile, resume, and job-offer stories share authentication and database foundations.
3. User Story 7 fresh job searches must complete adapted-resume persistence before cover-letter/adapted-resume workflows can rely on job records.
4. User Story 8 cache behavior depends on User Story 7 persistence but can be implemented and tested independently after job persistence exists.
5. User Story 9 cover letters depend on job and resume artifacts.
6. User Story 10 adapted resumes depend on job, resume, and converter artifacts.

## Parallel Execution Opportunities

- T004-T005 settings and logging can run in parallel.
- T009-T010 persistence models and common schemas can run in parallel.
- T018-T020 test foundations can be developed alongside independent infrastructure work.
- T021-T022 profile schemas and services can run in parallel.
- T029-T030 resume schemas and metadata CRUD can run in parallel.
- T039-T040 job schemas and persistence can run in parallel.
- Cover-letter and adapted-resume test tasks can run in parallel after their shared offer/resume foundations exist.

## Implementation Strategy

1. Complete Phase 1 and Phase 2 before implementing user stories.
2. Deliver profiles (US1-US3) first as the smallest vertical profile slice.
3. Deliver resume upload/replacement/download (US4-US6) next.
4. Implement fresh job offers (US7), then cache-only behavior (US8), with explicit tests that cache mode never invokes LangGraph.
5. Add cover letters (US9) and adapted resumes (US10).
6. Finish with OpenAPI, security, integration, quickstart, and cross-artifact validation.
