# Tasks: Job Seeker Backend API

**Feature**: `001-job-seeker-api`
**Branch**: `001-job-seeker-api`
**Inputs**: [spec.md](./spec.md), [plan.md](./plan.md), [data-model.md](./data-model.md), [contracts/openapi.yaml](./contracts/openapi.yaml)

## Phase 1: Setup

- [x] T001 Create the uv-managed Python 3.12+ project in `pyproject.toml` and generate `uv.lock`.
- [x] T002 Create the application and test directory scaffold in `src/app/` and `src/tests/`.
- [x] T003 Add `.env.example` placeholders for Keycloak URL, realm, issuer, JWKS, audience, MongoDB, storage, RapidAPI, LangGraph, and `MIN_RESUME_SCORE`.
- [x] T004 [P] Add central pydantic-settings configuration in `src/app/core/config.py`, including derived Keycloak issuer/JWKS settings, required audience validation, and RapidAPI configuration.
- [x] T005 [P] Add Python logging setup in `src/app/core/logging.py`.
- [x] T006 Create the FastAPI app, exception handlers, and `/openapi` configuration in `src/app/main.py`.
- [x] T007 Create the versioned API router and mount it under `/api/v1` in `src/app/api/v1/router.py`.

## Phase 2: Foundational Infrastructure

- [x] T008 Initialize MongoDB/Beanie at application startup and register the `profile`, `resumes`, and `jobs` documents in `src/app/db/mongo.py`.
- [x] T009 [P] Implement Beanie `Profile`, `Resume`, and `Job` models using the fields and optional below-threshold offer fields in `data-model.md`.
- [x] T010 [P] Implement common Pydantic success and error schemas in `src/app/schemas/common.py`.
- [x] T011 Implement a shared Keycloak bearer-token dependency in `src/app/api/deps.py`.
- [x] T012 Implement JWKS retrieval/caching and JWT signature, expiration, issuer, and audience validation in `src/app/core/security.py`.
- [x] T013 Implement typed user claims and ownership checks for JWT `sub`/email against submitted and path identities.
- [x] T014 Implement safe `Local_File` read, write, rename, and delete operations under the configured storage root in `src/app/services/local_file.py`.
- [x] T015 Implement PDF, DOCX, and Markdown conversion paths so each supported upload can be made available in all three formats in `src/app/services/converters.py`.
- [x] T016 Implement `get_time_stamp(time_range)` and `^\d{2}[DH]$` validation in `src/app/services/time_utils.py`.
- [ ] T017 Verify that Keycloak JWKS, LangGraph, and each RapidAPI provider use RESTful APIs as required by the constitution, including confirming Infojobs endpoint behavior and the LangGraph transport; only after the gate passes, implement `Rapid_API_Finder.get_linkedIn_jobs`, `get_glassdoor_jobs`, `get_infojobs_jobs`, and `consolidate_jobs` in `src/app/services/rapid_api_finder.py`, following `rapidAPI.md`.
- [ ] T018 Implement isolated LangGraph client operations for offer evaluation and adapted-resume/cover-letter generation in `src/app/services/agent_client.py`.
- [x] T019 [P] Add unit tests for settings, logging, authentication failures, ownership checks, and common error responses.
- [x] T020 [P] Add unit tests for safe filesystem operations, all resume conversion paths, and time-range calculations.
- [ ] T021 [P] Add unit tests for RapidAPI request normalization, provider failures, and cross-provider duplicate consolidation.
- [x] T022.0 Add Testcontainers MongoDB fixtures and mocked Keycloak for integration tests.
- [ ] T022.1 Add mocked RapidAPI, and LangGraph fixtures for integration tests.

**Checkpoint**: Application setup, persistence, authentication, file conversion, provider, agent, and test boundaries are available for user-story implementation.

## Phase 3: User Stories 1-3 - Profile Management (Priority: P1)

**Goal**: Create, update, and retrieve the authenticated user's profile.

**Independent Test**: Create a profile, update its credit, retrieve it, and verify persisted values and authentication behavior.

- [ ] T023 [P] [US1] Implement profile request/response schemas in `src/app/schemas/profiles.py`.
- [ ] T024 [P] [US1] Implement profile persistence services keyed by JWT `userId` in `src/app/services/profile_service.py`.
- [ ] T025 [US1] Implement protected `POST /api/v1/profile`, validating submitted `userId` and email against JWT claims.
- [ ] T026 [US2] Implement protected `PATCH /api/v1/profile` for optional credit updates and missing-profile 404 behavior.
- [ ] T027 [US3] Implement protected `GET /api/v1/profile` for the authenticated user's profile.
- [ ] T028 [P] [US1-US3] Add unit tests for profile create/update/read, identity mismatch, persistence, and missing-profile cases.
- [ ] T029 [P] [US1-US3] Add integration tests for profile persistence, authentication, ownership, and endpoint response contracts.

