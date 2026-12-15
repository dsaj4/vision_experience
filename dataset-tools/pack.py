"""Build the source cards, collaboration handoff and standalone offline page."""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from handoff.discover import plan
from handoff.extract import parse_body, reading_copy
from handoff.paper import compile_paper
from handoff.release import ARCHIVE, VERSION
SCENARIOS = [
    ("W", "网站开发", "website-development"),
    ("P", "论文写作", "paper-writing"),
    ("S", "汇报 PPT", "presentation"),
]
REVIEW = "docs/网站与汇报-人工复核.md"
INDEX = "方法总索引.csv"
DATA = "handoff/dataset.json"
EXAMPLES = ("W2", "W10", "P2", "L2", "S2")
RATINGS = "handoff/协作评审.csv"
AXES = ["上下文利用", "AI可执行性", "人机分工", "成果可核验性", "实际推进价值"]
PAGE = "继续协作.html"

def read(path):
    return path.read_text(encoding="utf-8-sig").strip()

def rel(path):
    return path.relative_to(ROOT).as_posix()

def reviews():
    records = {}
    with (ROOT/RATINGS).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["方法编号"]
            values = {a: int(row[a]) for a in AXES}
            if key in records or not all(0 <= v <= 2 for v in values.values()):
                raise ValueError(f"协作评审重复或超出范围 {key}")
            if row["来源类型"] not in ("专业方法", "人机协作方法", "AI 实践经验"):
                raise ValueError(f"来源类型错误 {key}")
            if not row["评审理由"].strip() or not row["检索主题"].strip():
                raise ValueError(f"缺少理由或检索主题 {key}")
            records[key] = dict(kind=row["来源类型"], dimensions=values, total=sum(values.values()),
                                reason=row["评审理由"], topic=row["检索主题"],
                                queries=plan(key, row["检索主题"]))
    return records

