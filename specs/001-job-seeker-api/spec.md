# Feature Specification: Job Seeker Backend API

**Feature Branch**: `001-job-seeker-api`
**Created**: 2026-10-31
**Updated**: 2026-11-21
**Status**: Draft
**Input**: User description in `speckit-prompts/specify.md`: FastAPI REST API with MongoDB/Beanie persistence, Keycloak JWT authentication, user profiles and resumes, and a LangGraph agent for job offers and application documents.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Create a Profile (Priority: P1)

As a newly registered user, I want to create a profile so that the backend can store my data.

**Independent Test**: Submit a valid profile with an authenticated request, then retrieve the profile and verify the submitted values.

**Acceptance Scenarios**:

1. **Given** an authenticated user with a valid Keycloak JWT, **When** they submit a valid JSON body to `POST /profile`, **Then** the backend stores and returns the profile data.
2. **Given** an unauthenticated user, **When** they call `POST /profile`, **Then** the backend returns 401 Unauthorized.
3. **Given** an authenticated user, **When** they submit an email that does not match the email in their validated JWT, **Then** the backend returns 403 Forbidden.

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

**Independent Test**: Upload a supported file using `POST /resumes`, then retrieve it and verify it is associated with the authenticated user's profile.

**Acceptance Scenarios**:

1. **Given** a non-empty Markdown, DOCX, or PDF resume and an authenticated user, **When** they submit it to `POST /resumes` using multipart/form-data, **Then** the backend stores it and updates the profile with the file name and last-updated time.
2. **Given** an unauthenticated user, **When** they call `POST /resumes`, **Then** the backend returns 401 Unauthorized.
3. **Given** an authenticated user, **When** they upload a file in a format other than Markdown, DOCX, or PDF, **Then** the backend returns 400 Bad Request.
4. **Given** an authenticated user, **When** they upload an empty file, **Then** the backend returns 400 Bad Request.
5. **Given** an authenticated user who already has a resume, **When** they call `POST /resumes` with any file, **Then** the backend returns 409 Conflict; an existing resume must be replaced with `PUT /resumes`.
6. **Given** an authenticated user, **When** the multipart `user_email` does not match the email in their validated JWT, **Then** the backend returns 403 Forbidden.

### User Story 5 — Replace a Resume (Priority: P1)

As a user, I want to replace my resume so that later job-search workflows use the updated document.

**Independent Test**: Upload an initial resume, replace it using `PUT /resumes`, then retrieve it and verify the replacement content and updated file metadata.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an existing resume and a non-empty supported file, **When** they call `PUT /resumes` using multipart/form-data, **Then** the backend replaces the stored resume and updates its file name and last-updated time.
2. **Given** an unauthenticated user, **When** they call `PUT /resumes`, **Then** the backend returns 401 Unauthorized.
3. **Given** an authenticated user, **When** they upload an unsupported or empty file to `PUT /resumes`, **Then** the backend returns 400 Bad Request and does not replace the existing resume.
4. **Given** an authenticated user with no existing resume, **When** they call `PUT /resumes`, **Then** the backend returns 404 Not Found.
5. **Given** an authenticated user, **When** the multipart `user_email` does not match the email in their validated JWT, **Then** the backend returns 403 Forbidden.

### User Story 6 — Download a Resume (Priority: P2)

As a user, I want to download my resume so that I can use it outside the backend.

**Independent Test**: Upload a resume and retrieve it using `GET /resumes/{user-email}`; verify the multipart response contains a PDF file.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an uploaded resume, **When** they call `GET /resumes/{user-email}` with their own email, **Then** the backend returns a multipart/form-data response containing the resume as a PDF file.
2. **Given** an unauthenticated user, **When** they call `GET /resumes/{user-email}`, **Then** the backend returns 401 Unauthorized.
3. **Given** an authenticated user with no uploaded resume, **When** they call `GET /resumes/{user-email}`, **Then** the backend returns 404 Not Found.
4. **Given** an authenticated user, **When** they request a different user's email, **Then** the backend returns 403 Forbidden.
5. **Given** an authenticated user, **When** they call this endpoint with query parameters, **Then** the backend rejects the request because this endpoint accepts no query parameters.

