# Feature Specification: Job Seeker Backend API

**Feature Branch**: `001-job-seeker-api`
**Created**: 2026-10-31
**Updated**: 2026-12-01
**Status**: Draft
**Input**: Updated requirements in `speckit-prompts/specify.md`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Create a Profile (Priority: P1)

As a newly registered user, I want to create a profile so that the backend can store my data.

**Independent Test**: Submit a valid profile with an authenticated request, then retrieve the profile and verify the submitted values.

**Acceptance Scenarios**:

1. **Given** an authenticated user with a valid Keycloak JWT, **When** they submit a valid JSON body to `POST /profile`, **Then** the backend stores and returns the profile data.
2. **Given** an unauthenticated user, **When** they call `POST /profile`, **Then** the backend returns 401 Unauthorized.
3. **Given** an authenticated user, **When** they submit an identity or email that does not match the validated JWT claims, **Then** the backend returns 403 Forbidden.

### User Story 2 — Update a Profile (Priority: P1)

As a user, I want to update my profile credit so that my stored profile remains current.

**Independent Test**: Create a profile, update its credit with `PATCH /profile`, and verify the returned and persisted credit value.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an existing profile, **When** they submit a valid credit value to `PATCH /profile`, **Then** the backend updates and returns the profile with the new credit.
2. **Given** an unauthenticated user, **When** they call `PATCH /profile`, **Then** the backend returns 401 Unauthorized.
3. **Given** an authenticated user with no profile, **When** they call `PATCH /profile`, **Then** the backend returns 404 Not Found.

### User Story 3 — View a Profile (Priority: P1)

As a user, I want to retrieve my profile so that I can view my stored data.

**Independent Test**: Create a profile and call `GET /profile` with its owner's JWT; verify the JSON response contains the stored profile data.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an existing profile, **When** they call `GET /profile`, **Then** the backend returns their profile as a JSON object.
2. **Given** an unauthenticated user, **When** they call `GET /profile`, **Then** the backend returns 401 Unauthorized.
3. **Given** an authenticated user with no profile, **When** they call `GET /profile`, **Then** the backend returns 404 Not Found.

### User Story 4 — Upload a Resume (Priority: P1)

As a user, I want to upload a resume for the first time so that I can use it in job-search workflows.

**Independent Test**: Upload a supported file using `POST /resumes`, then retrieve it using the authenticated user's email and verify the returned document.

**Acceptance Scenarios**:

1. **Given** a non-empty Markdown, DOCX, or PDF resume and an authenticated user, **When** they submit it as the `resume` multipart/form-data field to `POST /resumes`, **Then** the backend stores it for that user and makes it available in Markdown, DOCX, and PDF formats.
2. **Given** an unauthenticated user, **When** they call `POST /resumes`, **Then** the backend returns 401 Unauthorized.
3. **Given** an authenticated user, **When** they upload a file in a format other than Markdown, DOCX, or PDF, **Then** the backend returns 400 Bad Request.
4. **Given** an authenticated user, **When** they upload an empty file, **Then** the backend returns 400 Bad Request.
5. **Given** an authenticated user who already has a resume, **When** they call `POST /resumes` with any file, **Then** the backend returns 409 Conflict; an existing resume must be replaced with `PUT /resumes`.

### User Story 5 — Replace a Resume (Priority: P1)

As a user, I want to replace my resume so that later job-search workflows use the updated document.

**Independent Test**: Upload an initial resume, replace it using `PUT /resumes`, then retrieve it and verify the replacement content and updated file metadata.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an existing resume and a non-empty supported file, **When** they call `PUT /resumes` using the `resume` multipart/form-data field, **Then** the backend replaces the stored resume and makes the replacement available in Markdown, DOCX, and PDF formats.
2. **Given** an unauthenticated user, **When** they call `PUT /resumes`, **Then** the backend returns 401 Unauthorized.
3. **Given** an authenticated user, **When** they upload an unsupported or empty file to `PUT /resumes`, **Then** the backend returns 400 Bad Request and does not replace the existing resume.
4. **Given** an authenticated user with no existing resume, **When** they call `PUT /resumes`, **Then** the backend returns 404 Not Found.
5. **Given** an authenticated user with an existing resume, **When** conversion of a valid replacement fails, **Then** the backend returns 400 Bad Request and restores the previous PDF, DOCX, Markdown files, and metadata.
6. **Given** an authenticated user with an existing resume, **When** updating resume metadata fails after conversion succeeds, **Then** the backend returns 500 Internal Server Error, removes the replacement files, and restores the previous files and metadata.