**Checkpoint**: Profile stories are independently usable and tested.

## Phase 4: User Stories 4-6 - Resume Upload, Replacement, and Download (Priority: P1/P2)

**Goal**: Upload, replace, and retrieve a user's resume in PDF, DOCX, or Markdown without allowing cross-user access.

**Independent Test**: Upload each supported source format, verify all three stored variants, replace the resume, download each variant, and exercise invalid, missing, conflict, and metadata-only cases.

- [ ] T030 [P] [US4] Implement resume request, metadata, and response schemas in `src/app/schemas/resumes.py`.
- [ ] T031 [P] [US4] Implement resume metadata lookups and persistence keyed by authenticated email in `src/app/services/resume_service.py`.
- [ ] T032 [US4] Implement protected multipart `POST /api/v1/resumes` using `UploadFile` field `resume`, validating non-empty PDF/DOCX/MD input and returning 409 for an existing resume.
- [ ] T033 [US4] Implement conversion and storage of every accepted upload as PDF, DOCX, and Markdown before writing resume metadata.
- [ ] T034 [US5] Implement protected multipart `PUT /api/v1/resumes` using field `resume`; rename existing variants to `to_delete.*` rollback backups without overwriting existing targets, restore them and remove partial outputs on conversion failure (400), update metadata only after conversion succeeds, and on metadata persistence failure remove replacement files, restore prior files/metadata, and return 500; remove backups only after persistence succeeds and return 404 when no resume exists.
- [ ] T035 [US6] Implement protected `GET /api/v1/resumes/{email}` with email ownership validation, supported format selection, and file/metadata response handling.
- [ ] T036 [US6] Return only the resume filename and last-updated date for `download=false`; return file bytes directly with the matching PDF, DOCX, or Markdown media type and `Last-Modified` set to the corresponding HTTP-date when downloading.
- [ ] T037 [US4-US5] Add unit tests for each accepted input format, all three output variants, empty/unsupported files, duplicate upload, failed-conversion rollback, metadata-persistence rollback, and safe replacement.
- [ ] T038 [US6] Add unit tests for PDF/DOCX/MD retrieval and media types, `Last-Modified` HTTP-date conversion, defaults, metadata-only responses, `format` with `download=false`, missing resumes, and filesystem inconsistencies.
- [ ] T039 [US4-US6] Add integration tests for upload, replacement, metadata-persistence rollback, downloads, authentication, and cross-user access.

**Checkpoint**: Resume workflows are complete and independently testable.

## Phase 5: User Stories 7-8 - Fresh and Cached Job Offers (Priority: P2)

**Goal**: Fetch and evaluate job listings through the three RapidAPI providers, or return matching cached offers without external calls.

**Independent Test**: Seed a resume and offers; verify fresh provider/agent processing, output fields and filters, and that cache hits and misses invoke neither RapidAPI nor LangGraph.

- [ ] T040 [P] [US7] Implement query and public response schemas using `job_offer_id`, `role_title`, `company`, `location`, `presence`, `published_date`, ZIP-compressed `description`, `employees`, `salary_range`, `score`, and `adapted_resume`.
- [ ] T041 [P] [US7] Implement the `jobs` Beanie model and indexes for owner, role, search location, provider location, and timestamp, including optional below-threshold fields.
- [ ] T042 [US7-US8] Require `role_search_string`, `location`, and `time_range` without additional role/location format validation; validate the time-range pattern, `min_score` in `[0, 1]`, and boolean `use_cache`, with defaults, and return 400 for invalid/missing inputs.
- [ ] T043 [US7] Implement fresh listing retrieval from LinkedIn Jobs Search, Glassdoor Real-Time, and Infojobs using `Rapid_API_Finder`, then consolidate duplicate listings.
- [ ] T044 [US7] Implement offer evaluation using the user's Markdown resume and LangGraph; generate adapted resumes for scores at or above `min_score`.
- [ ] T045 [US7] Persist all evaluated offers with ZIP-compressed descriptions; omit `employees`, `salary_range`, and `adapted_resume` on below-threshold records.
- [ ] T046 [US7-US8] Implement JSON response mapping and inclusive minimum-score filtering.
- [ ] T047 [US8] Implement cache-only retrieval scoped by owner, role, exact `search_location`, time window, and minimum score; do not call RapidAPI or LangGraph.
- [ ] T048 [US7-US8] Implement protected `GET /api/v1/job-offers` and fresh-versus-cache service dispatch.
- [ ] T049 [US7] Add unit tests for input validation, provider normalization/deduplication, agent evaluation, threshold boundaries, below-threshold persistence, and empty success.
- [ ] T050 [US8] Add unit tests proving cache hits and misses do not invoke RapidAPI or LangGraph.
- [ ] T051 [US7] Add integration tests for the fresh provider-to-agent-to-MongoDB flow, response schema, missing resume, and upstream 503 behavior.
- [ ] T052 [US8] Add integration tests for user-scoped cache results, time/score filters, empty results, and zero external calls.

