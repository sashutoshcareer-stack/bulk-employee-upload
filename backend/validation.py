import csv
import hashlib
import io
import json
import re
from datetime import datetime

FIELDS = [
    "first_name",
    "last_name",
    "dob",
    "gender",
    "mobile",
    "email",
    "department",
    "designation",
    "date_of_joining",
]
MAX_ROWS = 50_000
MAX_BYTES = 16 * 1024 * 1024


class InvalidFile(ValueError):
    pass


def records(content: bytes):
    with io.TextIOWrapper(
        io.BytesIO(content), encoding="utf-8-sig", newline=""
    ) as stream:
        reader = csv.reader(stream, strict=True)
        try:
            if next(reader, None) != FIELDS:
                raise InvalidFile("Missing or incorrect CSV header.")
            start = reader.line_num + 1
            for index, row in enumerate(reader, 1):
                if index > MAX_ROWS:
                    raise InvalidFile("Maximum 50,000 data rows.")
                if "\x00" in "".join(row) or len(row) > 32 or sum(map(len, row)) > 8192:
                    raise InvalidFile(f"Invalid or oversized record at line {start}.")
                yield start, row
                start = reader.line_num + 1
        except UnicodeDecodeError as exc:
            raise InvalidFile("Use UTF-8 encoding.") from exc
        except csv.Error as exc:
            raise InvalidFile(f"Malformed CSV near line {reader.line_num}.") from exc


def validate(row: list[str]) -> tuple[dict[str, str], list[str]]:
    if len(row) != len(FIELDS):
        return {}, ["Expected 9 columns"]
    employee = dict(zip(FIELDS, (value.strip() for value in row), strict=True))
    errors = []
    for field, value in employee.items():
        if not value and field != "email":
            errors.append(f"{field} is required")
        elif field in ("dob", "date_of_joining"):
            try:
                if not re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", value):
                    raise ValueError
                datetime.strptime(value, "%d-%m-%Y")
            except ValueError:
                errors.append(f"{field} must be a valid DD-MM-YYYY date")
        elif field == "gender" and value not in ("F", "M"):
            errors.append("gender must be F or M")
        elif field == "mobile" and not re.fullmatch("[0-9]{10}", value):
            errors.append("mobile must contain 10 ASCII digits")
    if not errors:
        identity = [
            employee[key].casefold()
            for key in ("first_name", "last_name", "dob", "mobile")
        ]
        employee["identity_key"] = hashlib.sha256(
            json.dumps(identity).encode()
        ).hexdigest()
    return employee, errors


def safe_cell(value: str) -> str:
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(
        ("\t", "\r", "\n")
    ):
        return "'" + value
    return value