def collect():
    index = []
    paths = [REVIEW, "dataset-tools/README.md", "dataset-tools/网页检索.csv", "dataset-tools/检索记录.csv",
             "handoff/README.md", "handoff/read.py", "sources/README.md", "sources/原文索引.csv",
             "sources/download.py", "sources/requirements.txt", RATINGS, "handoff/assist.js",
             "handoff/cases.json", "handoff/discover.py", "docs/协作适用性.md",
             "handoff/excerpts.json", "handoff/conversations.json", "handoff/demo.js", "handoff/release.py",
             "handoff/replays.json", "handoff/demo-notes.json",
             "handoff/extract.py", "docs/方法提炼指南.md", "docs/单篇提炼指令.md",
             "sources/audit.py", "sources/人工定位.csv", "handoff/paper.py",
             "paper-writing/协作参考.md", "docs/从原文到写作路线.md"]
    paths.extend(rel(p) for p in sorted((ROOT/"paper-writing/routes").glob("*.md")))
    with (ROOT/"sources/原文索引.csv").open(encoding="utf-8-sig", newline="") as f:
        entries = list(csv.DictReader(f))
        sources = {row["方法"]: row for row in entries}
        assert len(entries) == len(sources)
    paths.extend("sources/"+s["公开副本"] for s in sources.values() if s["公开副本"])
    guide = [f"# VisionTree {VERSION} · 阶段一展示", "",
             "解压后打开[模拟对话](继续协作.html)。从中国近代增长论文开始，在左下角切换实测案例。"
             "多轮对话点「继续回放」。右侧可核对原文、查看执行步骤、生成协作指令和下载交付 JSON。", "",
             "回放来自历史测试，解说与交付建议经编辑整理。离线页面不调用模型或执行检索。"
             "论文、网站和汇报标签保留模拟对话和本地匹配。点击外部原文链接才会访问原站。", "",
             "从[论文写作](协作工具.html#P)进入四条写作路线。可以先读一种写法，或直接用自己的材料。路线和示例由团队整理。"
             "详情见[整理说明](docs/从原文到写作路线.md)和[协作参考](paper-writing/协作参考.md)。", "",
             "整理经验时打开[方法提炼](方法提炼.html)，先看一张卡怎样从原文走到当前任务，再试着换一篇材料。另有[提炼指南](docs/方法提炼指南.md)和[可复制指令](docs/单篇提炼指令.md)。", "",
             "打开[协作工具](协作工具.html#work)，贴上当前进度和允许分享的材料，把生成的指令复制回原来的 AI 对话。", "",
             "[协作评审标准](docs/协作适用性.md) · [逐卡评审](handoff/协作评审.csv) · [接入与检索](handoff/README.md)", "",
             "解压后打开下方对应的 HTML，或在相应目录中双击阅读页。每页都能离线比较和复制一张方法卡。想看出处，请打开[原文目录](sources/README.md)。", ""]
    for x, name, directory in SCENARIOS:
        base = ROOT/directory/"dataset"
        task = base/f"任务-{x}.md"
        paper = x == "P"
        page, = base.glob("*.html")
        method_key = "首批方法" if paper else "方法编号"
        with (base/"材料筛选.csv").open(encoding="utf-8-sig", newline="") as f:
            selected = [r for r in csv.DictReader(f) if r[method_key]]
            entries = {r[method_key]:r for r in selected}
            assert len(entries) == len(selected), f"{x} 有重复方法编号"
        keys = list(dict.fromkeys(re.findall(r"\]\(methods/([A-Z]+\d+)\.md\)", read(base/"README.md"))))
        assert set(keys) == set(entries) == {p.stem for p in (base/"methods").glob("*.md")}
        for key in keys:
            path = base/"methods"/(key+".md")
            r, raw = entries[key], read(path)
            title, lead, ref, body = raw.split("\n\n",3)
            assert r["材料ID"] in ref and title.startswith("# "+key+" · ")
            complete = (r["建议用途"] == "整稿候选") if paper else (r["去向"] == "完整入选")
            index.append({
                "任务":x,"场景":name,"方法编号":key,"范围":"完整" if complete else "局部",
                "方法名称":title.split(" · ",1)[1],"适用情形":lead.removeprefix("> "),
                "结构":body.split("**",2)[1].rstrip("。"),
                "主分":r["主分/10" if paper else "主分"],"局部另计":r["局部加分（独立）" if paper else "局部另计"],
                "任务文件":rel(task),"方法文件":rel(path),"材料ID":r["材料ID"],
                "原文":ref.split("](",1)[1].rsplit(")",1)[0]})
        full = sum(t["范围"]=="完整" and t["任务"]==x for t in index)
        guide.append(f"- [{name}阅读页]({rel(page)})　·　[方法目录]({rel(base)}/README.md)　·　{full} 套完整方法和 {len(keys)-full} 项局部补充")
        paths.extend(rel(p) for p in [task, base/"README.md", base/"使用说明.md", base/"材料筛选.csv", page])
        paths.extend(rel(p) for p in sorted((base/"methods").glob("*.md")))
    assert len(set(r["方法编号"] for r in index)) == len(index)
    assert set(sources) == {r["方法编号"] for r in index}
    for row in index:
        origin = sources[row["方法编号"]]
        assert (row["材料ID"],row["原文"]) == (origin["材料ID"],origin["原文链接"])
    guide.extend(["",f"[对接说明](handoff/README.md)　·　[程序用数据]({DATA})　·　[一张卡示例](handoff/examples/S2.md)",
                  "",f"[总索引]({INDEX})含 {len(index)} 张卡的相对路径、适用情形和出处。文件路径以解压目录为起点。用“范围”列判断是否为完整方法。",
                  "",f"[网站与汇报的人工复核]({REVIEW})　·　[两个新增场景的采集记录](dataset-tools/README.md)",
                  "", "三个任务都是供团队试用的例子，还没有用真实项目验证效果。局部加分单列。"])
    return index, paths, "\n".join(guide)+"\n"

def parse_task(row):
    raw = read(ROOT/row["任务文件"]).split("**当前选择**", 1)[0].strip()
    fields = dict(re.findall(r"^\*\*(.+?)\*\*　(.+)$", raw, re.M))
    return {
        "id": row["任务"], "name": row["场景"],
        "situation": re.search(r"^> (.+)$", raw, re.M)[1],
        "context": fields["任务性质"], "materials": fields["可用材料"],
        "acceptance": fields["交付标准"],
    }, raw