**Checkpoint**: Fresh and cached job-offer flows are independently functional and verified.

## Phase 6: User Story 9 — Cover Letters (Priority: P3)

**Goal**: Generate a plain-text cover letter for an owned offer using the user's resume and optional prompt.

**Independent Test**: Request a cover letter for an existing offer and verify plain-text output, prompt forwarding, ownership, and missing-resource behavior.

- [ ] T053 [US9] Implement protected `GET /api/v1/cover-letter/{job_offer_id}` path UUID validation and optional `user_prompt`.
- [ ] T054 [US9] Implement cover-letter service lookups for the authenticated user's offer and resume and call LangGraph with the job description.
- [ ] T055 [US9] Return the generated cover letter as a `text/plain` `FileResponse`, clean up its temporary file after sending, and map missing/foreign offers, missing resumes, and service failures to the specified errors.
- [ ] T056 [P] [US9] Add unit tests for nonexistent offer IDs, missing resumes, foreign-offer 403, prompt forwarding, and generated text.
- [ ] T057 [P] [US9] Add integration tests for `text/plain` `FileResponse`, temporary-file cleanup, and 401/403/404/503 behavior.

**Checkpoint**: Cover-letter generation is complete and independently testable.

## Phase 7: User Story 10 — Adapted Resumes (Priority: P3)

**Goal**: Return a stored adapted resume or generate a prompted variant in the requested format.

**Independent Test**: Retrieve a stored adaptation in PDF/DOCX/Markdown, then request prompt-guided regeneration and verify format and ownership behavior.

- [ ] T058 [US10] Implement protected `GET /api/v1/resumes/{user-email}/job-offer/{job_offer_id}` validation for ownership, optional prompt, and format.
- [ ] T059 [US10] Implement service lookup for the authenticated user's offer and resume; return the stored PDF or convert it to the requested format when no prompt is supplied.
- [ ] T060 [US10] Implement prompt-guided LangGraph generation and conversion to PDF, DOCX, or Markdown.
- [ ] T061 [US10] Return the adapted-resume file and map missing records, inconsistent files, and upstream failures to 404/500/503.
- [ ] T062 [P] [US10] Add unit tests for stored-file reuse, requested-format conversion, prompt forwarding, and ownership checks.
- [ ] T063 [P] [US10] Add integration tests for download/regeneration, missing offers, cross-user access, and invalid authentication.

**Checkpoint**: Adapted-resume workflows are complete and independently testable.

## Phase 8: Polish and Cross-Cutting Conformance

- [ ] T064 Verify the generated OpenAPI document is available at `GET /openapi` and conforms to `contracts/openapi.yaml`.
- [ ] T065 [P] Add cross-endpoint security tests for missing, malformed, invalid, expired, wrong-issuer, and wrong-audience JWTs.
- [ ] T066 [P] Verify response schemas, status envelopes, HTTP error codes, and binary/metadata file response behavior against the specification.
- [ ] T067 Update the quickstart and README with environment variables, RapidAPI setup, conversion prerequisites, and validation commands.
- [ ] T068 Run the unit and integration test suites and resolve failures.
- [ ] T069 Perform final consistency checks across spec, plan, data model, OpenAPI contract, tasks, and quickstart.

## Dependencies

1. Setup (T001-T007) and foundational infrastructure (T008-T022) precede endpoint stories.
2. Profile, resume, and job-offer stories share authentication and database foundations.
3. Resume upload/replacement depends on file storage and conversion support (T014-T015); adapted-resume generation also depends on those converters.
4. Fresh job-offer evaluation depends on resume storage, RapidAPI access, LangGraph access, and the jobs model.
5. Cache retrieval depends on the jobs model and authentication, but not on fresh-search execution; its tests seed cache records and assert zero external calls.
6. Cover-letter and adapted-resume workflows depend on persisted offers and resume metadata.

## Parallel Execution Opportunities

- T004-T005 settings and logging can run in parallel.
- T009-T010 persistence models and common schemas can run in parallel.
- T019-T022 test foundations can proceed alongside independent infrastructure work.
- T023-T024 profile schemas and services can run in parallel.
- T030-T031 resume schemas and metadata services can run in parallel.
- T040-T041 job response schemas and persistence models can run in parallel.
- T053-T057 cover-letter work can proceed independently from adapted-resume route work once offer/resume foundations are ready.

## Implementation Strategy

1. Complete setup and foundational infrastructure, including auth, converters, RapidAPI, and LangGraph adapters.
2. Deliver profile management (US1-US3), then resume upload/replacement/retrieval (US4-US6).
3. Implement and verify fresh RapidAPI-to-agent offer processing (US7), then cache-only queries (US8).
4. Add cover-letter generation (US9) and adapted-resume retrieval/regeneration (US10).
5. Finish with OpenAPI conformance, cross-cutting authentication/error tests, and full validation.