### User Story 6 — Download a Resume (Priority: P2)

As a user, I want to download my resume so that I can use it outside the backend.

**Independent Test**: Upload a resume and retrieve it using `GET /resumes/{email}`; verify the response contains the requested file format and matching media type.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an uploaded resume, **When** they call `GET /resumes/{email}` with their own email and no format parameter, **Then** the backend returns a PDF resume using `application/pdf`.
2. **Given** an unauthenticated user, **When** they call `GET /resumes/{email}`, **Then** the backend returns 401 Unauthorized.
3. **Given** an authenticated user with no uploaded resume, **When** they call `GET /resumes/{email}`, **Then** the backend returns 404 Not Found.
4. **Given** an authenticated user, **When** they call `GET /resumes/{email}` with a different user's email, **Then** the backend returns 403 Forbidden.
5. **Given** an authenticated user, **When** they request `format=docx` or `format=md`, **Then** the backend returns the resume in the requested format using its corresponding media type.
6. **Given** an authenticated user with an uploaded resume, **When** they set `download=false`, **Then** the response contains only the resume file name and last-updated date, not the file content.
7. **Given** an authenticated user, **When** they specify `format` while setting `download=false`, **Then** the backend returns 400 Bad Request.
8. **Given** an authenticated user with an uploaded resume, **When** they download it, **Then** the `Last-Modified` header contains an HTTP-date representing the stored `last_updated` timestamp.

### User Story 7 — Find Qualified Job Offers (Priority: P2)

As a user, I want job offers that match my resume and search criteria, enriched with an adapted resume, so that I can decide which roles to pursue.

**Independent Test**: Upload a resume and request offers with `role_search_string`, geographical `location`, and `time_range`; verify the returned offers include the required fields and meet the requested filters.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an uploaded resume, **When** they call `GET /job-offers` with `role_search_string`, geographical `location`, `min_score`, `time_range` and `use_cache=false`, **Then** the backend searches LinkedIn Jobs Search, Glassdoor Real-Time, and Infojobs through RapidAPI, consolidates results, evaluates offers with the LangGraph agent, and returns offers scoring greater than or equal to `min_score` with their adapted resumes.
2. **Given** an authenticated user with an uploaded resume, **When** no offers match the requested criteria, **Then** the backend returns HTTP 200, status `SUCCESS`, and an empty list.
3. **Given** an unauthenticated user, **When** they call `GET /job-offers`, **Then** the backend returns 401 Unauthorized.
4. **Given** an authenticated user, **When** they omit a required query parameter or provide an invalid `time_range`, `min_score`, or `use_cache`, **Then** the backend returns 400 Bad Request. `role_search_string` and `location` have no additional format validation.
5. **Given** an authenticated user with no uploaded resume, **When** they call `GET /job-offers`, **Then** the backend returns 404 Not Found and indicates that the resume is missing.

### User Story 8 — Find Cached Job Offers (Priority: P2)

As a user, I want to retrieve matching job offers from the backend cache so that a cache hit does not require another agent request.

**Independent Test**: Seed matching cached offers, configure RapidAPI and agent test doubles to fail if invoked, and call `GET /job-offers` with `role_search_string`, `location`, `time_range`, `min_score` and `use_cache=true`; verify the cached offers are returned and neither integration is called.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an uploaded resume and matching cached offers, **When** they call `GET /job-offers` with `role_search_string`, `location`, `time_range`, `min_score`, and `use_cache=true`, **Then** the backend returns matching offers using the same response schema as a fresh search and does not invoke RapidAPI or LangGraph.
2. **Given** an authenticated user with an uploaded resume and no matching cached offers, **When** they call `GET /job-offers` with `use_cache=true`, **Then** the backend returns HTTP 200, status `SUCCESS`, and an empty list without invoking RapidAPI or LangGraph.
3. **Given** an unauthenticated user, **When** they call `GET /job-offers` with `use_cache=true`, **Then** the backend returns 401 Unauthorized.
4. **Given** an authenticated user, **When** they omit a required query parameter or provide an invalid `time_range`, `min_score`, or `use_cache` while requesting cached offers, **Then** the backend returns 400 Bad Request. `role_search_string` and `location` have no additional format validation.
5. **Given** an authenticated user with no uploaded resume, **When** they request cached offers, **Then** the backend returns 404 Not Found and indicates that the resume is missing.