def parse_card(row):
    raw = read(ROOT/row["方法文件"])
    _, _, ref, body = raw.split("\n\n", 3)
    match = re.fullmatch(
        r"\*\*来源\*\*　(.+?) · \[([^\]]+)\]\((https?://.+?)\)(?: · (.+?))?　·　"
        r"材料 \x60([A-F0-9]{8})\x60　·　核对日期 (\d{4}-\d{2}-\d{2})", ref)
    if not match:
        raise ValueError(f"来源无法解析 {row['方法文件']}")
    credit, title, url, venue, sid, date = match.groups()
    assert url == row["原文"] and sid == row["材料ID"]
    x = row["任务"]
    try:
        fields = parse_body(body, x)
    except ValueError as exc:
        raise ValueError(f"{row['方法编号']}　{exc}") from exc
    return {
        "id": row["方法编号"], "task_id": x,
        "scope": "full" if row["范围"] == "完整" else "supplement",
        "name": row["方法名称"], "use_when": row["适用情形"],
        "source": {"id": sid, "credit": credit + (" · "+venue if venue else ""),
                   "title": title, "url": url, "checked_on": date},
        **fields,
    }, raw


def export_files(index):
    files = {}
    review = reviews()
    assert set(review) == {r["方法编号"] for r in index}
    data = {"schema_version": "1.0", "dataset_version": "0.5", "tasks": {}, "methods": {},
            "reviews": review}
    for row in index:
        task, context = parse_task(row)
        method, card = parse_card(row)
        key = method["id"]
        data["tasks"][task["id"]] = task
        data["methods"][key] = method
        r = review[key]
        row.update({"这轮目标":method["collaboration"]["goal"], "来源类型":r["kind"],
                    **r["dimensions"], "协作分":r["total"], "协作评审理由":r["reason"]})
        s = method["summary"]
        row.update({"方法原理": s["principle"], "交回格式": "｜".join(s["columns"]),
                    "材料不足": s["if_missing"]})
        if key in EXAMPLES:
            scope = "完整方法" if method["scope"] == "full" else "局部补充"
            note = f"这是一项{scope}。结构和做法来自一篇原文。任务用法和 AI 分工是团队拟的试用建议。"
            files[f"handoff/examples/{key}.md"] = f"{context}\n\n---\n\n{note}\n\n{reading_copy(card)}\n".encode()
    assert set(EXAMPLES) <= set(data["methods"])
    data["paper"] = compile_paper(data["methods"])
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=index[0])
    writer.writeheader()
    writer.writerows(index)
    files[INDEX] = stream.getvalue().encode("utf-8-sig")
    files[DATA] = (json.dumps(data, ensure_ascii=False, indent=2)+"\n").encode()
    cases = json.loads(read(ROOT/"handoff/cases.json"))
    assert len({c["expected"] for c in cases}) == len(cases)
    for case in cases:
        assert all(case["variant"][k].strip() for k in ("label", "material", "example"))
        assert case["variant"]["material"] != case["material"]
        assert data["methods"][case["expected"]]["task_id"] == case["task_id"]
    def script_json(obj):
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    fields = dict(DATA=script_json(data), CASES=script_json(cases), ENGINE=read(ROOT/"handoff/assist.js"))
    html = re.sub(r"@@([A-Z]+)@@", lambda m: fields[m[1]], read(ROOT/"dataset-tools/assist.html.in"))
    files["协作工具.html"] = (html+"\n").encode()
    stories = json.loads(read(ROOT/"handoff/conversations.json"))
    excerpts = json.loads(read(ROOT/"handoff/excerpts.json"))
    assert set(stories) == {c["expected"] for c in cases}
    assert set(excerpts) == set(data["methods"])
    passages = {}
    with (ROOT/"sources/原文索引.csv").open(encoding="utf-8-sig", newline="") as stream:
        for source in csv.DictReader(stream):
            key = source["方法"]
            copy = source["公开副本"]
            passages[key] = dict(text=excerpts[key], copy=("sources/"+copy if copy else ""))
    fields.update(PASSAGES=script_json(passages), STORIES=script_json(stories))
    replays = json.loads(read(ROOT/"handoff/replays.json"))
    notes = json.loads(read(ROOT/"handoff/demo-notes.json"))
    assert replays.keys() == notes.keys()
    for key, recording in replays.items():
        assert len(recording["turns"]) == len(notes[key]["turns"]) > 0
        for row, story in zip(recording["turns"], notes[key]["turns"]):
            assert row["input"] and story["reply"]
            if row["status"] == "ready":
                if "steps" in row:
                    assert len(story["steps"]) == len(row["steps"]) >= 2
                    assert all(s["source"] in {p["key"] for p in row["sources"]} for s in row["steps"])
                else:
                    assert row["primary"] in data["methods"]
            else:
                assert "primary" not in row
    fields.update(REPLAYS=script_json(replays), NOTES=script_json(notes), DEMO=read(ROOT/"handoff/demo.js"),
                  PANELS=read(ROOT/"dataset-tools/demo-panels.js"), PANELSTYLE=read(ROOT/"dataset-tools/demo-panels.css"))
    html = re.sub(r"@@([A-Z]+)@@", lambda m: fields[m[1]], read(ROOT/"dataset-tools/demo.html.in"))
    files[PAGE] = (html+"\n").encode()
    reading = {}
    for row in index:
        key = row["方法编号"]
        reading[key] = {**data["methods"][key], "path": row["方法文件"]}
    extraction = dict(CARDS=script_json(reading), CASES=script_json(cases),
                      PROMPT=script_json(read(ROOT/"docs/单篇提炼指令.md")))
    html = re.sub(r"@@([A-Z]+)@@", lambda m: extraction[m[1]], read(ROOT/"dataset-tools/extract.html.in"))
    files["方法提炼.html"] = (html+"\n").encode()
    return files


