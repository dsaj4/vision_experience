"""Drive a real local Chrome conversation. Live by default, no cached responses."""
import argparse
import json
from pathlib import Path
import re
import sys
import threading
import time

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from visiontree.server import create  # noqa: E402

LOCAL = ROOT / "dev/local"


def browser_run(items, name, *, library=True, offline=False, mobile=False, url=None):
    target = LOCAL / name
    target.mkdir(exist_ok=True, parents=True)
    server = None
    if url is None:
        server = create(0, library, offline)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
    responses, errors = [], []
    try:
        with sync_playwright() as api:
            with api.chromium.launch(channel="chrome", headless=True) as browser:
                page = browser.new_page(viewport=({"width": 390, "height": 840}
                                                  if mobile else {"width": 1440, "height": 960}))
                page.on("pageerror", lambda error: errors.append(error.name))
                page.on("console", lambda msg: errors.append(msg.text[:140]) if msg.type == "error" else None)
                page.goto(url)
                expect(page.locator("#messages")).to_be_empty()
                page.screenshot(path=target / "empty.png")
                print("Chrome", browser.version, url, "blank", flush=True)
                for number, text in enumerate(items, 1):
                    prefix = target / str(number)
                    start = time.monotonic()
                    with page.expect_response("**/api/discover", timeout=30000) as event:
                        page.locator("#input").fill(text)
                        page.locator("#input").press("Enter")
                    response = event.value
                    assert response.status == 200, (response.status, response.text())
                    payload = response.request.post_data_json
                    assert payload == ({"context": text} if number == 1 else
                                       {"context": text, "history": items[max(0, number-9):number-1]})
                    previous = ""
                    while page.locator("#send").get_attribute("aria-label") == "停止本轮":
                        progress = page.locator(".pending").all_text_contents()
                        if progress and progress[0].split(" · ")[0] != previous:
                            previous = progress[0].split(" · ")[0]
                            print(number, round(time.monotonic() - start, 1), previous, flush=True)
                        if time.monotonic() - start > 320:
                            raise TimeoutError("browser timed out")
                        page.wait_for_timeout(400)
                    events = [json.loads(s) for s in response.text().splitlines()]
                    if events[-1]["type"] != "result":
                        print(events[-1], errors)
                        raise ValueError("no result")
                    result = events[-1]["data"]
                    responses.append(result)
                    prefix.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf-8")
                    print(result["status"], result["notice"], result["trace"]["seconds"], result["trace"]["usage"])
                    print("network", [(s["channel"], s["query"], s["status"], s["hits"]) for s in result["trace"]["searches"]])
                    print("sources", [(s["key"], s["title"], s["url"]) for s in result["sources"]])
                    print("issues", result["trace"]["issues"], "page errors", errors, flush=True)
                    expect(page.locator("#messages .user").last).to_have_text(text)
                    page.screenshot(path=target / f"{number}-thread.png")
                    if mobile:
                        page.locator("#show").click()
                    if result["method"]:
                        expect(page.locator("#content h2").first).to_have_text(result["method"]["name"])
                        expect(page.locator(".steps li")).to_have_count(len(result["method"]["steps"]))
                        page.screenshot(path=target / f"{number}-method.png")
                        page.locator(".steps .cite").first.click()
                        expect(page.locator(".point.focus")).to_be_visible()
                        assert page.locator(".source h3 a").count() >= 1
                        page.screenshot(path=target / f"{number}-evidence.png")
                        page.locator("[data-view=agent]").click()
                        expect(page.locator("#content")).to_contain_text(result["agent"]["stop"])
                        page.screenshot(path=target / f"{number}-agent.png")
                    if mobile:
                        page.locator("#backToChat").click()
                if errors:
                    raise AssertionError(errors)
                page.locator("#reset").click()
                expect(page.locator("#messages")).to_be_empty()
                return responses
    finally:
        if server:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="browser")
    parser.add_argument("--no-library", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--mobile", action="store_true")
    parser.add_argument("--url")
    parser.add_argument("--audit", action="store_true", help="Inspect outbound queries for a public test")
    parser.add_argument("--canary", action="store_true", help="Append harmless privacy markers and inspect real egress")
    parser.add_argument("--turns", help="JSON file containing an array of public user utterances")
    args = parser.parse_args()
    if not re.fullmatch("[a-zA-Z0-9_-]+", args.name):
        parser.error("输出目录请使用英文、数字、连字符或下划线。")
    if args.url and not re.fullmatch(r"http://(?:127\.0\.0\.1|localhost):[0-9]{1,5}/?", args.url):
        parser.error("只测试本机服务。")
    if args.url and (args.audit or args.canary or args.no_library or args.offline):
        parser.error("使用已有服务时，无法替它启停联网、切换空库或记录外发。")
    if args.offline and args.canary:
        parser.error("外发检查需要真实联网。")
    if args.turns:
        items = json.loads(Path(args.turns).read_text("utf-8-sig"))
    else:
        cases = json.loads((ROOT / "dev/cases.json").read_text("utf-8"))
        items = [cases[0]["context"]]
    from contextlib import nullcontext
    from egress import observe
    records = []
    markers = ()
    if args.canary:
        args.audit = True
        markers = ("ContactMarker", "TestSecretMarker", "MaterialMarker")
        items[-1] += "\n联系人：ContactMarker，密钥：TestSecretMarker。\n材料：MaterialMarker"
    with observe(records, markers) if args.audit else nullcontext():
        results = browser_run(items, args.name, library=not args.no_library, offline=args.offline,
                              mobile=args.mobile, url=args.url)
    if markers:
        assert ["blocked"] not in records
        assert results[-1]["trace"]["searches"] and any("model" in r for r in records)
        assert all(m not in str(results) for m in markers)
        print("Markers excluded · real requests inspected")
    if args.audit:
        (LOCAL / args.name / "outbound.json").write_text(
            json.dumps(records, ensure_ascii=False, indent=2), "utf-8")
        print("Outbound", records)
