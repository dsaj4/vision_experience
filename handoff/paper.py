"""Compile the human reading routes and reusable agent references from Markdown."""
from pathlib import Path
import re

BASE = Path(__file__).resolve().parents[1] / "paper-writing"
# Entries appear in reading order. A route may draw on multiple sources.
PATHS = {
    "argument": ["start", "outline", "P2", "missing", "P7", "P12", "finish"],
    "notes": ["P11", "P4", "outline", "finish"],
    "figures": ["methods_first", "results_first", "P10", "P9", "finish"],
    "feedback": ["brief", "P5", "expand", "finish"],
}


def read_route(folder, key, methods):
    text = (folder / "routes" / f"{key}.md").read_text(encoding="utf-8").strip()
    body, sources = text.split("\n## 整理依据\n")
    opening, *chapters = body.strip().split("\n## ")
    title, when, intro = opening.split("\n\n")
    if not title.startswith("# ") or not when.startswith("> ") or not chapters or not intro:
        raise ValueError(f"路线缺少标题、处境、导读或正文 {key}")
    sections = []
    for chapter in chapters:
        heading, *paragraphs = chapter.strip().split("\n\n")
        if not heading or not paragraphs or not all(paragraphs):
            raise ValueError(f"章节不完整 {key} {heading}")
        sections.append(dict(heading=heading, paragraphs=paragraphs))
    basis = {}
    for line in sources.strip().splitlines():
        link = re.fullmatch(r"- \[([PL]\d+)\]\(\.\./dataset/methods/\1\.md\) (.+)", line)
        if not link or link[1] not in methods or link[1] in basis or methods[link[1]]["scope"] != "full":
            raise ValueError(f"路线的来源不全、重复或只适用于局部 {line}")
        basis[link[1]] = link[2]
    if not basis:
        raise ValueError(f"没有整理依据 {key}")
    return dict(title=title[2:], when=when[2:], intro=intro, sections=sections,
                basis=basis, stages=PATHS[key], credit="团队整理，示例为模拟材料")


def read_references(folder, methods):
    text = (folder / "协作参考.md").read_text(encoding="utf-8")
    overview, *variants = text.split("\n### ")
    table = [line for line in overview.splitlines() if line.startswith("|")][2:]
    refs = {}
    for line in table:
        key, mid, scope, trigger, notice = [item.strip() for item in line.strip("|").split("|")]
        routes = list(PATHS) if scope == "*" else scope.split(",")
        if (not all((key, trigger, notice)) or key in refs or mid not in methods
                or not set(routes) <= PATHS.keys()):
            raise ValueError(f"无效的论文参考 {line}")
        refs[key] = dict(id=key, method_id=mid, route_ids=routes, trigger=trigger, notice=notice)
        if key == mid:
            m = methods[mid]
            refs[key].update(collaboration=m["collaboration"], columns=m["summary"]["columns"],
                             if_missing=m["summary"]["if_missing"])
    for variant in variants:
        key, content = variant.strip().split("\n\n", 1)
        lines = content.splitlines()
        names = ["目标", "材料", "动作", "决定", "检验", "交回", "缺口"]
        if (key not in refs or "collaboration" in refs[key] or len(lines) != len(names)
                or any(not v.startswith("- " + name + "　") for name, v in zip(names, lines))):
            raise ValueError(f"进度分支缺失、重复或格式有误 {key}")
        *parts, columns, stop = [line.split("　", 1)[1].strip() for line in lines]
        columns = columns.split("｜")
        if not all(parts + columns + [stop]) or len(set(columns)) != len(columns):
            raise ValueError(f"进度分支有空项或重复列 {key}")
        refs[key].update(collaboration=dict(zip(["goal", "input", "action", "decision", "check"], parts)),
                         columns=columns, if_missing=stop)
    if not methods.keys() <= refs.keys() or any("collaboration" not in r for r in refs.values()):
        raise ValueError("原卡缺失或进度分支没有写完")
    return refs


def compile_paper(cards, folder=BASE):
    methods = {k: m for k, m in cards.items() if m["task_id"] == "P"}
    routes = {key: read_route(folder, key, methods) for key in PATHS}
    refs = read_references(folder, methods)
    for key, route in routes.items():
        for ref_id in [*route["stages"], *route["basis"]]:
            if ref_id not in refs or key not in refs[ref_id]["route_ids"]:
                raise ValueError(f"路线 {key} 无法使用 {ref_id}")
    return dict(routes=routes, references=refs)