### User Story 7 — Find Qualified Job Offers (Priority: P2)

As a user, I want job offers that match my resume and search criteria, enriched with an adapted resume, so that I can decide which roles to pursue.

**Independent Test**: Upload a resume and request offers with the required search parameters; verify each returned offer has the required fields and a score.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an uploaded resume, **When** they call `GET /job-offers` with `role_title`, `time_range`, and `use_cache=false`, **Then** the backend uses the LangGraph agent and returns matching offers with their adapted resumes.
2. **Given** an authenticated user with an uploaded resume, **When** no offers match the requested criteria, **Then** the backend returns HTTP 200, status `SUCCESS`, and an empty list.
3. **Given** an unauthenticated user, **When** they call `GET /job-offers`, **Then** the backend returns 401 Unauthorized.
4. **Given** an authenticated user, **When** they omit `role_title` or `time_range`, **Then** the backend returns 400 Bad Request.
5. **Given** an authenticated user with no uploaded resume, **When** they call `GET /job-offers`, **Then** the backend returns 404 Not Found and indicates that the resume is missing.

### User Story 8 — Find Cached Job Offers (Priority: P2)

As a user, I want to retrieve matching job offers from the backend cache so that a cache hit does not require another agent request.

**Independent Test**: Seed matching cached offers, configure the agent test double to fail if invoked, and call `GET /job-offers` with `use_cache=true`; verify the cached offers are returned and the agent is not called.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an uploaded resume and matching cached offers, **When** they call `GET /job-offers` with `role_title`, `time_range`, and `use_cache=true`, **Then** the backend returns matching offers using the same response schema as an agent-backed request and does not invoke the agent.
2. **Given** an authenticated user with an uploaded resume and no matching cached offers, **When** they call `GET /job-offers` with `use_cache=true`, **Then** the backend returns HTTP 200, status `SUCCESS`, and an empty list without invoking the agent.
3. **Given** an unauthenticated user, **When** they call `GET /job-offers` with `use_cache=true`, **Then** the backend returns 401 Unauthorized.
4. **Given** an authenticated user, **When** they omit `role_title` or `time_range` while requesting cached offers, **Then** the backend returns 400 Bad Request.
5. **Given** an authenticated user with no uploaded resume, **When** they request cached offers, **Then** the backend returns 404 Not Found and indicates that the resume is missing.

### User Story 9 — Download a Cover Letter (Priority: P3)

As a user, I want a cover letter for a job offer so that I can use it when applying.

**Independent Test**: With a stored resume and an existing offer, request a cover letter and verify that the multipart response contains a plain-text file.

**Acceptance Scenarios**:

1. **Given** an authenticated user with a resume and an existing job offer, **When** they call `GET /cover_letter` with `job_offer_id`, **Then** the backend returns a multipart/form-data response containing a plain-text cover-letter file.
2. **Given** an authenticated user, **When** they request a nonexistent `job_offer_id`, **Then** the backend returns 404 Not Found.
3. **Given** an authenticated user without an uploaded resume, **When** they request a cover letter, **Then** the backend returns 404 Not Found.
4. **Given** an authenticated user, **When** they omit `job_offer_id`, **Then** the backend returns 400 Bad Request.
5. **Given** an unauthenticated user, **When** they call `GET /cover_letter`, **Then** the backend returns 401 Unauthorized.
6. **Given** an authenticated user, **When** they provide the optional `user_prompt`, **Then** the backend uses it as additional guidance when generating the cover letter.

### User Story 10 — Download an Adapted Resume (Priority: P3)

