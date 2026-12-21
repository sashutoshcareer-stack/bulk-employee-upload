"""Optional browser run. See README for the Playwright setup."""

import csv
import os
import socket
import threading
import time

import pytest
import uvicorn
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import expect, sync_playwright

from backend.importer import ROOT
from backend.main import app
from backend.validation import FIELDS


@pytest.fixture
def preview(isolated_schema):
    app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, access_log=False))
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [listener]}, daemon=True
        )
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            app.routes.pop()


def check_directory(page):
    expect(page.locator("#count")).to_have_text("50")
    page.click("#next")
    expect(page.locator("#page")).to_contain_text("13–24")
    page.click("#prev")
    expect(page.locator("#page")).to_contain_text("1–12")
    page.select_option("#department", "Accounts")
    expect(page.locator("tbody .badge").first).to_have_text("Accounts")
    page.click("#grid")
    page.locator(".card").first.click()
    expect(page.locator("dialog")).to_contain_text("Birth date")
    page.keyboard.press("Escape")
    page.fill("#search", "no-match-9999999")
    page.click("#reset")
    expect(page.locator("#count")).to_have_text("50")
    page.click("#list")
    page.locator(".person").first.click()
    expect(page.locator("dialog")).to_contain_text("Mobile")
    page.click("#close")
    page.click("#guide")
    expect(page.locator("dialog")).to_contain_text("DD-MM-YYYY")
    page.keyboard.press("Escape")
    with page.expect_download() as download:
        page.click(".template")
    assert download.value.path().read_text().strip().split(",") == FIELDS


def check_selection(page):
    page.click("#theme")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.set_input_files(
        "#file", {"name": "empty.csv", "mimeType": "text/csv", "buffer": b""}
    )
    expect(page.locator("#status")).to_contain_text("empty")
    expect(page.locator("#submit")).to_be_hidden()
    page.evaluate("""() => {
      const transfer = new DataTransfer();
      transfer.items.add(new File(["bad"], "bad.txt"));
      document.querySelector("#drop").dispatchEvent(new DragEvent("drop", {dataTransfer:transfer}));
    }""")
    expect(page.locator("#status")).to_contain_text(".csv extension")
    with page.expect_file_chooser() as chooser:
        page.click("#choose")
    chooser.value.set_files(
        {"name": "a" * 160 + ".csv", "mimeType": "text/csv", "buffer": b"invalid"}
    )
    for width in [320, 375, 768, 1024, 1366]:
        page.set_viewport_size({"width": width, "height": 820})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        expect(page.locator("#submit")).to_be_visible()
    with page.expect_file_chooser() as chooser:
        page.click("#choose")
    chooser.value.set_files(ROOT / "data/upload-1.csv")
    expect(page.locator("#status")).to_contain_text("KiB")
    page.click("#remove")
    expect(page.locator("#submit")).to_be_hidden()
    page.set_input_files(
        "#file", {"name": "bad.csv", "mimeType": "text/csv", "buffer": b"bad,header"}
    )
    page.click("#submit")
    expect(page.locator("#status")).to_contain_text(
        "incorrect CSV header", timeout=15000
    )
    page.click("#theme")


def check_import(page, filename, added, total, rejected_lines):
    page.set_input_files("#file", ROOT / "data" / filename)
    expect(page.locator("#import-title")).to_have_text(filename)
    page.click("#submit")
    expect(page.locator("#import-title")).to_have_text("Import complete", timeout=20000)
    assert page.inner_text("#status").startswith(f"{added} added")
    expect(page.locator("#count")).to_have_text(str(total))
    with page.expect_download() as report:
        page.click("#report")
    with report.value.path().open(encoding="utf-8", newline="") as stream:
        assert [
            int(row["input_row_number"]) for row in csv.DictReader(stream)
        ] == rejected_lines


def test_directory_and_import(preview):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("BROWSER_CHANNEL"))
        page = browser.new_page(color_scheme="light")
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(preview)
        check_directory(page)
        check_selection(page)
        check_import(
            page, "upload-1.csv", 483, 533, [101, 116, 215, 295, 353, 369, 426, 499]
        )
        page.set_viewport_size({"width": 375, "height": 810})
        check_import(page, "upload-2-corrected.csv", 8, 541, [])
        check_import(page, "upload-2-corrected.csv", 0, 541, [])
        assert not errors
        browser.close()


def test_hosted_demo():
    url = os.getenv("PEOPLEOPS_DEMO_URL")
    if not url:
        pytest.skip("Set PEOPLEOPS_DEMO_URL to check the browser-only preview")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("BROWSER_CHANNEL"))
        page = browser.new_page(color_scheme="light")
        errors, writes = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request",
            lambda req: writes.append(req.url) if req.method != "GET" else None,
        )
        page.goto(url)
        check_directory(page)
        check_selection(page)
        check_import(
            page, "upload-1.csv", 483, 533, [101, 116, 215, 295, 353, 369, 426, 499]
        )
        page.set_viewport_size({"width": 375, "height": 810})
        check_import(page, "upload-2-corrected.csv", 8, 541, [])
        check_import(page, "upload-2-corrected.csv", 0, 541, [])
        page.reload()
        expect(page.locator("#count")).to_have_text("541")
        page.on("dialog", lambda dialog: dialog.accept())
        page.click("#reset-demo")
        expect(page.locator("#count")).to_have_text("50")
        assert not errors and not writes
        browser.close()
