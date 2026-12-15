"""Run public conversations through the actual browser. Never send IDs, labels or expectations."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys

from browser import LOCAL, ROOT, browser_run
from recheck import recheck


def load_cases(path):
    values = json.loads(path.read_text("utf-8-sig"))
    if isinstance(values, list):
        return {row["id"]: [row["context"]] for row in values}
    if not isinstance(values, dict) or not all(
            isinstance(turns, list) and turns and all(isinstance(t, str) for t in turns)
            for turns in values.values()):
        raise ValueError("请提供 {id: [用户原话, 下一轮原话]}。")
    return values


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="new directory under dev/local/")
    parser.add_argument("--input", type=Path, default=Path(__file__).with_name("cases.json"))
    parser.add_argument("--only", nargs="+", help="case IDs to run")
    parser.add_argument("--jobs", type=int, choices=(1, 2), default=1)
    parser.add_argument("--no-library", action="store_true")
    parser.add_argument("--recheck", action="store_true", help="download selected URLs again")
    args = parser.parse_args()
    items = load_cases(args.input)
    names = args.only or list(items)
    if any(not re.fullmatch("[a-zA-Z0-9_-]+", key) for key in [args.name, *names]):
        parser.error("目录和案例名称请使用英文、数字、连字符或下划线。")
    if any(key not in items for key in names):
        parser.error("未知案例")
    directory = LOCAL / args.name
    directory.mkdir(exist_ok=False, parents=True)
    version = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True))
    manifest = {"version": version, "dirty": dirty, "mode": "live", "browser": "chrome", "library": not args.no_library}
    (directory / "run.json").write_text(json.dumps(manifest, indent=2), "utf-8")
    print(manifest, flush=True)

    def run(key):
        results = browser_run(items[key], f"{args.name}/{key}", library=not args.no_library)
        summary = []
        for i, r in enumerate(results, 1):
            record = {"id": key, "turn": i, "status": r["status"], "seconds": r["trace"]["seconds"],
                      "title": (r["method"] or {}).get("name", r["notice"]),
                      "primary": (r["method"] or {}).get("primary"),
                      "selected": [s["url"] for s in r["sources"] if s["used"]]}
            if args.recheck:
                record["recheck"] = recheck(r)
            summary.append(record)
            print("RESULT", json.dumps(record, ensure_ascii=False), flush=True)
        return summary

    records, failed = [], []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        tasks = [(key, pool.submit(run, key)) for key in names]
        for key, task in tasks:
            try:
                records.extend(task.result())
            except Exception as exc:
                failed.append(key)
                print("ERROR", key, type(exc).__name__, str(exc)[:200], flush=True)
            (directory / "summary.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), "utf-8")
    if failed:
        raise SystemExit("浏览器执行失败 " + ", ".join(failed))


if __name__ == "__main__":
    main()
