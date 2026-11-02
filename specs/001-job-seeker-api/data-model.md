# Phase 1 — Data Model

**Feature**: `001-job-seeker-api` | **Date**: 2026-11-02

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

### `jobs` — job offers fetched by the agent

One document per job offer returned by the agent (shared across users; per-user scoring lives in `jobs_scored`).

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `job_offer_id` | string (UUID) | required, unique index | generated at creation time |
| `role_title` | string | required | from the agent |
| `company` | string | required | from the agent |
| `published_date` | string | `YYYY-MM-DD` (UTC, date only) | from the agent |
| `description` | BinData | required | zip-compressed full job description (D12) |
| `employees` | number | integer ≥ 0 | from the agent |
| `salary_range` | string | optional/empty allowed | from the agent |

### `jobs_scored` — per-user job scores

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `email` | string | required | owner of the score |
| `job_offer_id` | string (UUID) | required | references `jobs.job_offer_id` |
| `score` | number | float in `[0, 1]` | agent's evaluation confidence |

Compound unique index on `(email, job_offer_id)` prevents duplicate scoring rows for the same user/offer pair.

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
- Adapted-resume files are created by the `GET /job-offers` flow and may be overwritten by the US6 endpoint when `user_prompt` is supplied (D13).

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
| `role_title` | GET /job-offers | required, `^[A-Za-z][A-Za-z ]*$` | 400 |
| `time_range` | GET /job-offers | required, `^\d{2}[DH]$` | 400 |
| `min_score` | GET /job-offers | optional, float in `[0, 1]` | 400 |
| `job_offer_id` | GET /cover-letter, US6 | required (path/query), UUID format | 400 |
| `user_prompt` | GET /cover-letter, US6 | optional string | — |
| `user_email` | GET /resumes/... | path, must equal JWT email claim | 403 |
| upload file | POST/PUT /resumes | required, `.pdf`/`.docx`/`.md`, 0 < size ≤ 10 MB | 400 |

## Entity relationships

```text
Resume (resumes) 1 ── 0..1 resume file on disk
Resume (resumes) 1 ── n JobScored (jobs_scored) n ── 1 Job (jobs)
Job (jobs) 1 ── 0..1 adapted-resume file on disk (per user folder)
```

- A cover letter is **not persisted**: it is generated on demand by the agent and returned as plain text (spec Key Entities lists it as a conceptual entity only).
- `jobs` documents are shared reference data; user-specific data (`jobs_scored`, files under the user folder) is always keyed by the JWT email.