As a user, I want to download a resume adapted to a job offer so that I can apply for that role.

**Independent Test**: Request an adapted resume for an existing offer and verify that the multipart response contains a PDF file; repeat with a prompt and verify the agent receives the prompt.

**Acceptance Scenarios**:

1. **Given** an authenticated user with an existing job offer, **When** they call `GET /resumes/{user-email}/job_offer/{job_offer_id}` without `user_prompt`, **Then** the backend returns a multipart/form-data response containing the PDF adapted resume already generated for that offer.
2. **Given** an authenticated user with an existing job offer, **When** they call the endpoint with `user_prompt`, **Then** the backend generates and returns a multipart/form-data response containing a PDF adapted according to the prompt.
3. **Given** an authenticated user, **When** they request a nonexistent `job_offer_id`, **Then** the backend returns 404 Not Found.
4. **Given** an authenticated user, **When** they request another user's adapted resume, **Then** the backend returns 403 Forbidden.
5. **Given** an unauthenticated user, **When** they call the endpoint, **Then** the backend returns 401 Unauthorized.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The backend MUST expose a RESTful API implemented with FastAPI.
- **FR-002**: The backend MUST expose its OpenAPI specification at `GET /openapi`.
- **FR-003**: The backend MUST use MongoDB for persistent data and Beanie to access it.
- **FR-004**: The backend MUST authenticate requests with Keycloak-issued JWTs, verifying signature and expiration using Keycloak's public keys from its JWKS endpoint and validating the issuer against `EXPECTED_ISSUER`.
- **FR-005**: The backend MUST use the validated JWT's email claim as the preferred user identifier.
- **FR-006**: The backend MUST integrate with an external agent through the LangGraph SDK to fetch and evaluate job offers and create adapted resumes and cover letters.
- **FR-007**: `POST /profile` MUST be protected and accept JSON fields `username` (required, immutable), `email` (required, immutable), `credit` (optional number), `resume` (optional string), and `resume_last_updated` (optional string).
- **FR-008**: `PATCH /profile` MUST be protected and accept an optional numeric `credit` field to update the authenticated user's profile.
- **FR-009**: `GET /profile` MUST be protected and return the authenticated user's profile as a JSON object.
- **FR-010**: `POST /resumes` MUST be protected and accept an `UploadFile` named `file` and a `Form` field named `user_email`, using FastAPI's `File` and `Form` with multipart/form-data. It MUST accept Markdown, DOCX, or PDF files, reject empty and unsupported files with 400, and return 409 if that user already has a resume.
- **FR-011**: `PUT /resumes` MUST be protected and accept the same multipart fields and formats as `POST /resumes`. It MUST replace the authenticated user's existing resume, return 404 if no resume exists, and leave the existing resume intact when the replacement file is invalid.
- **FR-012**: Successful resume upload or replacement MUST update the profile's resume file name and last-updated time.
- **FR-013**: `GET /resumes/{user-email}` MUST be protected, accept no query parameters, and return the authenticated user's resume in PDF format using a multipart/form-data response with the file as a part. A missing resume MUST return 404.
- **FR-014**: `GET /job-offers` MUST be protected and require `role_title` and `time_range`; it MUST accept optional numeric `min_score` and optional boolean `use_cache`. It MUST return a list of offers with fields `job_offer_id` (string), `job_title` (string), `company` (string), `date` (string), `job_description` (string), `salaries_range` (string), `employees` (number), `score` (number), and `adapted_resume` (URL string). When `min_score` is supplied, offers below that score MUST be excluded.
- **FR-015**: When `use_cache` is false or omitted, `GET /job-offers` MUST obtain offers from the LangGraph agent and make the resulting data available for later cache requests. When `use_cache` is true, it MUST use cached data without invoking the agent. No matching offers MUST produce HTTP 200, status `SUCCESS`, and an empty list.
- **FR-016**: `GET /cover_letter` MUST be protected, require `job_offer_id`, accept optional `user_prompt`, and return a multipart/form-data response containing a plain-text file. A missing offer or resume MUST return 404; a missing required parameter MUST return 400.
- **FR-017**: `GET /resumes/{user-email}/job_offer/{job_offer_id}` MUST be protected and return an adapted resume in PDF format using a multipart/form-data response with the file as a part. Without `user_prompt`, it MUST return the resume already generated for that offer; with `user_prompt`, it MUST generate a new adapted resume using the prompt.
- **FR-018**: All endpoints in this specification MUST require authentication through a FastAPI dependency that extracts `Authorization: Bearer <token>`, verifies the token with Keycloak's public keys, and extracts user claims. Missing, malformed, invalid, or expired tokens MUST result in 401 Unauthorized.
- **FR-019**: The backend MUST use `python-jose[cryptography]` for JWT handling and `httpx` to access Keycloak.
- **FR-020**: Keycloak settings MUST be configurable through `KEYCLOAK_URL`, `REALM`, `JWKS_URL`, and `EXPECTED_ISSUER` environment variables. `JWKS_URL` and `EXPECTED_ISSUER` MUST be based on the configured URL and realm.
- **FR-021**: A user MUST NOT access another user's profile, resume, or adapted resume. A mismatch between the authenticated email and the requested or submitted user email MUST return 403 Forbidden.
- **FR-022**: Successful file downloads MUST return the requested file content rather than a JSON representation. Resume and adapted-resume downloads are PDFs, and cover-letter downloads are plain text; each MUST use the multipart/form-data response contract defined for that endpoint.

