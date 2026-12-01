# Requirements Quality Checklist: User Scenarios & Testing

**Purpose**: Verify the completeness, consistency, and testability of the current user scenarios in [spec.md](../spec.md).
**Reviewed**: 2026-12-01
**Scope**: User Scenarios & Testing section

## Completeness and testability

- [x] All profile, resume, job-offer, cover-letter, and adapted-resume capabilities have user stories.
- [x] Each user story has an independent test and observable acceptance outcomes.
- [x] Authentication failures, including wrong issuer/audience, and ownership mismatches have explicit HTTP outcomes.
- [x] Resume upload scenarios cover the `resume` multipart field, supported formats, invalid/empty files, duplicate initial upload, replacement, missing prior resume, and restoration of existing files and metadata after conversion or metadata-persistence failure.
- [x] Job-offer scenarios cover required query inputs, time-range/score/cache validation, missing resume, no matches, all three RapidAPI providers, and cache isolation from external calls.
- [x] Cover-letter and adapted-resume scenarios cover missing offers, missing resumes, and prompt-guided generation.
- [x] File-download scenarios identify the expected file type, media type, HTTP-date `Last-Modified` header, and metadata-only resume response.
- [x] Resume metadata retrieval rejects an explicitly supplied `format` when `download=false`.

## Consistency

- [x] Job-offer scenarios use `role_search_string`, `location`, `time_range`, `min_score`, and `use_cache` consistently.
- [x] Cover letters use `/cover-letter/{job_offer_id}` and `user_prompt`; adapted resumes use `/resumes/{user-email}/job-offer/{job_offer_id}` and `user_prompt`.
- [x] Profile identity uses immutable `userId` and email; resume metadata is maintained separately from profile request fields.
- [x] The job-offer response includes `job_offer_id` for subsequent cover-letter and adapted-resume requests and serializes ZIP description bytes as base64.
- [x] Cache reads are scoped by user, role, exact search location, and time window without overwriting the provider's geographical offer location; they do not invoke RapidAPI or the agent.

## API-level requirements

- [x] Validation rules require role search/location/time range, define the time-range pattern, minimum-score range/default, and cache default; role search and location have no additional format validation.
- [x] Job-offer fields and inclusive score filtering are specified.
- [x] Error scenarios distinguish invalid input, unauthenticated access, forbidden ownership, missing resources, conflicts, and service/file failures.
- [x] The OpenAPI route and contract match the documented endpoint paths and parameter names.