### User Story 9 — Download a Cover Letter (Priority: P3)

As a user, I want a cover letter for a job offer so that I can use it when applying.

**Independent Test**: With a stored resume and an owned existing offer, request a cover letter using its path ID and verify a `text/plain` response.

**Acceptance Scenarios**:

1. **Given** an authenticated user with a resume and an owned existing job offer, **When** they call `GET /cover-letter/{job_offer_id}`, **Then** the backend returns a plain-text cover-letter file using `text/plain`.
2. **Given** an authenticated user, **When** they call `GET /cover-letter/{job_offer_id}` with a nonexistent offer ID, **Then** the backend returns 404 Not Found.
3. **Given** an authenticated user without an uploaded resume, **When** they call `GET /cover-letter/{job_offer_id}` for an existing offer, **Then** the backend returns 404 Not Found.
4. **Given** an authenticated user, **When** they call `GET /cover-letter/{job_offer_id}` for another user's offer, **Then** the backend returns 403 Forbidden.
5. **Given** an unauthenticated user, **When** they call `GET /cover-letter/{job_offer_id}`, **Then** the backend returns 401 Unauthorized.
6. **Given** an authenticated user, **When** they call the endpoint with a non-UUID `job_offer_id`, **Then** the backend returns 400 Bad Request.
7. **Given** an authenticated user, **When** they provide optional `user_prompt`, **Then** the backend considers it when generating the plain-text cover letter.

### User Story 10 — Download an Adapted Resume (Priority: P3)

As a user, I want to download a resume adapted to a job offer so that I can apply for that role.

