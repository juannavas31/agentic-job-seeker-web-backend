# Requirements Quality Checklist: User Scenarios & Testing

**Purpose**: Validate the completeness, clarity, consistency, and measurability of the requirements written in the "User Scenarios & Testing" section of [spec.md](../spec.md) — this checklist tests the requirements themselves, not the implementation.
**Created**: 2026-11-03 (regenerated after spec update adding US5 cache story and renumbering)
**Feature**: [spec.md](../spec.md) — section "User Scenarios & Testing (mandatory)" only
**Scope note**: Items reference spec.md line numbers. Out-of-scope sections (Requirements, Success Criteria, Assumptions) are intentionally not reviewed here.

## Completeness

- [ ] CHK001 Is an acceptance scenario defined for US3 when the stored resume file is missing on disk while metadata exists (the 500 inconsistency case), or is that outcome intentionally left out of story-level acceptance? [Gap, Spec §57-60]
- [ ] CHK002 Are acceptance scenarios defined for US4/US5 covering invalid *values* of `role_search_string`, `time_range`, `min_score`, and `use_cache` (not just missing parameters), given the Edge Cases define 400 responses for malformed `time_range` and out-of-range `min_score`? [Gap, Edge Case §137-138 vs Spec §72-76, §91-93]
- [ ] CHK003 Is an acceptance scenario defined for US4 when the external agent is unreachable or times out (503), or is agent failure intentionally excluded from the story's acceptance criteria? [Gap, Edge Case §136 vs Spec §72-76]
- [ ] CHK004 Is an acceptance scenario defined for US5 covering the missing-resume prerequisite (404), mirroring US4 scenario 5, given both stories share the endpoint and US5's scenarios omit it? [Gap, Spec §76 vs §91-93]
- [ ] CHK005 Is an acceptance scenario defined for US5 covering missing mandatory parameters (400), mirroring US4 scenario 4, given both stories share the same endpoint and parameter contract? [Gap, Spec §75 vs §91-93]
- [ ] CHK006 Is the empty-file (0 bytes) upload case reflected in US1/US2 acceptance scenarios, or is it intentionally specified only as an Edge Case? [Gap, Edge Case §133 vs Spec §21-24, §38-42]
- [ ] CHK007 Are acceptance scenarios defined for the 503 Keycloak-outage case on any endpoint, or is infrastructure failure deliberately excluded from story-level acceptance? [Gap, Edge Case §135]
- [ ] CHK008 Is an acceptance scenario defined for US7 when the stored adapted-resume file is missing on disk (500, regenerate with prompt), given the plan notes define this outcome? [Gap, Spec §122-126]
- [ ] CHK009 Is an acceptance scenario defined for US6 covering the agent-unreachable case (503), given cover-letter generation always invokes the agent? [Gap, Edge Case §136 vs Spec §104-108]

## Clarity

- [ ] CHK010 Is "the resume is persisted and retrievable" (US1 Independent Test) measurable — does "retrievable" mean via `GET /resumes/{user_email}`, and is byte- or content-equivalence required? [Ambiguity, Spec §19]
- [ ] CHK011 Is "verifying the new version is stored" (US2 Independent Test) defined measurably — what observable output distinguishes the new version from the old (content, format, timestamp)? [Ambiguity, Spec §36]
- [ ] CHK012 Is "the defined JSON schema" (US4/US5 scenario 1 and Independent Tests) resolvable within this section — the response schema is referenced but not defined in User Scenarios & Testing; is the pointer to another section/document explicit enough for a tester? [Ambiguity, Spec §68, §72, §86, §90]
- [ ] CHK013 Is "a new resume pdf file adapted to the job offer according to the user's prompt" (US7 scenario 2) specified measurably — how does a tester verify the prompt was incorporated? [Measurability, Spec §123]
- [ ] CHK014 Is "web application cache" (US5 story statement) defined — the section does not state what the cache is (MongoDB `jobs` collection) or its freshness semantics; is that intentionally left to the Requirements/plan? [Ambiguity, Spec §80]
- [ ] CHK015 Is `use_cache` optionality stated in this section — US4/US5 scenarios always pass it explicitly, but is a request without `use_cache` defined (default `false`) anywhere in the stories? [Ambiguity, Spec §72, §90]
- [ ] CHK016 For US5 scenario 1, is "cached data" scoped per user and per search — i.e., must the response only include offers previously fetched for the same `role_search_string` and within `time_range`? [Ambiguity, Spec §90]

