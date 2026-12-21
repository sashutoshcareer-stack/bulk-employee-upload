import csv
import io
import threading
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse

from .importer import connect, initialize, process
from .validation import FIELDS, MAX_BYTES, safe_cell

slots = threading.BoundedSemaphore(3)


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize()
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health():
    with connect() as db:
        db.execute("SELECT 1 FROM employees LIMIT 1")
    return {"ready": True}


def run_import(upload_id, content):
    try:
        process(upload_id, content)
    finally:
        slots.release()


@app.post("/api/uploads", status_code=202)
def upload(file: UploadFile, background_tasks: BackgroundTasks):
    if (
        not file.filename
        or not file.filename.lower().endswith(".csv")
        or len(file.filename) > 255
        or "\0" in file.filename
    ):
        raise HTTPException(400, "Choose a CSV file with a valid filename.")
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "All import slots are busy. Try again shortly.")
    try:
        content = file.file.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise HTTPException(413, "Maximum file size is 16 MiB.")
        upload_id = uuid4()
        with connect() as db:
            db.execute(
                "INSERT INTO uploads(id,filename) VALUES (%s,%s)",
                (upload_id, file.filename),
            )
        background_tasks.add_task(run_import, upload_id, content)
    except Exception:
        slots.release()
        raise
    return {"id": upload_id, "status": "queued"}


@app.get("/api/uploads/{upload_id}")
def status(upload_id: UUID):
    with connect() as db:
        result = db.execute(
            "SELECT *, inserted + duplicate AS accepted FROM uploads WHERE id=%s",
            (upload_id,),
        ).fetchone()
    if not result:
        raise HTTPException(404, "Upload not found.")
    return result


def report_rows(upload_id):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)
    writer.writerow(["input_row_number", *FIELDS, "extra_columns", "errors"])
    with connect() as db, db.cursor(name="report") as rows:
        rows.execute(
            "SELECT line,original,errors FROM upload_errors WHERE upload_id=%s ORDER BY line",
            (upload_id,),
        )
        for item in rows:
            original = item["original"]
            values = (original + [""] * len(FIELDS))[: len(FIELDS)]
            writer.writerow(
                [
                    item["line"],
                    *map(safe_cell, values),
                    safe_cell(" | ".join(original[len(FIELDS) :])),
                    item["errors"],
                ]
            )
            if buffer.tell() >= 65536:
                yield buffer.getvalue()
                buffer.seek(0)
                buffer.truncate()
    yield buffer.getvalue()


@app.get("/api/uploads/{upload_id}/errors.csv")
def report(upload_id: UUID):
    if status(upload_id)["status"] != "completed":
        raise HTTPException(409, "Report requires a completed upload.")
    return StreamingResponse(
        report_rows(upload_id),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="errors-{upload_id}.csv"'
        },
    )


@app.get("/api/departments")
def departments():
    with connect() as db:
        rows = db.execute(
            "SELECT DISTINCT department FROM employees ORDER BY department"
        )
        return [row["department"] for row in rows]


@app.get("/api/employees")
def employees(
    page: int = Query(1, ge=1, le=1000000),
    size: int = Query(25, ge=1, le=100),
    q: str = Query("", max_length=100),
    department: str | None = Query(None, max_length=8192),
):
    where = """ WHERE strpos(lower(concat_ws(' ',first_name,last_name,email,mobile,department,designation)),lower(%s))>0"""
    params = [q.strip()]
    if department:
        where += " AND department = %s"
        params.append(department)
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        total = db.execute(
            "SELECT count(*) AS n FROM employees" + where, params
        ).fetchone()["n"]
        items = db.execute(
            "SELECT "
            + ",".join(FIELDS)
            + " FROM employees"
            + where
            + " ORDER BY id LIMIT %s OFFSET %s",
            [*params, size, (page - 1) * size],
        ).fetchall()
    return {"total": total, "page": page, "size": size, "items": items}