**Independent Test**: Request an adapted resume for an existing offer and verify that the response uses the requested format (PDF by default); repeat with `user_prompt` and verify the agent receives it.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an existing job offer, **When** they call `GET /resumes/{user-email}/job-offer/{job_offer_id}` without `user_prompt`, **Then** the backend returns the adapted resume already generated for that offer with the appropriate media type (PDF by default).
2. **Given** an authenticated user with an existing job offer, **When** they call the endpoint with `user_prompt`, **Then** the backend generates and returns an adapted resume according to the prompt with the media type for the requested format (PDF by default).
3. **Given** an authenticated user, **When** they request a nonexistent `job_offer_id`, **Then** the backend returns 404 Not Found.
4. **Given** an authenticated user, **When** they call the endpoint with another user's email, **Then** the backend returns 403 Forbidden.
5. **Given** an unauthenticated user, **When** they call the endpoint, **Then** the backend returns 401 Unauthorized.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The backend MUST expose a RESTful API implemented with FastAPI.
- **FR-002**: The backend MUST expose its OpenAPI specification at `GET /openapi`.
- **FR-003**: The backend MUST use MongoDB for persistent data and Beanie to access it.
- **FR-004**: The backend MUST authenticate protected requests with Keycloak-issued JWTs, verifying signature and expiration using Keycloak's public keys from its JWKS endpoint and validating the configured issuer and audience.
- **FR-005**: The validated JWT MUST provide the user's `sub` claim as `userId` and `email` claim as the preferred user identifier.
- **FR-006**: The backend MUST use RapidAPI to search LinkedIn Jobs Search, Glassdoor Real-Time, and Infojobs. It MUST use an external agent through the LangGraph SDK to evaluate offers and create adapted resumes and cover letters.
- **FR-007**: `POST /profile` MUST be protected and accept JSON fields `userId` (required, immutable), `email` (required, immutable), and `credit` (optional number). The submitted identity MUST match the validated JWT claims.
- **FR-008**: `PATCH /profile` MUST be protected and accept an optional numeric `credit` field to update the authenticated user's profile, selected by `userId`.
- **FR-009**: `GET /profile` MUST be protected and return the authenticated user's profile as a JSON object, selected by `userId`.
- **FR-010**: `POST /resumes` MUST be protected and accept an `UploadFile` named `resume` using multipart/form-data. The JWT email MUST identify the owner. It MUST accept Markdown, DOCX, or PDF files, make the stored resume available in all three formats, reject empty and unsupported files with 400, and return 409 if that user already has a resume.
- **FR-011**: `PUT /resumes` MUST be protected and accept the same multipart field and file formats as `POST /resumes`. The JWT email MUST identify the owner. It MUST return 404 if no resume exists. Before conversion, it MUST preserve the existing PDF, DOCX, and Markdown files as rollback backups. If conversion fails, it MUST remove partial replacement files, restore the previous files, and return 400. It MUST update resume metadata only after all replacement formats are successfully created. If metadata persistence fails, it MUST remove the replacement files, restore the previous files and metadata, and return 500. It MUST retain recoverable backups until metadata persistence succeeds, then remove them.
- **FR-012**: `GET /resumes/{email}` MUST be protected and return the authenticated user's resume. It MUST accept optional `format=pdf|docx|md`, defaulting to `pdf`, and optional `download=true|false`, defaulting to `true`. When `download=false`, it MUST return only the resume file name and last-updated date; if `format` is explicitly supplied with `download=false`, it MUST return 400. File downloads MUST use the requested format's appropriate media type and include a `Last-Modified` HTTP-date corresponding to the resume's `last_updated`. A missing resume MUST return 404.
- **FR-013**: `GET /job-offers` MUST be protected and require `role_search_string`, geographical `location`, and `time_range`. No additional format validation is required for `role_search_string` or `location`; `time_range` MUST match `^\d{2}[DH]$`. It MUST accept optional numeric `min_score` in `[0, 1]`, defaulting to `0.5`, and optional boolean `use_cache` (default `false`).
- **FR-014**: `GET /job-offers` MUST return HTTP 200 with a `SUCCESS` envelope containing a `job_offers` list, including when that list is empty. Qualified items MUST include `job_offer_id`, `role_title`, `company`, geographical `location`, `presence`, `published_date`, `description`, `employees`, `salary_range`, `score`, and `adapted_resume`. `description` MUST contain the ZIP-compressed full job description as bytes, base64-encoded in JSON. `adapted_resume` MUST be a direct-download URL in the form `/api/v1/resumes/{user-email}/job-offer/{job_offer_id}?format=pdf`. Results MUST honor the search, time-range, and inclusive minimum-score filters.
- **FR-015**: When `use_cache` is false or omitted, `GET /job-offers` MUST obtain listings from the three supported RapidAPI providers, consolidate duplicates, evaluate each offer with LangGraph, generate adapted resumes for qualifying offers, and persist the results with ZIP-compressed descriptions. Below-threshold evaluations MUST also be persisted with core offer data and score, but without `employees`, `salary_range`, or `adapted_resume`. When `use_cache` is true, it MUST use cached data without invoking RapidAPI or LangGraph. No matching offers MUST produce HTTP 200, status `SUCCESS`, and an empty offer list.
- **FR-016**: `GET /cover-letter/{job_offer_id}` MUST be protected, validate that the path parameter is a UUID (400 otherwise), and return a `text/plain` cover-letter file via `FileResponse` for the path offer ID. It MUST accept optional `user_prompt`. A missing offer or resume MUST return 404; an offer owned by another user MUST return 403.
- **FR-017**: `GET /resumes/{user-email}/job-offer/{job_offer_id}` MUST be protected and return an adapted resume. It MUST accept optional `user_prompt` and `format=pdf|docx|md`, defaulting to `pdf`. Without `user_prompt`, it MUST return the adapted resume already generated for that offer; with `user_prompt`, it MUST generate a new adapted resume using the prompt. File downloads MUST use the requested format's appropriate media type.
- **FR-018**: All protected endpoints MUST require authentication through a FastAPI dependency that extracts `Authorization: Bearer <token>`, verifies the token with Keycloak's public keys, and extracts user claims. Missing, malformed, invalid, expired, wrong-issuer, or wrong-audience tokens MUST result in 401 Unauthorized.
- **FR-019**: The backend MUST use `python-jose[cryptography]` for JWT handling and `httpx` to access Keycloak.
- **FR-020**: Keycloak settings MUST be configurable through `KEYCLOAK_URL`, `REALM`, `ISSUER`, `JWKS_URL`, and `KEYCLOAK_AUDIENCE` environment variables. `ISSUER` and `JWKS_URL` MUST be based on the configured URL and realm. RapidAPI credentials MUST be supplied through a `RAPIDAPI_KEY` environment variable.
- **FR-021**: A user MUST NOT access another user's profile, resume, or adapted resume. A mismatch between the authenticated email and the requested or submitted user email MUST return 403 Forbidden.
- **FR-022**: Successful file downloads MUST return the requested file content with its appropriate media type rather than a JSON or multipart representation. Resume and adapted-resume downloads support PDF (`application/pdf`), DOCX (`application/vnd.openxmlformats-officedocument.wordprocessingml.document`), and Markdown (`text/markdown`); cover-letter downloads use `text/plain`. The `download=false` response for `GET /resumes/{email}` is metadata-only as specified in FR-012. The ZIP-compressed job description in JSON offer responses MUST be serialized as base64-encoded bytes.
- **FR-023**: Keycloak, RapidAPI, or LangGraph unavailability MUST return 503; missing files that contradict stored metadata MUST return 500.