## Consistency

- [ ] CHK017 Is the set of acceptance scenarios per story consistent in coverage — US4 has 5 scenarios (incl. 400/404) while US5, sharing the same endpoint and contract, has only 3 (no 400, no 404-resume); is this asymmetry intentional and documented? [Consistency, Spec §72-76 vs §91-93]
- [ ] CHK018 Is the response format wording consistent — US3/US7 say "pdf format using multipart/form-data" and US6 says "plain-text format using multipart/form-data"; is multipart the required success-response mechanism for all file downloads stated uniformly? [Consistency, Spec §57, §104, §122]
- [ ] CHK019 Are priority assignments consistent with stated dependencies — US3 (P2) is independent of US4 (P2), but US6/US7 (P3) depend on US4/US5; is the P2 grouping of US3/US4/US5 justified given their differing dependency depth? [Consistency, Spec §47-49, §64-66, §80-82]
- [ ] CHK020 Is US7 scenario 1 consistent with US5 — when job offers came from the cache (`use_cache=true`), is "the same adapted resume pdf file that was generated when the user requested job offers" still guaranteed to exist and be returned? [Consistency, Spec §122 vs §90]
- [ ] CHK021 Is the `user_prompt` parameter naming consistent — US6 lists it as optional in the endpoint description (FR-011) but no US6 acceptance scenario exercises it, while US7 does; is the US6 `user_prompt` behavior intentionally unspecified at story level? [Consistency, Spec §104-108 vs §122-126]

## Coverage & Scenario Quality

- [ ] CHK022 Does every acceptance scenario follow the Given/When/Then structure with an observable Then (status code or response body), with no scenario leaving the outcome implicit? [Coverage, Spec §21-24, §38-42, §57-60, §72-76, §90-93, §104-108, §122-126]
- [ ] CHK023 Does each story's Independent Test describe an end-to-end verification that requires no other story's pass/fail state beyond declared dependencies? [Coverage, Spec §19, §36, §53, §68, §86, §101, §119]
- [ ] CHK024 Are the Edge Cases each mapped to at least one user story's endpoint, or are any edge cases orphaned (e.g., 503 agent outage applies to US4/US6/US7 but is not referenced by them)? [Coverage, Edge Case §132-139]
- [ ] CHK025 Are recovery/undo expectations specified where relevant — e.g., after a failed `PUT /resumes` (conversion error), is the previous resume required to remain intact? [Gap, Spec §38-42]
- [ ] CHK026 For US4 scenario 1, is it specified whether the agent's results are persisted (so that a later `use_cache=true` call returns them), given US5's Independent Test depends on that persistence? [Gap, Spec §72 vs §86]

## Measurability & Testability

- [ ] CHK027 Does every Then clause name an exact HTTP status code or a verifiable response property, with no vague outcomes like "is stored" left without an observable check? [Measurability, Spec §21, §38]
- [ ] CHK028 Is "success response" (US1 scenario 1) defined — status code 200 and a `SUCCESS` status body, or is the exact success contract left to another section? [Ambiguity, Spec §21]
- [ ] CHK029 For US4 scenario 1, is it testable whether the returned offers must have been *published within* `time_range`, and how a tester controls the agent's results to verify filtering? [Measurability, Spec §72]
- [ ] CHK030 Is the multipart/form-data success response for downloads specified precisely enough to test — part names, content types, and whether a status field accompanies the file? [Measurability, Spec §57, §104, §122]
- [ ] CHK031 For US5's Independent Test, is "without invoking the agent" observable by the tester — e.g., via a stubbed agent that fails the test if called, or via response-time/logging assertions? [Measurability, Spec §86]

## Notes

- Items marked [Gap] flag missing requirement coverage; [Ambiguity] flags unclear wording; [Consistency] flags conflicts or asymmetry; [Measurability]/[Coverage] flag testability concerns.
- Check off completed items as `[x]` when the spec is clarified or the gap is confirmed as intentional.
- Remaining spec sections (Requirements, Success Criteria, Assumptions) will be checklist-reviewed separately.
