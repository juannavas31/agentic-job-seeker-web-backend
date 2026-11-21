# Phase 1 — Data Model

**Feature**: `001-job-seeker-api` | **Date**: 2026-11-22

Persistence uses Beanie documents in MongoDB and PDF files in the local file system. Field ownership follows the current [specification](./spec.md) and planning decisions in [research.md](./research.md).

## MongoDB collections

### `profiles` — registered user profiles

One record per Keycloak user. `userId` is the Keycloak `sub` claim and primary lookup key.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `userId` | string | required, unique/indexed | Keycloak `sub` claim |
| `email` | string | required, unique/indexed | Keycloak email claim; preferred user identifier |
| `credit` | number | optional | Credit available to the user; not consumed in the first release |

`userId` and email are immutable. Creating a profile stores the identity claims and optional credit. Profile updates currently change only credit.

### `resumes` — uploaded resume metadata

One record per user email. The resume document points to a PDF file under the local storage root; file bytes are not stored in MongoDB.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `email` | string | required, unique/indexed | Owner's validated JWT email |
| `resume` | string | required; empty string until upload | Stored PDF file name |
| `last_updated` | string | ISO-8601 UTC | Set after successful upload or replacement |

**State transitions**: empty `resume` → `POST /resumes` → stored PDF file name → `PUT /resumes` → replaced file name and updated timestamp. There is no resume-delete endpoint.

### `jobs` — fetched and evaluated job offers

One document per offer/user/search result. This collection is also the cache source.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `job_offer_id` | string (UUID) | required, unique/indexed | Generated when persisting an offer |
| `email` | string | required, indexed | Offer owner |
| `role_search_string` | string | required, indexed | Requested search phrase |
| `role_title` | string | required | Normalized title from the agent |
| `company` | string | required | Company name |
| `location` | string | required, indexed | Requested/normalized location |
| `presence` | string | one of `on-site`, `hybrid`, `remote`, `unknown` | Work arrangement |
| `published_date` | string | UTC date, `YYYY-MM-DD` | Publication date |
| `description` | BSON binary | required | ZIP-compressed full description |
| `employees` | integer | non-negative | Company employee count |
| `salary_range` | string | required; may be empty | Reported salary range |
| `score` | number | `[0, 1]` | Resume-to-offer evaluation |
| `adapted_resume` | string | required | URL/path resolving to the adapted PDF |
| `time_stamp` | string | ISO-8601 UTC, indexed | Time offer was fetched and stored |

Cache lookup filters on `email`, `role_search_string`, `location`, and the lower timestamp bound from `get_time_stamp(time_range)`. The default minimum score is `MIN_RESUME_SCORE` (`0.5`).

## File-system layout

`STORAGE_ROOT` defaults to `resumes/`. A per-user directory uses the user's email with `@` replaced by `-`; all path components derived from user or agent data must be sanitized and kept under the configured root.

```text
resumes/
└── {user-email-with-@-replaced}/
    ├── {stored-resume-name}.pdf
    └── {safe-role-title}_{safe-company}.pdf
```

**Consistency rules**:

- Empty `resumes.resume` means no resume exists; download and replace return 404.
- Non-empty metadata with a missing source PDF is an internal consistency error (500).
- A missing pre-generated adapted PDF is an internal consistency error (500); the response should advise requesting regeneration with `prompt`.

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

File success responses use multipart/form-data with a `status` part and a file part.

### Job offer response item

```text
{
  job_offer_id: string (UUID),
  role_title: string,
  company: string,
  location: string,
  presence: "on-site" | "hybrid" | "remote" | "unknown",
  published_date: string (YYYY-MM-DD),
  description: string (base64-encoded ZIP bytes),
  employees: integer,
  salary_range: string,
  score: number [0, 1],
  adapted_resume: string (download URL)
}
```

### Query and upload validation

| Parameter | Endpoint | Rule |
|---|---|---|
| `role_search_string` | `GET /job-offers` | Required; letters and spaces only |
| `location` | `GET /job-offers` | Required free text |
| `time_range` | `GET /job-offers` | Required; `^\d{2}[DH]$` |
| `min_score` | `GET /job-offers` | Optional float `[0, 1]`; defaults to `MIN_RESUME_SCORE=0.5` |
| `use_cache` | `GET /job-offers` | Optional boolean; defaults to `false` |
| `job_offer_id` | `GET /cover-letter`, adapted resume | Required UUID |
| `user_prompt` | `GET /cover-letter` | Optional string |
| `prompt` | adapted-resume endpoint | Optional string |
| `user_email` | resume upload form/path | Must match the JWT email claim |
| `file` | `POST/PUT /resumes` | Required non-empty `.pdf`, `.docx`, or `.md` |

## Relationships

```text
Profile (profiles) 1 ── 0..1 Resume metadata (resumes) 1 ── 0..1 source PDF
Resume metadata 1 ── n Job (jobs)
Job (jobs) 1 ── 0..1 adapted-resume PDF
```

Cover letters are generated on demand and are not persisted by this feature.
