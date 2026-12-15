"""Browser acceptance for the exact Pages artifact, under a project subpath."""
import csv
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import os
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
FILES = {"index.html", "style.css", "app.mjs", "solver.mjs", "worker.mjs"}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def download(page, view, duration, machine_count, jobs):
    with page.expect_download() as pending:
        page.locator("#csv").click()
    assert pending.value.suggested_filename == f"flow-shop-{view}.csv"
    data = pending.value.path().read_bytes()
    assert data.endswith(b"\r\n")
    rows = list(csv.DictReader(io.StringIO(data.decode("ascii"))))
    assert len(rows) == machine_count * jobs
    expected_order = []
    machine_free = [0] * machine_count
    for j in range(jobs):
        job = int(rows[j*machine_count]["job"])
        expected_order.append(job)
        job_free = 0
        for k in range(machine_count):
            row = {key: int(n) for key,n in rows[j*machine_count+k].items()}
            assert row["position"] == j + 1 and row["job"] == job and row["machine"] == k
            assert row["start"] == max(job_free, machine_free[k])
            assert row["finish"] == row["start"] + row["duration"]
            job_free = machine_free[k] = row["finish"]
    assert sorted(expected_order) == list(range(jobs))
    assert machine_free[-1] == duration
    return data


def exercise(page, *, width, height):
    expect(page.get_by_role("heading", name="One order. Less waiting.")).to_be_visible()
    expect(page.locator("#makespan")).to_have_text("168", timeout=10000)
    expect(page.locator("#nehScore")).to_have_text("172")
    expect(page.locator("#originalScore")).to_have_text("213")
    expect(page.locator("#certificate")).to_have_text("Lower bound: 135")
    expect(page.locator("#chart .operation")).to_have_count(40)
    expect(page.locator("#comparison")).to_contain_text("4,001 SA evaluations")
    expect(page.locator("#chart .end-label")).to_have_text("Finish 168")
    if os.getenv("SCREENSHOT_DIR"):
        page.screenshot(path=Path(os.environ["SCREENSHOT_DIR"]) / f"flowshop-{width}.png", full_page=True)
    first = page.locator("#order button").first
    first.focus()
    first.press("Space")
    expect(first).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#chart .operation.selected")).to_have_count(4)
    expect(page.locator("#inspect")).to_contain_text("Plates")
    first.press("Enter")
    expect(page.locator("#chart .operation.selected")).to_have_count(0)
    page.locator("#chart .operation[data-job='2'][data-machine='0']").click()
    expect(page.locator("#inspect")).to_contain_text("starts at 0")
    chart = page.locator("#chart")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if width < 600:
        assert chart.locator("..").evaluate("""e => {
            e.scrollLeft = 150;
            return e.scrollWidth > e.clientWidth && e.scrollLeft > 0;
        }""")
    first_data = download(page, "result", 168, 4, 10)
    page.locator('[data-view="baseline"]').click()
    expect(page.locator("#chart .end-label")).to_have_text("Finish 172")
    expect(page.locator("#comparison")).to_contain_text("NEH")
    download(page, "baseline", 172, 4, 10)
    page.locator('[data-view="natural"]').click()
    expect(page.locator("#chart .end-label")).to_have_text("Finish 213")
    download(page, "natural", 213, 4, 10)
    page.locator("#operationDetails summary").click()
    expect(page.locator("#operationRows tr")).to_have_count(40)

    # Change/solve resets the table, never downloads stale results.
    page.locator("#seed").fill("8")
    expect(page.locator("#csv")).to_be_disabled()
    page.locator("#seed").fill("7")
    # Worker startup is asynchronous; click and immediately cancel in the same task.
    page.evaluate("""() => {
      document.querySelector('#setup').requestSubmit();
      document.querySelector('#cancel').click();
    }""")
    expect(page.locator("#status")).to_contain_text("Run canceled")
    expect(page.locator("#csv")).to_be_disabled()
    page.locator("#solve").click()
    expect(page.locator("#csv")).to_be_enabled()
    assert download(page, "result", 168, 4, 10) == first_data

    page.locator("#method").select_option("exact")
    expect(page.locator("#seed")).to_be_hidden()
    page.locator("#solve").click()
    expect(page.locator("#error")).to_contain_text("at most 8 jobs")
    expect(page.locator("#csv")).to_be_disabled()
    page.locator("#preset").select_option("bench")
    page.locator("#solve").click()
    expect(page.locator("#makespan")).to_have_text("38")
    expect(page.locator("#certificate")).to_have_text("Proved optimal")
    expect(page.locator("#comparison")).to_contain_text("120 evaluations")
    download(page, "result", 38, 3, 5)

    page.locator("#preset").select_option("custom")
    expect(page.locator("#grid")).to_be_visible()
    page.locator("#grid").fill("2 3\n4")
    page.locator("#solve").click()
    expect(page.locator("#error")).to_contain_text("Machine 2")
    page.locator("#grid").fill("2,3\n4 1")
    page.locator("#solve").click()
    expect(page.locator("#makespan")).to_have_text("7")
    expect(page.locator("#error")).to_be_hidden()
    expect(page.locator("#operationRows tr")).to_have_count(4)
    download(page, "result", 7, 2, 2)
    page.locator("#grid").fill("0 0\n0 0")
    page.locator("#method").select_option("neh")
    page.locator("#solve").click()
    expect(page.locator("#makespan")).to_have_text("0")
    expect(page.locator("#chart .operation path")).to_have_count(4)
    download(page, "result", 0, 2, 2)
    print(f"{width}x{height}: SA 168 / NEH 172 / original 213, exact 38 / 7, CSV, zero tasks and failure handling OK")


def smoke(browser, url, width, height):
    page = browser.new_page(viewport={"width": width,"height":height}, is_mobile=width<600, has_touch=width<600)
    page.set_default_timeout(10000)
    requests, errors = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "violates" in m.text else None)

    def transport(route):
        path = route.request.url
        name = path.removeprefix(url) or "index.html"
        requests.append(name)
        if not path.startswith(url) or name not in FILES:
            return route.abort()
        return route.continue_()
    page.route("**/*", transport)
    page.goto(url)
    exercise(page, width=width, height=height)
    assert set(requests) == FILES
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    assert (ROOT / "dist/index.html").is_file(), "Run node build-pages.mjs first."
    handler = partial(QuietHandler, directory=ROOT)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as p:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            for width,height in [(1240,920),(390,844),(320,690)]:
                smoke(browser, f"http://127.0.0.1:{server.server_port}/dist/", width, height)
        finally:
            browser.close()
            server.shutdown()
