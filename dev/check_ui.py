"""Offline UI regression. The service and catalog are real. No search or model is enabled."""
import json
from pathlib import Path
import sys
import threading

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from visiontree.server import create  # noqa: E402


def check():
    cases = {row["id"]: row["context"] for row in json.loads((ROOT / "dev/cases.json").read_text("utf-8"))}
    with create(0, offline=True) as server, sync_playwright() as api:
        origin = f"http://127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with api.chromium.launch(channel="chrome", headless=True) as browser:
                errors, sent, outside = [], [], []
                page = browser.new_page(viewport={"width": 1400, "height": 900})
                page.on("pageerror", lambda e: errors.append(e.name))
                page.on("request", lambda r: outside.append(r.url) if not r.url.startswith(origin + "/") else None)
                # Keep the user's clipboard untouched and inspect only what the copy button passes to it.
                page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {value: {
                  writeText: async text => { window.testCopy = text }
                }})""")
                page.goto(origin)
                expect(page.locator("#messages")).to_be_empty()
                expect(page.locator("#mode")).to_have_text("仅本地匹配")
                expect(page.locator("#copyView")).to_be_disabled()
                page.locator("#settings").click()
                expect(page.locator("#privacy")).to_be_visible()
                page.keyboard.press("Escape")

                def submit(text, *, extra=False):
                    page.locator("#input").fill(text)
                    with page.expect_response("**/api/discover") as event:
                        page.locator("#input").press("Enter")
                    response = event.value
                    assert response.status == 200
                    payload = {"context": text}
                    if sent:
                        payload["history"] = sent[-8:]
                    if extra:
                        payload["include_supplements"] = True
                    assert response.request.post_data_json == payload
                    sent.append(text)
                    result = json.loads(response.text().splitlines()[-1])["data"]
                    expect(page.locator("#send")).to_have_attribute("aria-label", "发送")
                    expect(page.locator(".message.user").last).to_have_text(text)
                    assert result["trace"]["mode"] == "offline"
                    assert not result["trace"]["searches"]
                    return result

                def reset():
                    page.locator("#reset").click()
                    sent.clear()
                    expect(page.locator("#messages")).to_be_empty()
                    expect(page.locator("#supplement")).not_to_be_checked()
                    expect(page.locator("#input")).to_be_empty()

                first = submit(cases["website-scope"])
                assert first["method"]["primary"] == "W2"
                assert submit(cases["website-consent"])["method"]["primary"] == "W3"
                page.locator("#messages .match").first.click()
                expect(page.locator("#content h2").first).to_have_text(first["method"]["name"])
                page.locator(".steps .cite").first.click()
                expect(page.locator(".point.focus")).to_be_visible()
                expect(page.locator(".source h3 a").first).to_have_attribute("rel", "noopener noreferrer")
                page.locator("[data-view=agent]").click()
                page.locator("#copyView").click()
                expect(page.locator("#toast")).to_have_text("已复制")
                copied = json.loads(page.evaluate("window.testCopy"))
                assert copied["agent"]["references"] == first["agent"]["references"]
                assert set(copied["agent"]["references"]) == {p["ref"] for p in copied["evidence"]}
                assert copied["agent"]["stop"] and copied["sources"] and "diagram" not in copied
                assert "trace" not in copied
                reset()

                page.locator("#supplement").check()
                partial = submit(cases["slides-partial"], extra=True)
                assert not partial["method"] and partial["supplement"]["id"] == "S7"
                expect(page.locator("#content")).to_contain_text("局部补充")
                reset()
                malicious = "<img src=x onerror='window.bad=true'>"
                assert submit("我要整理一组资料 " + malicious)["status"] == "model_unavailable"
                assert not page.locator("#messages img").count()
                reset()
                assert submit(cases["missing-goal"])["status"] == "needs_context"
                reset()

                # Hold just one browser request to make stopping deterministic. No synthetic answer.
                held = []
                page.route("**/api/discover", lambda route: held.append(route))
                page.locator("#input").fill(cases["website-scope"])
                page.locator("#send").click()
                expect(page.locator("#send")).to_have_attribute("aria-label", "停止本轮")
                page.locator("#send").click()
                expect(page.locator("#messages")).to_contain_text("已停止本轮")
                for route in held:
                    route.abort()
                page.unroute("**/api/discover")
                page.get_by_role("button", name="重新填入").click()
                expect(page.locator("#input")).to_have_value(cases["website-scope"])
                page.set_viewport_size({"width": 390, "height": 840})
                result = submit(cases["slides-conflict"])
                assert result["method"]["primary"] == "S2"
                page.locator("#show").click()
                expect(page.locator("#content h2").first).to_have_text(result["method"]["name"])
                for view in ("method", "agent", "sources"):
                    page.locator(f"[data-view={view}]").click()
                    assert page.locator("#reading").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
                page.locator("#backToChat").click()
                reset()
                assert not errors, errors
                assert not outside, "offline UI requested an external resource"
                print(f"Chrome {browser.version} · 本机离线双栏、授权变更、引用、交接、停止、新对话和窄屏通过")
        finally:
            server.shutdown()
            thread.join(timeout=3)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    check()
