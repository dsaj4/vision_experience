"""Write a small inspection log for public browser runs. Never export user turns or page bodies."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import sys
from urllib.parse import parse_qsl, quote, urlsplit, urlunsplit

LOCAL = Path(__file__).resolve().parent / "local"
ID = re.compile("[a-zA-Z0-9_-]{1,80}")
ROLE = {"method": "操作", "domain": "领域", "case": "案例", "collaboration": "协作"}
SENSITIVE = re.compile(
    r"(?i)(?:\b[\w.-]+@[\w.-]+\.\w+\b|\b(?:sk|ghp|xoxb)[-_][\w-]{6,}|"
    r"(?:key|token|bearer|secret|password|session|signature)\s*[:=]|[\r\n])")


def load(path):
    return json.loads(path.read_text("utf-8-sig"))


def safe(text, length=120):
    value = " ".join(str(text).split())
    if SENSITIVE.search(value):
        raise ValueError("疑似敏感字段，停止导出。请先检查本机记录。")
    return re.sub(r"([\\`*_\[\]<>|])", r"\\\1", value[:length])


def link(url):
    u = urlsplit(url)
    if u.scheme != "https" or u.username or not u.hostname or SENSITIVE.search(url):
        raise ValueError("不可导出的原文网址")
    query = []
    for key, value in parse_qsl(u.query):
        if key.lower().startswith(("utm_", "spm", "fbclid", "gclid")):
            continue
        if "error=cookies_not_supported" in u.query and key in ("error", "code"):
            continue
        if (len(value) > 100 or SENSITIVE.search(value)
                or re.search("(?i)auth|secret|token|session|key|signature|password|^code$", key)):
            raise ValueError("原文网址含需人工处理的参数")
        query.append(quote(key) + "=" + quote(value))
    return urlunsplit(("https", u.netloc, u.path, "&".join(query), ""))


def note_source(source, points, checks, shown):
    url = link(source["url"])
    who = safe(source.get("credit") or source.get("site"), 70)
    title = safe(source["title"], 140)
    head = f'[{title}](<{url}>) · {who}'
    if source["origin"] == "reviewed":
        return f'{head} · 已审库 {safe(source["key"])} · 复用已有定位，未计入实时回读'
    check = next((r for r in checks if r["key"] == source["key"]), None)
    check_ids = {p["ref"] for p in (check or {}).get("passages", []) if p["literal"] and p["same_section"]}
    received = sum(p["ref"] in check_ids for p in points)
    digest = source["sha256"][:12]
    sections = "、".join(dict.fromkeys(safe(p["where"], 50) for p in points))
    if check and check.get("error"):
        state = f'回读失败 {safe(check["error"])}'
    elif check:
        state = f'同节短摘 {received}/{len(points)}，正文哈希' + ("相同" if check["same_hash"] else "变化")
    else:
        state = "未二次回读"
    sample = ""
    if url not in shown:
        raw = points[0]["quote"]
        short = " ".join(raw.split()[:5])[:26]
        sample = f' · 检索片段「{safe(short)}」'
        shown.add(url)
    return f'{head} · {sections}{sample} · {state} · `{digest}`'


def receipt(directory, record, shown):
    case, turn = record["id"], record["turn"]
    if not ID.fullmatch(case) or not isinstance(turn, int):
        raise ValueError("无效的报告编号")
    data = load(directory / case / f"{turn}.json")
    trace = data["trace"]
    method = data.get("method") or {}
    if trace["mode"] != "live" or data["status"] != record["status"] or method.get("primary") != record["primary"]:
        raise ValueError("版本记录和本地结果不一致")
    stamp = datetime.fromisoformat(trace["started_at"]).strftime("%Y-%m-%d %H:%M:%S")
    label = safe(method.get("name", data["status"]))
    rows = [f"### {case} / {turn} · {label}", "",
            f'{stamp} UTC · {trace["seconds"]} 秒 · `{data["status"]}` · 已审库 {trace["library"].get("id") or "无采用"}', ""]
    phrases = {}
    for query in trace["searches"]:
        q = query["query"].removesuffix(" site:edu")
        if not re.fullmatch(r"[a-z0-9 -]{2,96}", q):
            raise ValueError("非预期查询，停止导出")
        phrases.setdefault((query["cycle"], query["angle"], q), []).append(
            safe(query["channel"]) + " " + (safe(query["reason"]) if query["status"] == "error" else str(query["hits"])))
    for (cycle, angle, q), counts in phrases.items():
        rows.append(f'- 第 {cycle} 轮{ROLE[angle]} `{q}` · ' + "、".join(counts))
    stats = Counter(x["status"] for x in trace["leads"])
    if phrases:
        rejected = Counter(safe(x.get("code") or "内容或释义不适用") for x in trace["leads"] if x["status"] == "rejected")
        reasons = "、".join(f"{key} × {n}" for key, n in rejected.most_common())
        rows.append(f'- 仅线索 {stats["lead"]}，跳过 {stats["skipped"]}，未采用 {stats["rejected"]}，'
                    f'已定位 {stats["verified"]}，已读待核 {stats["read"]}' + (f'。未采用原因包括 {reasons}' if reasons else ""))
    for source in data["sources"]:
        if not source["used"]:
            continue
        points = [p for p in data["evidence"] if p["used"] and p["source"] == source["key"]]
        if (not points or source["origin"] == "live" and any(not p.get("checked") for p in points)):
            raise ValueError("缺少已核对的引用")
        usage = "主来源" if method.get("primary") == source["key"] else "补充"
        rows.append(f'- {usage} · ' + note_source(source, points, record.get("recheck", []), shown))
    if not method:
        rows.append("- 本轮没有作为依据的来源")
    return rows + [""]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="+", help="public dev/live.py run names")
    parser.add_argument("--output", required=True, help="new file name under dev/local/ without extension")
    args = parser.parse_args()
    if not all(ID.fullmatch(n) for n in [*args.names, args.output]):
        parser.error("名称仅限英文、数字、连字符和下划线")
    lines = ["# 公开回放的检索与原文定位", "",
             "仅列脱敏主题词与实际采用的来源。通道旁的数是打开前的线索数。院校查询在主题词后增加 `site:edu`。"
             "原文后列出命中位置、首次出现时的短摘片段、再次下载的结果及规范化正文 SHA-256 前 12 位。"
             "链接省略追踪参数。短摘命中不能证明适用性，写作与协作质量另见逐例评审。", ""]
    shown = set()
    for name in args.names:
        directory = LOCAL / name
        v = load(directory / "run.json")
        if v["dirty"] or v["mode"] != "live" or v["browser"] != "chrome" or not re.fullmatch("[a-f0-9]{40}", v["version"]):
            parser.error("仅导出干净提交上的 Chrome 实时回放")
        lines += [f'## {name} · `{v["version"][:10]}` · ' + ("启用已审库" if v["library"] else "已关闭已审库"), ""]
        for record in load(directory / "summary.json"):
            lines.extend(receipt(directory, record, shown))
    target = LOCAL / (args.output + ".md")
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines))
    print(f"已写入 {target.name}，发布前请人工核对公开范围。")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
