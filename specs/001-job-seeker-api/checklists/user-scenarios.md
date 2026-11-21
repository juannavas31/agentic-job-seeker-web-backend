# Requirements Quality Checklist: User Scenarios & Testing

**Purpose**: Verify the completeness, consistency, and testability of the current user scenarios in [spec.md](../spec.md).
**Reviewed**: 2026-11-22
**Scope**: User Scenarios & Testing section

## Completeness and testability

- [x] All profile, resume, job-offer, cover-letter, and adapted-resume capabilities have user stories.
- [x] Each user story has an independent test and observable acceptance outcomes.
- [x] Authentication failures and ownership mismatches have explicit HTTP outcomes.
- [x] Resume upload scenarios cover supported formats, invalid/empty files, duplicate initial upload, replacement, and missing prior resume.
- [x] Job-offer scenarios cover required query inputs, invalid values, missing resume, no matches, and agent/cache behavior.
- [x] Cover-letter and adapted-resume scenarios cover missing offers, missing resumes, and prompt-guided generation.
- [x] File-download scenarios identify the expected file type and multipart response.

## Consistency

- [x] Job-offer scenarios use `role_search_string`, `location`, `time_range`, `min_score`, and `use_cache` consistently.
- [x] Cover letters use `/cover-letter` and `user_prompt`; adapted resumes use `/resumes/{user_email}/job-offer/{job_offer_id}` and `prompt`.
- [x] Profile identity uses immutable `userId` and email; resume metadata is maintained separately from profile request fields.
- [x] The job-offer response contract includes an offer ID for subsequent cover-letter and adapted-resume requests.
- [x] Cache reads are scoped by user and search criteria and do not invoke the agent.

## API-level requirements

- [x] Validation rules define the role-search character set, time-range format, minimum-score range/default, and cache default.
- [x] Job-offer fields and JSON-safe encoding for compressed descriptions are specified.
- [x] Error scenarios distinguish invalid input, unauthenticated access, forbidden ownership, missing resources, conflicts, and service/file failures.
- [x] The versioned OpenAPI route and contract match the documented endpoint paths and parameter names.
