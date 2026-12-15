"""Offline developer checks for VisionTree. --probe-public sends only P2's fixed topics."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
CASES = Path(__file__).with_name("cases.json")


def run(*args, data=None, allowed=(0,)):
    result = subprocess.run(
        args, cwd=ROOT, input=data or "", capture_output=True, encoding="utf-8",
        env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"},
        timeout=180,
    )
    if result.returncode not in allowed:
        raise SystemExit(f"{' '.join(args)}\n{result.stdout}{result.stderr}")
    return result


def verify():
    print(f"{ROOT}\nPython {sys.version.split()[0]} · Node {run('node', '-v').stdout.strip()}")
    for cmd in (
        (PY, "-m", "pip", "check"),
        ("node", "--check", "handoff/assist.js"),
        ("node", "--check", "handoff/demo.js"),
        ("node", "--check", "dataset-tools/demo-panels.js"),
        ("node", "--check", "visiontree/ui/app.js"),
        (PY, "-m", "unittest", "discover", "-s", "tests", "-q"),
        (PY, "dev/check_ui.py"),
        (PY, "dataset-tools/pack.py", "--check"),
        (PY, "dev/check_demo.py"),
        (PY, "sources/audit.py"),
    ):
        print("\n>", " ".join((Path(cmd[0]).name, *cmd[1:])), flush=True)
        result = run(*cmd)
        print((result.stdout + result.stderr).strip() or "OK")


def smoke(context):
    from playwright.sync_api import expect, sync_playwright

    errors = []
    with sync_playwright() as api:
        with api.chromium.launch(channel="chrome", headless=True) as browser:
            page = browser.new_page(offline=True, viewport={"width": 1380, "height": 900})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto((ROOT / "继续协作.html").as_uri())
            for task in ("W", "S", "P"):
                tab = page.locator(f'button[data-task="{task}"]')
                tab.click()
                expect(tab).to_have_attribute("aria-pressed", "true")
                expect(page.locator("#sourceLink")).to_be_visible()
                expect(page.locator("#original")).not_to_be_empty()
                expect(page.locator("#methodTitle")).not_to_be_empty()
            before = page.locator("#messages .assistant").count()
            field = page.locator("#input")
            field.fill(context)
            field.press("Enter")
            expect(page.locator("#messages .user").last).to_have_text(context)
            expect(page.locator("#messages .assistant")).to_have_count(before + 1)
            reply = page.locator("#messages .assistant").last
            expect(reply).not_to_be_empty()
            if errors:
                raise SystemExit("\n".join(errors))
            print(f"\nChrome {browser.version} · 离线打开 W / S / P 并发送用户输入成功")
            print("论文原句的页面回复（仅观察）", reply.inner_text()[:120])


def replay(rows):
    print("\n旧入口的行为记录 · 仅供对照，不判定新产品是否通过")
    for row in rows:
        payload = {"context": row["context"]}
        if row["legacy_task"]:
            payload["task_id"] = row["legacy_task"]
        result = run("node", "handoff/assist.js", "--stdin",
                     data=json.dumps(payload, ensure_ascii=False),
                     allowed=(0,) if "task_id" in payload else (0, 1))
        if result.returncode:
            print(row["id"], result.stderr.strip())
            continue
        response = json.loads(result.stdout)
        print(row["id"], response["status"],
              response.get("method", {}).get("id", ""), response.get("question", ""))
        if row["id"] == "paper-start":
            plan = run(PY, "handoff/discover.py", "-", data=result.stdout, allowed=(0, 2))
            detail = plan.stderr.strip().splitlines()[-1] if plan.returncode else "已生成计划"
            print(f"  ↳ discover.py - (离线) exit={plan.returncode}  {detail}")


def probe_public():
    print("\n联网探测旧版 P2 固定公开主题，仅检查通道，不验证新情境或调用模型。")
    result = run(PY, "handoff/discover.py", "P2", "--live", allowed=(0, 1))
    if not result.stdout:
        raise SystemExit(result.stderr)
    for item in json.loads(result.stdout)["results"]:
        print(item["channel"], item["status"], len(item["candidates"]),
              item.get("error", ""), item.get("fallback_from", ""), item.get("fallback_reason", ""))
    if result.returncode:
        raise SystemExit("公开检索通道本次均失败。离线检查结果见上文。")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--replay-only", action="store_true", help="仅回放开发案例，离线")
    group.add_argument("--probe-public", action="store_true", help="额外探测旧版 P2 公开检索接口")
    args = parser.parse_args()
    rows = json.loads(CASES.read_text(encoding="utf-8"))
    if not args.replay_only:
        verify()
        smoke(next(row["context"] for row in rows if row["id"] == "paper-start"))
    replay(rows)
    if args.probe_public:
        probe_public()