def canonical(content):
    return content.replace(b"\r\n", b"\n")


def pack(check=False):
    index, paths, guide = collect()
    generated = export_files(index)
    for path, content in generated.items():
        if check:
            if canonical((ROOT/path).read_bytes()) != canonical(content):
                raise SystemExit(f"{path} 已过期，请重新运行 pack.py")
        else:
            (ROOT/path).parent.mkdir(parents=True, exist_ok=True)
            (ROOT/path).write_bytes(content)
    archive = {"README.md": guide.encode(), **generated}
    for p in paths:
        content = (ROOT/p).read_bytes()
        if p.endswith((".md", ".html", ".csv", ".py", ".txt")):
            content = canonical(content)
        archive[p] = content.replace(b"\n", b"\r\n") if p.endswith(".csv") else content
    # Validate the exact bytes in the public archive, including the source PDFs.
    for source in csv.DictReader(io.StringIO(archive["sources/原文索引.csv"].decode("utf-8-sig"))):
        if source["公开副本"]:
            key = "sources/" + source["公开副本"]
            if hashlib.sha256(archive[key]).hexdigest() != source["公开副本SHA256"]:
                raise SystemExit(f"原文副本校验失败 {key}")
    if not check:
        # Use a fixed timestamp and a stable path order for the offline bundle.
        with ZipFile(ROOT/ARCHIVE, "w") as z:
            for path, content in archive.items():
                info = ZipInfo(path, date_time=(2026, 12, 15, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                z.writestr(info, content, compress_type=ZIP_DEFLATED)
    with ZipFile(ROOT/ARCHIVE) as z:
        if z.testzip() or sorted(z.namelist()) != sorted(archive):
            raise SystemExit("交接包文件清单不匹配")
        for path, content in archive.items():
            if z.read(path) != content:
                raise SystemExit(f"交接包内的 {path} 已过期")
    print("打包校验通过", len(index), "张卡", len(archive), "个文件")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="只检查，不修改文件")
    pack(parser.parse_args().check)
