import csv
import io
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.importer import ROOT, connect, initialize
from backend.main import app
from backend.validation import FIELDS

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"), reason="Requires PostgreSQL"
)
HEADER = ",".join(FIELDS) + "\n"
ROW = "Ana,Lee,29-02-2000,F,0123456789,,Ops,Lead,01-01-2020\n"


@pytest.fixture
def client(isolated_schema):
    with TestClient(app) as api:
        yield api


def submit(client, content):
    response = client.post("/api/uploads", files={"file": ("batch.csv", content)})
    assert response.status_code == 202
    url = "/api/uploads/" + response.json()["id"]
    return url, client.get(url).json()


def test_department_filter(client):
    names = client.get("/api/departments").json()
    assert names == sorted(set(names))
    assert "Accounts" in names
    query = {"department": "Accounts", "size": 1}
    result = client.get("/api/employees", params=query).json()
    assert result["items"][0]["department"] == "Accounts"
    query["q"] = "no-matching-employee"
    assert client.get("/api/employees", params=query).json()["total"] == 0


def test_fixtures(client):
    assert client.get("/health").json()["ready"]
    initialize()
    assert client.get("/api/employees").json()["total"] == 50
    url, first = submit(client, (ROOT / "data/upload-1.csv").read_bytes())
    assert first["status"] == "completed"
    assert (
        first["total"],
        first["processed"],
        first["accepted"],
        first["inserted"],
        first["duplicate"],
        first["rejected"],
    ) == (500, 500, 492, 483, 9, 8)
    report = client.get(url + "/errors.csv")
    errors = list(csv.DictReader(io.StringIO(report.text)))
    assert [int(row["input_row_number"]) for row in errors] == [
        101,
        116,
        215,
        295,
        353,
        369,
        426,
        499,
    ]
    assert "mobile" in errors[0]["errors"]
    corrected = (ROOT / "data/upload-2-corrected.csv").read_bytes()
    _, second = submit(client, corrected)
    assert (second["inserted"], second["duplicate"], second["rejected"]) == (8, 488, 0)
    assert submit(client, corrected)[1]["inserted"] == 0
    assert client.get("/api/employees?size=2&page=2").json()["total"] == 541


def test_first_valid_wins_across_batches(client):
    bad = ROW.replace("Ana", "=1").replace(",F,", ",X,")
    url, result = submit(
        client,
        (
            HEADER
            + bad
            + ROW * 499
            + ROW.replace("Ana", " ANA ").replace("Ops", "Other")
        ).encode(),
    )
    assert (result["inserted"], result["duplicate"], result["rejected"]) == (1, 499, 1)
    assert "'=1" in client.get(url + "/errors.csv").text
    items = client.get("/api/employees", params={"q": "ana lee"}).json()["items"]
    assert len(items) == 1 and items[0]["department"] == "Ops"
    assert client.get("/api/employees?size=101").status_code == 422


def test_concurrent_duplicates(client):
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(lambda _: submit(client, (HEADER + ROW).encode())[1], range(2))
        )
    assert sorted(result["inserted"] for result in results) == [0, 1]


def test_invalid_uploads(client):
    for content in [
        b"",
        HEADER.encode(),
        (HEADER + ROW + '"broken').encode(),
        b"wrong,header",
    ]:
        url, result = submit(client, content)
        assert result["status"] == "failed" and result["message"]
        assert client.get(url + "/errors.csv").status_code == 409
    assert client.get("/api/employees").json()["total"] == 50
    assert client.get(f"/api/uploads/{uuid4()}").status_code == 404
    assert (
        client.post("/api/uploads", files={"file": ("a.exe", b"x")}).status_code == 400
    )


def test_restart_marks_interrupted_jobs_failed(client):
    job = uuid4()
    with connect() as db:
        db.execute(
            "INSERT INTO uploads(id,filename) VALUES(%s,'interrupted.csv')", (job,)
        )
    initialize()
    assert client.get(f"/api/uploads/{job}").json()["status"] == "failed"


def test_upload_limit(client, monkeypatch):
    monkeypatch.setattr("backend.main.MAX_BYTES", 10)
    assert (
        client.post(
            "/api/uploads", files={"file": ("large.csv", b"x" * 11)}
        ).status_code
        == 413
    )
