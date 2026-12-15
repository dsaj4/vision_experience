"""Exercise the standalone demo in an offline Chrome context. No model or network."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from handoff.release import ARCHIVE  # noqa: E402


def verify_output(payload, *, model=False):
    sources = {s["key"] for s in payload["sources"]}
    evidence = {s["ref"]: s for s in payload["evidence"]}
    job = payload["collaboration"]
    assert payload["primary"] in sources
    assert {p["source"] for p in evidence.values()} == sources
    assert set(job["references"]) == set(evidence) == {
        ref for s in payload["method"]["steps"] for ref in s["refs"]}
    assert all(s["title"] and s["url"].startswith("https://") for s in payload["sources"])
    assert all(p["claim"] and p["where"] for p in evidence.values())
    assert all(job[k] and job[k] in job["instruction"] for k in ("check", "stop", "action", "decision"))
    assert job["firstOutput"]["fields"] and job["firstOutput"]["name"]
    assert all(s["owner"] and s["action"] for s in payload["execution"])
    graph = payload["modeling"]
    if not model:
        assert graph is None
        return
    nodes = {n["id"] for n in graph["nodes"]}
    assert graph["edges"] and len(nodes) == len(graph["nodes"])
    for edge in graph["edges"]:
        assert edge["from"] in nodes and edge["to"] in nodes
        if "refs" in edge:
            assert edge["label"] == "应用顺序" and set(edge["refs"]) <= evidence.keys()
        else:
            assert edge["where"] and edge["find"]


def check(browser, root):
    issues = []
    page = browser.new_page(offline=True, viewport={"width": 1300, "height": 800})
    page.set_default_timeout(4000)
    page.on("pageerror", lambda e: issues.append(str(e)))
    page.on("request", lambda r: issues.append(r.url) if r.url.startswith(("http:", "https:")) else None)
    # Observe the argument to writeText without touching the real system clipboard.
    page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {value:{
        writeText: async value => { window.clip = value }
    }})""")
    start = (root / "继续协作.html").as_uri()
    page.goto(start)
    find = page.locator

    def show(panel):
        find(f'[data-panel="{panel}"]').click()
        expect(find(f"#{panel}View")).to_be_visible()

    def copied(label):
        page.evaluate("window.clip = ''")
        page.get_by_role("button", name=label, exact=True).click()
        return page.evaluate("window.clip")

    def download():
        with page.expect_download() as event:
            page.get_by_role("button", name="下载交付包").click()
        file = event.value
        saved = json.loads(file.path().read_text("utf-8"))
        assert file.suggested_filename == f"VisionTree-{saved['turnId']}.json"
        return saved

    records = json.loads((root / "handoff/replays.json").read_text("utf-8"))
    labels = json.loads((root / "handoff/demo-notes.json").read_text("utf-8"))
    assert page.url.endswith("#demo-paper-start")
    assert find("#input").is_hidden()
    find("#openCases").click()
    expect(find("#cases button")).to_have_count(len(records))
    page.keyboard.press("Escape")
    turns = ready = 0
    for name in labels:
        find("#selectCase").click()
        find("#cases button").filter(has_text=labels[name]["label"]).click()
        run = records[name]
        for i, t in enumerate(run["turns"], 1):
            if i > 1:
                find("#play").click()
            turns += 1
            expect(find("#messages .user").last).to_have_text(t["input"])
            expect(find("#messages .user")).to_have_count(i)
            show("method")
            if t.get("steps"):
                expect(find("#methodTitle")).to_have_text(t["name"])
                find("#steps .cite").last.click()
                expect(find("#origins .target")).to_contain_text(t["steps"][-1]["quote"])
            show("work")
            expect(find("#workView .trace").first).to_contain_text(f"{t['trace']['seconds']:g} 秒")
            if t["trace"]["searches"]:
                expect(find("#workView .queries p")).to_have_count(len(t["trace"]["searches"]))
            show("handoff")
            if not t.get("primary") or any(s["recheck"] != "matched" for s in t.get("sources", [])):
                assert not find("#handoffView button.filled").count()
                assert not find("#handoffView pre").count() and find("#copyMethod").is_hidden()
                continue
            ready += 1
            raw = json.loads(copied("复制 JSON"))
            verify_output(raw)
            assert raw["recorded"]["revision"] == run["version"]
            assert raw["primary"] == t["primary"] and raw["turnId"] == f"{name}-{i}"
            assert raw["task"]["userTurns"] == [p["input"] for p in run["turns"][:i]]
            job = raw["collaboration"]
            assert copied("复制协作指令") == job["instruction"]
            assert copied("复制表头").split("\t") == job["firstOutput"]["fields"]
            if name == "new-domain":
                assert "法定全名" not in job["instruction"] and "秒级" not in job["instruction"]
            if name == "web-rounds" and i == 3:
                assert "只保留本地操作" in job["stop"]
            if name == "paper-start":
                assert raw == download()
            find("#toggleRelations").click()
            full = json.loads(copied("复制 JSON"))
            verify_output(full, model=True)
            find("#handoffView .trace summary").click()
            expect(find("#handoffView pre")).to_be_visible()
            assert json.loads(find("#handoffView pre").inner_text()) == full
            if name in ("new-domain", "web-rounds"):
                assert full == download()
            find("#toggleRelations").click()
            assert json.loads(copied("复制 JSON")) == raw
        if len(run["turns"]) > 1:
            find("#messages .toolrow").first.get_by_text("交付内容").click()
            assert json.loads(copied("复制 JSON"))["turnId"] == name+"-1"
            find("#reset").click()
            expect(find("#messages .user")).to_have_count(1)
    assert turns == 19 and ready == 15
    print("实测回放", len(records), "组", turns, "轮，", ready, "份可交付，", turns-ready, "轮暂停")

    # All previous scripts, including manually allowed supplements and per-stage paper references.
    classic = 0
    for key in ("W", "S", "P"):
        find(f'[data-task="{key}"]').click()
        size = find("#cases button").count()
        for _ in range(size):
            show("method")
            expect(find("#sourceLink")).to_be_visible()
            expect(find("#methodTitle")).not_to_be_empty()
            show("work")
            assert find("#workView .schedule li").count() >= 4
            show("handoff")
            package = json.loads(copied("复制 JSON"))
            verify_output(package)
            assert "recorded" not in package and "userTurns" not in package["task"]
            find("#next").click()
            classic += 1
    assert classic == 25
    show("method")
    find("#routeLink").click()
    expect(find("#full")).to_be_visible()
    page.keyboard.press("Escape")
    find("#input").fill(records["paper-start"]["turns"][0]["input"])
    find("#input").press("Enter")
    expect(find("#empty")).to_be_visible()
    show("handoff")
    assert not find("#handoffView pre").count()
    find("#input").fill("已写草稿里有重复段落")
    find("#input").press("Enter")
    page.get_by_role("button", name="这次也考虑局部修订").click()
    assert json.loads(copied("复制 JSON"))["method"]["scope"] == "supplement"
    find("#input").fill("帮我核对结论，画一张关系图")
    find("#input").press("Enter")
    verify_output(json.loads(copied("复制 JSON")), model=True)
    find("#reset").click()

    page.emulate_media(color_scheme="dark")
    page.goto(start + "#demo-new-domain")
    for width in (320, 390, 768, 805, 1024, 1600):
        page.set_viewport_size({"width": width, "height": 760})
        if width <= 800:
            find("#mobileMatch").click()
        for key in ("method", "work", "handoff"):
            show(key)
            assert find("#reading").evaluate("e => e.scrollWidth <= e.clientWidth+1"), (key, width)
            assert find("#result .bar").evaluate("e => e.scrollWidth <= e.clientWidth+1"), (key, width)
        if width <= 800:
            find("#back").click()
        for selector in ("#chat .bar", "#compose", "#log"):
            assert find(selector).evaluate("e => e.scrollWidth <= e.clientWidth+1"), (selector, width)
    assert not issues, issues
    print("原模拟情境", classic, "组，离线输入、局部修订、显式绘图、深色和窄屏正常，未见外部请求")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="visiontree-demo-") as d, sync_playwright() as api:
        root = Path(d)
        with ZipFile(ROOT / ARCHIVE) as package:
            for path in ("继续协作.html", "handoff/replays.json", "handoff/demo-notes.json"):
                package.extract(path, root)
        with api.chromium.launch(channel="chrome", headless=True) as browser:
            print("Chrome", browser.version, ARCHIVE)
            check(browser, root)
