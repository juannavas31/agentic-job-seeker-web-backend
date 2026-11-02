# Requirements Quality Checklist: User Scenarios & Testing

**Purpose**: Validate the completeness, clarity, consistency, and measurability of the requirements written in the "User Scenarios & Testing" section of [spec.md](../spec.md) — this checklist tests the requirements themselves, not the implementation.
**Created**: 2026-11-02
**Feature**: [spec.md](../spec.md) — section "User Scenarios & Testing (mandatory)" only
**Scope note**: Items reference spec.md line numbers. Out-of-scope sections (Requirements, Success Criteria, Assumptions) are intentionally not reviewed here.

## Completeness

- [x] CHK001 Are acceptance scenarios defined for the cross-user access attempt on `GET /resumes/{user_identifier}` (requesting another user's resume → 403), which the Edge Cases answer but US3's scenario list omits? [Gap, Edge Case §119 vs Spec §55-57] — **Resolved**: US3 scenario 4 added (403 Forbidden).
- [ ] CHK002 Is an acceptance scenario defined for US3 when the stored resume file is missing on disk while metadata exists (the 500 inconsistency case), or is that outcome intentionally left to the Edge Cases section only? [Gap, Spec §55-57]
- [ ] CHK003 Are acceptance scenarios defined for US4 covering invalid *values* of `role_title`, `time_range`, and `min_score` (not just missing parameters), given the Edge Cases define 400 responses for malformed `time_range` and out-of-range `min_score`? [Gap, Edge Case §117-118 vs Spec §68-71]
- [ ] CHK004 Is an acceptance scenario defined for US4 when the external agent is unreachable or times out (503), or is agent failure intentionally excluded from the story's acceptance criteria? [Gap, Edge Case §116 vs Spec §68-71]
- [x] CHK005 Are acceptance scenarios defined for US5 and US6 covering the missing-resume prerequisite (user has a valid `job_offer_id` but never uploaded a resume), given both stories declare US1 as a dependency? [Gap, Spec §78-90, §99-108] — **Resolved**: US5 scenario 3 added (404, annotated as not realistic in practice); US6 scenarios 1-2 now require having fetched job offers, which requires a resume.
- [x] CHK006 Is an acceptance scenario defined for US6 with a non-existing `job_offer_id` (404), mirroring US5 scenario 2, or is the adapted-resume endpoint intentionally specified without a not-found case? [Gap, Spec §105-108 vs §86-88] — **Resolved**: US6 scenario 3 added (404 Not Found).
- [x] CHK007 Is an acceptance scenario defined for US6 covering cross-user access (mismatched `user_identifier` → 403), given the endpoint embeds a user identifier in the path like US3? [Gap, Edge Case §119 vs Spec §105-108] — **Resolved**: US6 scenario 4 added (403 Forbidden).
- [ ] CHK008 Is the empty-file (0 bytes) upload case reflected in US1/US2 acceptance scenarios, or is it intentionally specified only as an Edge Case? [Gap, Edge Case §113 vs Spec §21-24, §38-42]
- [ ] CHK009 Are acceptance scenarios defined for the 503 Keycloak-outage case on any endpoint, or is infrastructure failure deliberately excluded from story-level acceptance? [Gap, Edge Case §115]

## Clarity

- [x] CHK010 Is "a valid resume that has already been uploaded" (US1 scenario 4) unambiguous — does 409 trigger on identical file content, on any prior upload by the same user, or on matching file name? [Ambiguity, Spec §24] — **Resolved**: scenario 4 rewritten — 409 on any prior upload by the user (same or different file); replacement only via `PUT /resumes`. Also codified as FR-017.
- [ ] CHK011 Is "the resume is persisted and retrievable" (US1 Independent Test) measurable — does "retrievable" mean via `GET /resumes/{user_identifier}`, and is byte- or content-equivalence required? [Ambiguity, Spec §19]
- [ ] CHK012 Is "verifying the new version is stored" (US2 Independent Test) defined measurably — what observable output distinguishes the new version from the old (content, format, timestamp)? [Ambiguity, Spec §36]
- [ ] CHK013 Is "the defined JSON schema" (US4 scenario 1 and Independent Test) resolvable within this section — the response schema is referenced but not defined in User Scenarios & Testing; is the pointer to another section/document explicit enough for a tester? [Ambiguity, Spec §66, §69]
- [x] CHK014 Is "enriched with an updated resume" (US4 story statement) defined — does the job-offers flow return an adapted resume per offer, and is that wording consistent with the response schema's `adapted_resume` field? [Ambiguity, Spec §62] — **Resolved**: story now says "enriched with an adapted resume" and scenario 1 enumerates the per-offer contents (adapted resume, description, score, salary range, employees).
- [ ] CHK015 Is "incorporates the prompt into the adaptation" (US6 scenario 2) specified measurably — how does a tester verify the prompt was incorporated? [Measurability, Spec §107]
- [x] CHK016 Is "non-authenticated user" defined consistently — does it cover missing token, expired token, and invalid signature, or only a missing `Authorization` header? [Ambiguity, Spec §22, §39, §56, §70, §89, §108 vs Edge Case §114] — **Resolved**: Edge Cases now define authentication (JWT verified against Keycloak and not expired); all other cases are non-authenticated → 401.
- [x] CHK017 Is "a valid `job_offer_id`" (US5 scenario 1, US6 scenario 1) defined — valid UUID format, existing in storage, or both? [Ambiguity, Spec §86, §106] — **Resolved**: scenarios now use "existing `job_offer_id`" (US5) and "who has fetched job offers" (US6); non-existing ids → 404.

## Consistency

- [x] CHK018 Is the user identifier naming consistent across stories — US3/US6 use `{user_identifier}` in paths while the spec elsewhere designates email as the preferred identifier; is the path parameter's expected value stated in this section? [Consistency, Spec §53, §55, §103, §105] — **Resolved**: all paths now use `{user_email}`; FR-009/FR-012/FR-016 updated accordingly.
- [ ] CHK019 Is the set of acceptance scenarios per story consistent in coverage — US1/US2 include a conflict/not-found case and US5 includes 404+400, but US3 lacks 403, US4 lacks invalid-value 400s, and US6 lacks 404/403; is this asymmetry intentional and documented? [Consistency, Spec §21-24, §38-42, §55-57, §68-71, §86-90, §105-108]
- [ ] CHK020 Is the response format wording consistent — US3/US6 say "pdf format using multipart/form-data" and US5 says "plain-text format using multipart/form-data"; is multipart the required success-response mechanism for all file downloads stated uniformly? [Consistency, Spec §55, §86, §106]
- [ ] CHK021 Are priority assignments consistent with stated dependencies — US3 (P2) is independent of US4 (P2), but US5/US6 (P3) depend on US4; is the P2 grouping of US3 and US4 justified given US4's dependency on US1 (P1) is explicit while US3's is not? [Consistency, Spec §47-49, §64-66]
- [x] CHK022 Is terminology consistent between story actors — "user of an API client" (US1-US3) vs "job seeker" (US4-US6); do both denote the same authenticated principal with identical auth behavior? [Consistency, Spec §13, §31, §47, §62, §78, §99] — **Resolved**: US4-US6 now use "API client user"; all stories denote the same authenticated principal.

## Coverage & Scenario Quality

- [ ] CHK023 Does every acceptance scenario follow the Given/When/Then structure with an observable Then (status code or response body), with no scenario leaving the outcome implicit? [Coverage, Spec §21-24, §38-42, §55-57, §68-71, §86-90, §105-108]
- [ ] CHK024 Does each story's Independent Test describe an end-to-end verification that requires no other story's pass/fail state beyond declared dependencies? [Coverage, Spec §19, §36, §53, §66, §84, §103]
- [ ] CHK025 Are the Edge Cases each mapped to at least one user story's endpoint, or are any edge cases orphaned (e.g., 503 agent outage applies to US4/US5/US6 but is not referenced by them)? [Coverage, Edge Case §113-119]
- [x] CHK026 Is the happy-path scenario for each story sufficient to distinguish success from partial success (e.g., US4: is an empty list of qualified offers a valid 200 response, and is that case specified)? [Ambiguity, Spec §69] — **Resolved**: US4 scenario 2 added — empty list with `SUCCESS` and 200; also codified in FR-010.
- [ ] CHK027 Are recovery/undo expectations specified where relevant — e.g., after a failed `PUT /resumes` (conversion error), is the previous resume required to remain intact? [Gap, Spec §38-42]

## Measurability & Testability

- [ ] CHK028 Does every Then clause name an exact HTTP status code or a verifiable response property, with no vague outcomes like "is stored" left without an observable check? [Measurability, Spec §21, §38]
- [ ] CHK029 Is "success response" (US1 scenario 1) defined — status code 200 and a `SUCCESS` status body, or is the exact success contract left to another section? [Ambiguity, Spec §21]
- [ ] CHK030 For US4 scenario 1, is it testable whether the returned offers must have been *published within* `time_range`, and how a tester controls the agent's results to verify filtering? [Measurability, Spec §69]
- [ ] CHK031 Is the multipart/form-data success response for downloads specified precisely enough to test — part names, content types, and whether a status field accompanies the file? [Measurability, Spec §55, §86, §106]

## Notes

- Items marked [Gap] flag missing requirement coverage; [Ambiguity] flags unclear wording; [Consistency] flags conflicts or asymmetry; [Measurability]/[Coverage] flag testability concerns.
- Check off completed items as `[x]` when the spec is clarified or the gap is confirmed as intentional.
- Remaining spec sections (Requirements, Success Criteria, Assumptions) will be checklist-reviewed separately.