### Key Entities

- **Profile**: A MongoDB record identified by Keycloak `userId`, with required `userId` and `email` and optional `credit`.
- **Resume**: A MongoDB metadata record keyed by user email, with the stored file name(s), available formats, and last-updated timestamp. The uploaded document is made available as Markdown, DOCX, and PDF.
- **Job Offer**: A MongoDB record associated with a user email and search criteria, containing `role_title`, `company`, `location`, `presence`, `published_date`, ZIP-compressed `description`, evaluation score, timestamp, and an adapted-resume download URL.
- **Adapted Resume**: A resume file associated with a user and job offer, generated by the agent and optionally regenerated using `user_prompt`.
- **Cover Letter**: A plain-text document generated on demand for a user and job offer, optionally guided by `user_prompt`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All three profile endpoints accept only authenticated requests and create, update, and return the authenticated user's profile data as specified.
- **SC-002**: Supported resume formats can be uploaded and replaced and are made available in Markdown, DOCX, and PDF; unsupported or empty files return 400, duplicate initial uploads return 409, replacement without an existing resume returns 404, and failed replacement conversion or metadata persistence restores the previous files and metadata.
- **SC-003**: Resume and adapted-resume downloads return PDF, DOCX, or Markdown files with the corresponding media type, while cover-letter downloads return plain text using `text/plain`.
- **SC-004**: Qualified job-offer responses contain a `SUCCESS` envelope with all required fields, including offer ID and the direct-download URL; a request with no matching offers returns HTTP 200 with an empty `job_offers` list.
- **SC-005**: A `use_cache=true` request does not invoke RapidAPI or the agent, including when there are no matching cached offers.
- **SC-006**: Every protected endpoint rejects missing, invalid, expired, wrong-issuer, and wrong-audience JWTs with HTTP 401.
- **SC-007**: Requests for another user's resources are rejected with HTTP 403, and missing resources are reported with HTTP 404.
- **SC-008**: `GET /openapi` returns a valid OpenAPI document describing the API.

## Assumptions

- Keycloak, MongoDB, RapidAPI, and the LangGraph agent are provisioned separately and their connection settings are supplied through environment configuration.
- `use_cache` defaults to `false` when omitted, consistent with the agent-backed default scenario.
- The JWT `sub` and `email` claims are authoritative for `userId` and email. The expected JWT audience is configured through `KEYCLOAK_AUDIENCE`. Resume uploads use the multipart field `resume` and are owned by the authenticated JWT email; resume path emails must match that claim.
- Resume file formats accepted for upload and download are Markdown, DOCX, and PDF. Each accepted upload or replacement is stored or converted so all three formats are available. Resume upload requests use the multipart field `resume`; API file responses use the appropriate media type directly. Resume replacement uses filesystem backups and rollback so conversion or metadata failures do not strand the user without a valid resume.
- `time_range` uses a two-digit quantity followed by `D` (days) or `H` (hours). `min_score` defaults to `MIN_RESUME_SCORE=0.5`.
- Resume and adapted-resume files are stored outside MongoDB, while their metadata is persisted in MongoDB.
