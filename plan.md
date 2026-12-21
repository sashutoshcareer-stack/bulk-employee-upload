# Bulk Employee Upload — Implementation Plan

## Problem and Approach

Build a containerized end-to-end application that imports the supplied employee CSV fixtures, validates and deduplicates rows, exposes progress and a per-row error report, persists accepted employees, and provides a searchable/browseable list UI.

The implementation will use a simple FastAPI backend, PostgreSQL, and a plain HTML/JavaScript frontend. FastAPI gives asynchronous CSV processing and OpenAPI tooling; PostgreSQL provides reliable unique constraints and durable progress state. Docker Compose will start database, backend, and frontend with one command.

## Decisions

- Treat an employee as the same person for idempotency and in-file deduplication using normalized `first_name + last_name + dob + mobile`. Names and mobile are identity-bearing in the supplied data and avoid the unstable email field. Name matching will be trim-and-case-insensitive; DOBs and mobile values will be canonicalized before comparison.
- Re-upload behavior will be upsert-neutral: accepted rows with the same canonical identity will be ignored rather than inserted or updated. Corrections to an already loaded row are therefore not applied; this is intentionally documented as an idempotent ingest rather than a synchronization/edit feature.
- Rejected rows will not be persisted as employees. The error report will contain `input_row_number`, original field values, and a semicolon-separated `errors` list. CSV row 2 is the first data row in the source file.
- Canonical dates are valid Gregorian `DD-MM-YYYY`. Mobile is exactly 10 ASCII digits. Gender is exactly `F` or `M`, with surrounding whitespace removed. Mandatory text fields must be non-empty.
- Email remains optional and may be empty. Email uniqueness is not enforced because the data may legitimately repeat or omit it.
- Upload processing will run asynchronously in a background task. Status is polled from an upload record and reports totals for processed, accepted, inserted, rejected, and duplicate rows.
- Input and output CSV parsing will use the standard CSV reader/writer with UTF-8; the app will reject a missing header or report that as a file-level error rather than silently treating columns incorrectly.

## Milestones

1. **Project and container scaffold**
   - Copy the supplied data files into the repository unchanged.
   - Add FastAPI, PostgreSQL, frontend, Docker, and test configuration.
   - Create the data model and startup/preload mechanism.

2. **Validation and persistence**
   - Implement canonicalization and validation helpers.
   - Add a PostgreSQL employee identity key and upload/error persistence.
   - Implement startup loading of `data/preloaded-employees.csv`.

3. **Upload workflow**
   - Add multipart upload and asynchronous processing.
   - Implement within-file and against-database duplicate detection.
   - Create status polling and downloadable CSV error-report endpoints.

4. **Thin web UI**
   - Build upload controls with a progress/status panel and error-report download.
   - Build an employee list with pagination and basic search.
   - Add clear success/rejection/duplicate summaries.

5. **Verification and documentation**
   - Run focused unit and integration tests.
   - Exercise the full Docker Compose flow with both supplied upload fixtures.
   - Add `spec.md`, `plan.md`, `ai-log.md`, `README.md`, and root `docker-compose.yml`.

## Data Model

- `employees`
  - `id`
  - canonical employee fields
  - `identity_key` from normalized name/DOB/mobile
  - timestamps
  - unique constraint on `identity_key`
- `uploads`
  - `id`
  - original filename
  - status: `queued`, `processing`, `completed`, or `failed`
  - row counters: total, processed, inserted, duplicate, rejected
  - timestamps and optional failure message
- `upload_errors`
  - upload ID
  - input row number
  - original row values
  - validation error text

The upload table supports polling. The error table supports streaming or download through a generated CSV response.

## API Sketch

- `POST /api/uploads` — multipart CSV upload; creates an upload record and returns its ID/status.
- `GET /api/uploads/{id}` — current progress and aggregate counts.
- `GET /api/uploads/{id}/errors.csv` — downloadable per-row error report.
- `GET /api/employees` — paginated employee list, with optional search.
- `GET /health` — service readiness.

The frontend can call these APIs directly and poll every 500–1000 ms while processing.

## Test Strategy

- Unit-test required fields, DD-MM-YYYY parsing, gender/mobile formats, canonical names, and identity-key generation.
- Unit-test within-file duplicate handling and first-occurrence behavior.
- Integration-test preloaded startup import, upload processing, database duplicate detection, and idempotent re-upload.
- Use the supplied fixtures:
  - `preloaded-employees.csv` loads 50 rows.
  - `upload-1.csv` returns a report and leaves valid new rows inserted.
  - `upload-2-corrected.csv` adds no duplicates when re-uploaded after upload 1.
- Verify report row numbers correspond to input CSV physical data row numbers, including the header offset.
- Test an empty file, bad/missing headers, malformed quoted CSV, and database-startup behavior.
- Document commands for running tests and Docker Compose in `README.md`.

## Risks and Failure Modes

- Identity deduplication may merge namesakes with the same exact DOB/mobile or miss reuploads if one identity field changes. The chosen key is documented and acceptable for this fixture, but it is not a legally unique person identity.
- CSV-only validation cannot validate future join dates or realistic DOB ranges without adding assumptions; only format and required-field rules are enforced.
- A backend restart after processing is complete remains safe due to persisted status and unique constraints. A restart during in-progress processing could leave the upload in a processing state unless startup reconciliation is implemented.
- Large files are processed in bounded batches and counters are updated incrementally. A transaction strategy that commits accepted rows by batch prevents memory and rollback spikes.
- Header aliases and extra/column-reordered data are out of scope unless the exact supplied header contract is present.

## Explicitly Out of Scope

- Authentication, authorization, multi-tenant/agency isolation, and audit UI.
- Employee editing/deleting, status workflows, and correction synchronization.
- Production-grade file antivirus, malware scanning, object storage, or distributed queues.
- Reconciliation for same-person changes across uploads.
- Localization, advanced accessibility certification, and polished visual design.
- Kubernetes and production infrastructure beyond Docker Compose.

## With Another Day

- Add resumable/restart-safe upload processing and cancellation.
- Expose server-sent events or WebSockets for lower-latency progress updates.
- Add streaming CSV parsing and database copy/import optimizations.
- Add stronger matching review flows and configurable identity rules.
- Add end-to-end browser tests and a CI workflow.
- Improve startup reconciliation, structured logging, metrics, and report retention controls.
