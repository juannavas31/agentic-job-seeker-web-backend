# Phase 1 — Data Model

**Feature**: `001-job-seeker-api` | **Date**: 2026-12-01

Persistence uses Beanie documents in MongoDB and resume/adapted-resume artifacts in the local file system. Field ownership follows the current [specification](./spec.md) and planning decisions in [research.md](./research.md).

## MongoDB collections

### `profile` — registered user profiles

One record per Keycloak user. `userId` is the Keycloak `sub` claim and primary lookup key.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `userId` | string | required, unique/indexed | Keycloak `sub` claim |
| `email` | string | required, unique/indexed | Keycloak email claim; preferred user identifier |
| `credit` | number | optional | Credit available to the user; not consumed in the first release |

`userId` and email are immutable. Creating a profile stores the identity claims and optional credit. Profile updates currently change only credit.

### `resumes` — uploaded resume metadata

One record per user email. The resume document stores a shared base file name; PDF, DOCX, and Markdown bytes are stored as files under the local storage root.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `email` | string | required, unique/indexed | Owner's validated JWT email |
| `resume` | string | required; empty string until upload | Shared base file name used by all three format files |
| `last_updated` | string | ISO-8601 UTC | Set after successful upload or replacement |

**State transitions**: empty `resume` → `POST /resumes` → base file name with PDF/DOCX/MD artifacts → `PUT /resumes` → replaced artifacts and updated timestamp. There is no resume-delete endpoint.

### `jobs` — fetched and evaluated job offers

One document per offer/user/search result. This collection is also the cache source.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `job_offer_id` | string (UUID) | required, unique/indexed | Generated when persisting an offer |
| `email` | string | required, indexed | Offer owner; canonical persisted ownership field |
| `role_search_string` | string | required, indexed | Requested search phrase |
| `search_location` | string | required, indexed | Location criterion supplied for the search; used for exact cache scoping |
| `role_title` | string | required | Normalized title from the agent |
| `company` | string | required | Company name |
| `location` | string | required | Geographical job location returned for the offer (city, country, etc.) |
| `presence` | string | required | `on-site`, `hybrid`, `remote`, or `unknown` |
| `published_date` | string | required | UTC publication date, date only |
| `description` | BSON Binary | required | ZIP-compressed full job description |
| `employees` | integer | non-negative; optional below threshold | Company employee count |
| `salary_range` | string | optional below threshold | Reported salary range |
| `score` | number | `[0, 1]` | Resume-to-offer evaluation |
| `adapted_resume` | string | optional below threshold | Direct route URL for the adapted PDF |
| `time_stamp` | string | ISO-8601 UTC, indexed | Time offer was fetched and stored |

Cache lookup filters on `email`, `role_search_string`, `search_location`, and the lower timestamp bound from `get_time_stamp(time_range)`, then retains scores greater than or equal to `min_score`. Keeping `search_location` separate from the provider's geographical `location` preserves exact query scoping without overwriting listing data. Below-threshold evaluations are persisted for history but do not appear in qualified-offer responses. The default minimum score is `MIN_RESUME_SCORE` (`0.5`).

## File-system layout

`STORAGE_ROOT` defaults to `resumes/`. A per-user directory uses the user's email with `@` replaced by `-`; all path components derived from user or agent data must be sanitized and kept under the configured root.

```text
resumes/
└── {user-email-with-@-replaced}/
    ├── {stored-resume-name}.pdf
    ├── {stored-resume-name}.docx
    ├── {stored-resume-name}.md
    └── {safe-role-title}_{safe-company}.pdf
```

**Consistency rules**:

- Empty `resumes.resume` means no resume exists; download and replace return 404.
- Non-empty metadata with a missing requested source-format file is an internal consistency error (500).
- A missing pre-generated adapted resume is an internal consistency error (500); the response should advise requesting regeneration with `user_prompt`.

## API-level schemas

### Profile request

```text
POST /profile
{
  userId: string,  # JWT sub; required and immutable
  email: string,   # JWT email; required and immutable
  credit?: number
}
```

`PATCH /profile` accepts optional numeric `credit`. `GET /profile` returns the authenticated profile fields as JSON.

### Common response envelopes

```text
JSON success: { status: "SUCCESS", ...payload }
JSON error:   { status: "FAILURE", detail: string }
```

File downloads return the requested bytes directly with the corresponding media type. When `download=false`, resume retrieval returns JSON metadata only.
Job-offer retrieval returns `{status: "SUCCESS", job_offers: [...]}`, including for an empty list.

### Job offer response item

```text
{
  job_offer_id: string (UUID),
  role_title: string,
  company: string,
  location: string,
  presence: "on-site" | "hybrid" | "remote" | "unknown",
  published_date: string,
  description: base64-encoded ZIP bytes,
  employees: integer,
  salary_range: string,
  score: number [0, 1],
  adapted_resume: string (`/api/v1/resumes/{user-email}/job-offer/{job_offer_id}?format=pdf`)
}
```

`job_offer_id` is returned so callers can use it with the cover-letter and adapted-resume endpoints. The description is stored as BSON Binary and serialized as base64 in the JSON response.

### Query and upload validation

| Parameter | Endpoint | Rule |
|---|---|---|
| `role_search_string` | `GET /job-offers` | Required; no additional format validation |
| `location` | `GET /job-offers` | Required geographical search criterion; no additional format validation |
| `time_range` | `GET /job-offers` | Required; `^\d{2}[DH]$` |
| `min_score` | `GET /job-offers` | Optional float `[0, 1]`; defaults to `MIN_RESUME_SCORE=0.5` |
| `use_cache` | `GET /job-offers` | Optional boolean; defaults to `false` |
| `job_offer_id` | `GET /cover-letter/{job_offer_id}` | Required UUID path parameter |
| `email` | `GET /resumes/{email}` | Required; must match JWT email |
| `job_offer_id` | `GET /resumes/{user-email}/job-offer/{job_offer_id}` | Required UUID path parameter |
| `user_prompt` | cover letter and adapted resume | Optional string |
| `format` | resume and adapted-resume downloads | `pdf`, `docx`, or `md`; default `pdf` |
| `download` | resume download | Boolean; default `true`; explicit `format` with `false` is invalid |
| `resume` | `POST/PUT /resumes` | Required non-empty `.pdf`, `.docx`, or `.md` |

## Relationships

```text
Profile (profile) 1 ── 0..1 Resume metadata (resumes) 1 ── 0..3 source-format files
Resume metadata 1 ── n Job (jobs)
Job (jobs) 1 ── 0..1 adapted-resume PDF
```

Cover letters are generated on demand and are not persisted by this feature. The prompt's later use of `email` for job documents is treated as the authenticated owner parameter; the `jobs` collection persists the canonical `email` field defined in its collection schema.