### Key Entities

- **Profile**: A user profile identified by email, with immutable username and email, optional credit, resume file name/content reference, and resume last-updated time.
- **Resume**: A user's uploaded document, associated with the user's email and including its file name, supported format, stored content, and last-updated time.
- **Job Offer**: An offer fetched and evaluated for a user, including its identifier, title, company, date, description, salary range, employee count, score, and adapted-resume URL or stored file reference.
- **Adapted Resume**: A PDF resume associated with a user and job offer, generated by the agent and optionally regenerated from a user prompt.
- **Cover Letter**: A plain-text document associated with a user and job offer, generated by the agent and optionally guided by a user prompt.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All three profile endpoints accept only authenticated requests and create, update, and return the authenticated user's profile data as specified.
- **SC-002**: Supported resume formats can be uploaded and replaced; unsupported or empty files return 400, duplicate initial uploads return 409, and replacement without an existing resume returns 404.
- **SC-003**: Resume and adapted-resume downloads return multipart/form-data responses containing PDF files, while cover-letter downloads return multipart/form-data responses containing plain-text files.
- **SC-004**: Job-offer responses include all nine required fields, and a request with no matching offers returns HTTP 200 with `SUCCESS` and an empty list.
- **SC-005**: A `use_cache=true` request does not invoke the agent, including when there are no matching cached offers.
- **SC-006**: Every listed endpoint rejects missing, invalid, and expired JWTs with HTTP 401.
- **SC-007**: Requests for another user's resources are rejected with HTTP 403, and missing resources are reported with HTTP 404.
- **SC-008**: `GET /openapi` returns a valid OpenAPI document describing the API.

## Assumptions

- Keycloak, MongoDB, and the LangGraph agent are provisioned separately and their connection settings are supplied through environment configuration.
- `use_cache` defaults to `false` when omitted, consistent with the agent-backed default scenario.
- The JWT email claim is authoritative; any supplied `user_email` or user email in a resource path must match it.
- Resume file formats accepted for upload are Markdown, DOCX, and PDF. Resume-download endpoints return PDF as specified, regardless of the uploaded format.
- The prompt does not prescribe a `time_range` vocabulary, a `min_score` range, file-size limits, or exact success status codes for profile mutations; these details remain implementation-level decisions unless separately specified.
