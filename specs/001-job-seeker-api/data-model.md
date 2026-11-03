# Phase 1 — Data Model

**Feature**: `001-job-seeker-api` | **Date**: 2026-11-02 | **Updated**: 2026-11-03

Persistence is split between MongoDB (via Beanie documents) and the local file system (via `Local_File`). Collection names and field schemas follow `/speckit-prompts/plan.md`; reconciliation decisions are recorded in [research.md](./research.md) (D5, D6).

## MongoDB collections

### `resumes` — user and resume metadata

Managed through the `Resume` repository class (D5). One document per user, upserted on first resume upload. The collection is named after the resource it represents: resumes, handled at the `/resumes` endpoints.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `userId` | string | required, indexed | Keycloak `sub` claim from the JWT |
| `email` | string | required, unique index | Keycloak `email` claim; preferred user identifier (FR-005) |
| `resume` | string | default `""` | stored resume file name; empty means no resume uploaded |
| `last_updated` | string | ISO-8601 UTC datetime | set on every successful upload/replace |

**State transitions**: `resume = ""` (no resume) → `POST /resumes` → `resume = "<file-name>"` → `PUT /resumes` → `resume`/`last_updated` updated. There is no delete flow in this feature.

### `jobs` — job offers fetched for a user

One document per job offer found for a user. The collection is per-user and self-sufficient: it carries the score and the adapted-resume URL, so it also serves as the cache store for `GET /job-offers?use_cache=true` (D12).

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `job_offer_id` | string (UUID) | required, unique index | generated at creation time |
| `user_email` | string | required, indexed | owner of the offer (JWT email) |
| `role_search_string` | string | required, indexed | search string used to find this job |
| `role_title` | string | required | from the agent |
| `company` | string | required | from the agent |
| `location` | string | required, indexed | from the agent; part of the cache lookup key |
| `presence` | string (enum) | one of `on-site`, `hybrid`, `remote`, `unknown` | from the agent |
| `published_date` | string | `YYYY-MM-DD` (UTC, date only) | from the agent |
| `description` | BinData | required | zip-compressed full job description (D12) |
| `employees` | number | integer ≥ 0 | from the agent |
| `salary_range` | string | optional/empty allowed | from the agent |
| `score` | number | float in `[0, 1]` | agent's evaluation confidence for this user |
| `adapted_resume` | string (URL) | required | URL to directly download the adapted resume |
| `time_stamp` | string | ISO-8601 UTC datetime | when the offer was found; indexed for cache cutoffs |

Cache queries filter on `(user_email, role_search_string, location)` with `time_stamp >= get_time_stamp(time_range)` and apply `min_score` (defaulting to `MIN_RESUME_SCORE` when omitted) (D12).

## File-system layout

Root is configurable (`STORAGE_ROOT`, default `resumes/`). Each user folder is the user's email with `@` replaced by `-` (D6).

```text
resumes/
└── {user-email-with-hyphens}/
    ├── {file-name}.pdf                 # original resume (always stored as PDF)
    └── {role_title}_{company}.pdf      # adapted resume per job offer
```

**Consistency rules**:

- `resumes.resume` empty ⇔ no resume file expected (404 on download/replace).
- `resumes.resume` non-empty but file missing on disk → data inconsistency → **500 Internal Server Error** (per the GET /resumes notes).
- Adapted-resume files are created by the `GET /job-offers` flow. The US7 endpoint returns the file pointed to by the job's `adapted_resume` property when no `user_prompt` is given (500 if the file is missing on disk, advising regeneration with a prompt), and regenerates it via the agent when `user_prompt` is supplied (D13).

## API-level schemas (Pydantic, `app/schemas/`)

### Envelope (`common.py`)

```text
SuccessResponse: { status: "SUCCESS", ...payload fields }
ErrorResponse:   { status: "FAILURE", detail: string }
```

### Job offer response item (`job_offers.py`)

```text
{
  job_offer_id: string (UUID),
  role_title: string,
  company: string,
  location: string,
  presence: string,  # on-site | hybrid | remote | unknown
  published_date: string (YYYY-MM-DD),
  description: string (base64 of the zip-compressed description),
  employees: integer,
  salary_range: string,
  score: float [0, 1],
  adapted_resume: string  # URL of GET /api/v1/resumes/{user_email}/job_offer/{job_offer_id}
}
```

### Query-parameter validation

| Parameter | Endpoint | Rule | Error |
|---|---|---|---|
| `role_search_string` | GET /job-offers | required, `^[A-Za-z][A-Za-z ]*$` | 400 |
| `time_range` | GET /job-offers | required, `^\d{2}[DH]$` | 400 |
| `location` | GET /job-offers | required, free-text string (no format rules) | 400 |
| `min_score` | GET /job-offers | optional, float in `[0, 1]`, defaults to `MIN_RESUME_SCORE` (0.5) | 400 |
| `use_cache` | GET /job-offers | optional boolean (`true`/`false`), default `false` | 400 |
| `job_offer_id` | GET /cover-letter, US7 | required (path/query), UUID format | 400 |
| `user_prompt` | GET /cover-letter, US7 | optional string | — |
| `user_email` | GET /resumes/... | path, must equal JWT email claim | 403 |
| upload file | POST/PUT /resumes | required, `.pdf`/`.docx`/`.md`, 0 < size ≤ 10 MB | 400 |

## Entity relationships

```text
Resume (resumes) 1 ── 0..1 resume file on disk
Resume (resumes) 1 ── n Job (jobs)
Job (jobs) 1 ── 0..1 adapted-resume file on disk (in the owner's user folder)
```

- A cover letter is **not persisted**: it is generated on demand by the agent and returned as plain text (spec Key Entities lists it as a conceptual entity only).
- `jobs` documents are per-user: `user_email` keys each offer to its owner, and `role_search_string` + `time_stamp` support cache lookups (D12).
