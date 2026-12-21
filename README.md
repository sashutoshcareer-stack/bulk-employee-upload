# Bulk employee upload

## Submission links

- GitHub repository: https://github.com/sashutoshcareer-stack/bulk-employee-upload
- Live interview demo: https://peopleops-interview.vercel.app
- Submission archive: `project-interview.zip`

**[Try the interview demo on Vercel](https://peopleops-interview.vercel.app/)**. Use the Sample CSV and Corrected CSV downloads to try the workflow. The sample adds one employee, skips one duplicate and reports one invalid row. The corrected file adds one more employee. Reset demo restores the 50 original records in this browser.

The hosted preview runs the Python validator in a web worker and stores records locally in IndexedDB. Use synthetic data only. To evaluate the real FastAPI endpoints, PostgreSQL storage and concurrency controls, run the full stack below.

[Interview presentation](docs/PeopleOps-Presentation.pptx) · [Interview team guide (PDF)](docs/PeopleOps-Guide.pdf)

With Docker Desktop or Docker Engine and Compose v2 running, open a terminal in this directory and run

```sh
docker compose up
```

Visit [the directory](http://127.0.0.1:8080) when the frontend starts. The first build downloads images and dependencies. The local database retains its data across `docker compose down` and restarts.

## Try the workflow

Preview the [desktop directory](docs/directory.png) or [mobile upload in dark mode](docs/mobile-upload.png). Use **CSV template** for the required header and **Import guide** for formatting rules. Drag a file into the import area or select **Choose file**. Confirm its name and size, then select **Import CSV**. Open any employee for the full record.

1. On a fresh database, check that 50 employees appear.
2. Import `data/upload-1.csv`. Watch the counters, then click **Download error report**. The first rejected record starts on line 101.
3. Import `data/upload-2-corrected.csv`. Search the list or use Previous and Next. Import it again to check idempotency.

| File | Rows | Added | Duplicates | Rejected | Directory total |
|---|---:|---:|---:|---:|---:|
| Initial upload | 500 | 483 | 9 | 8 | 533 |
| Corrected upload | 496 | 8 | 488 | 0 | 541 |
| Corrected again | 496 | 0 | 496 | 0 | 541 |

Use the exact header shown in [data/README.md](data/README.md). The maximum CSV size is 16 MiB and the maximum row count is 50,000.

## Verification

Run the test suite in its own container. PostgreSQL must be healthy and the test command starts it if needed.

```sh
docker compose --profile test run --build --rm tests
```

For local development with Python 3.12 in a virtual environment, use

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check backend tests
ruff format --check backend tests
```

API tests run when `DATABASE_URL` points to a PostgreSQL test database with permission to create schemas. They create and drop a random schema per test. Without that variable only unit tests run.

### Optional browser test

With the same test database configured, run these commands from the repository root.

```sh
python -m pip install playwright==1.66.1
python -m playwright install chromium
python -m pytest -q tests/browser_workflow.py
```

To use an existing Microsoft Edge installation, set `$env:BROWSER_CHANNEL="msedge"` in PowerShell and skip the Chromium download. The test starts a loopback server on a free port using a temporary PostgreSQL schema.

## Local use

Only the loopback interface is published. This demo has no sign-in. Anyone with local access can read employee records and submit files. Use synthetic data. Set `POSTGRES_PASSWORD` and `APP_DB_PASSWORD` in an untracked `.env` before first startup to replace the demo passwords. Existing volumes retain their original credentials.

See [spec.md](spec.md) for decisions and [plan.md](plan.md) for the implementation plan.
