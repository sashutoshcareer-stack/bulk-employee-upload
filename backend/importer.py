import logging
import os
from itertools import batched
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .validation import InvalidFile, records, validate

ROOT = Path(__file__).resolve().parent.parent
BATCH_SIZE = 500
logger = logging.getLogger(__name__)


def connect():
    return psycopg.connect(
        os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=5
    )


def insert_employees(db, employees):
    # Stable lock order across concurrent uploads. Keep the first valid occurrence.
    return db.execute(
        """
        INSERT INTO employees (identity_key, first_name, last_name, dob, gender,
                               mobile, email, department, designation, date_of_joining)
        SELECT DISTINCT ON (e.identity_key) e.identity_key, e.first_name, e.last_name,
               e.dob, e.gender, e.mobile, e.email, e.department, e.designation, e.date_of_joining
        FROM jsonb_array_elements(%s) WITH ORDINALITY AS src(item, position)
        CROSS JOIN LATERAL jsonb_populate_record(NULL::employees, src.item) AS e
        ORDER BY e.identity_key, src.position
        ON CONFLICT (identity_key) DO NOTHING
    """,
        (Jsonb(employees),),
    ).rowcount


def initialize():
    with connect() as db:
        db.execute((ROOT / "backend/schema.sql").read_text())
        db.execute("""UPDATE uploads SET status='failed', message='Interrupted by restart. Re-upload the file.',
                      updated_at=now() WHERE status IN ('queued','processing')""")
        seed = []
        for line, row in records((ROOT / "data/preloaded-employees.csv").read_bytes()):
            employee, errors = validate(row)
            if errors:
                raise InvalidFile(f"Invalid preload at line {line}")
            seed.append(employee)
        insert_employees(db, seed)


def save_batch(db, upload_id, batch):
    valid, invalid = [], []
    for line, row in batch:
        employee, errors = validate(row)
        if errors:
            invalid.append((upload_id, line, Jsonb(row), "; ".join(errors)))
        else:
            valid.append(employee)
    inserted = insert_employees(db, valid)
    if invalid:
        with db.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO upload_errors (upload_id,line,original,errors) VALUES (%s,%s,%s,%s)",
                invalid,
            )
    db.execute(
        """UPDATE uploads SET processed=processed+%s, inserted=inserted+%s,
                duplicate=duplicate+%s, rejected=rejected+%s, updated_at=now()
                WHERE id=%s""",
        (len(batch), inserted, len(valid) - inserted, len(invalid), upload_id),
    )


def process(upload_id: UUID, content: bytes):
    try:
        with connect() as db:
            db.execute(
                "UPDATE uploads SET status='processing', updated_at=now() WHERE id=%s",
                (upload_id,),
            )
            db.commit()
            # Check the entire CSV structure before committing any employee rows.
            total = sum(1 for _ in records(content))
            if not total:
                raise InvalidFile("CSV contains no data rows.")
            db.execute(
                "UPDATE uploads SET total=%s, updated_at=now() WHERE id=%s",
                (total, upload_id),
            )
            db.commit()
            for batch in batched(records(content), BATCH_SIZE):
                with db.transaction():
                    save_batch(db, upload_id, batch)
            db.execute(
                "UPDATE uploads SET status='completed', updated_at=now() WHERE id=%s",
                (upload_id,),
            )
        return
    except InvalidFile as exc:
        message = str(exc)
    except Exception:
        logger.exception("Import failed for %s", upload_id)
        message = "Processing failed. Retry the upload."
    with connect() as db:
        db.execute(
            "UPDATE uploads SET status='failed', message=%s, updated_at=now() WHERE id=%s",
            (message, upload_id),
        )
