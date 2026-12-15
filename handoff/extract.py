"""Validate the readable method draft and build the handoff. No model or network."""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

COLLAB = {"这轮目标": "goal", "接手材料": "input", "AI 先做": "action",
          "你来定": "decision", "怎样验收": "check"}
EDGE = re.compile(r"- (.+?) → (.+?) → (.+?)（([^（）\n]+?) · \x60([^\x60\n]+)\x60）")
NOTE = re.compile(r"- (.+?)（([^（）\n]+?) · \x60([^\x60\n]+)\x60）")
FIELD = re.compile(r"\*\*(.+?)\*\*　(.+)")


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).replace("\xad", "").casefold().split())


def fields(block, names):
    pairs = []
    for line in block.strip().splitlines():
        if not line.strip():
            continue
        match = FIELD.fullmatch(line)
        if not match or not match[2].strip():
            raise ValueError(f"字段须单独一行，用全角空格分隔。请检查 {line[:32]}")
        pairs.append((match[1], match[2].strip()))
    if [name for name, _ in pairs] != list(names):
        raise ValueError("字段缺失、重复或顺序有误。应依次填写 " + "、".join(names))
    return dict(pairs)


def reading_copy(text):
    """Leave the evidence index in the original card, outside the reading view."""
    return "\n".join(line for line in text.split("\n") if not NOTE.fullmatch(line)).replace("\n\n\n", "\n\n")


def anchors(summary):
    return [*summary["relations"], *summary.get("evidence", [])]


def parse_structure(text):
    header, *lines = text.strip().splitlines()
    heading = re.fullmatch(r"\*\*(.+?)。\*\* (.+)", header)
    if not heading or not heading[2].strip():
        raise ValueError("结构开头要有结构名和原理")
    relations, evidence, seen = [], [], set()
    for line in lines:
        if not line.strip():
            continue
        if "→" not in line:
            note = NOTE.fullmatch(line)
            if not note or not all(s.strip() for s in note.groups()):
                raise ValueError("请给判断附上原文位置和查找短语 " + line)
            claim, where, find = (s.strip() for s in note.groups())
            if claim in seen:
                raise ValueError("判断重复 " + line)
            seen.add(claim)
            evidence.append(dict(claim=claim, where=where, find=find))
            continue
        edge = EDGE.fullmatch(line)
        if not edge or line.count(" → ") != 2 or not all(s.strip() for s in edge.groups()):
            raise ValueError("关系行须含两个节点、关系词、原文位置和查找短语。请检查 " + line)
        u, label, v, where, find = (s.strip() for s in edge.groups())
        if u == v or (u, label, v) in seen:
            raise ValueError("关系重复或指回同一节点 " + line)
        if label in {"有关", "相关", "关联", "涉及", "联系", "影响因素", "关系"}:
            raise ValueError("请说清两者怎样关联 " + line)
        seen.add((u, label, v))
        relations.append({"from": u, "label": label, "to": v, "where": where, "find": find})
    if not relations and not evidence:
        raise ValueError("缺少可回查的原文依据，暂时只保留为线索")
    return heading[2].strip(), relations, evidence


def parse_body(body, task):
    headings = ["结构", "做法", "用于任务 " + task, "接着当前对话做"]
    if re.findall(r"^## (.+)$", body, re.M) != headings:
        raise ValueError("缺少章节或任务不一致，应为 " + "、".join(headings))
    _, structure, actions, application, collab = re.split(r"^## .+\n+", body, flags=re.M)
    principle, edges, evidence = parse_structure(structure)
    actions = actions.strip()
    if not actions or any(not re.fullmatch(r"(?:- |\d+\. ).+（[^（）]+）", line)
                          for line in actions.splitlines() if line.strip()):
        raise ValueError("具体做法要逐条列出，每条末尾用全角括号标原文位置")
    use = fields(application, ["先试试", "注意"])
    notes = fields(collab, [*COLLAB, "交回格式", "材料不足"])
    columns = [s.strip() for s in notes["交回格式"].split("｜")]
    if not all(columns) or len(set(columns)) != len(columns):
        raise ValueError("交回格式有空项或重复项")
    return {
        "structure_md": structure.strip(), "actions_md": actions,
        "first_output": use["先试试"], "limits": use["注意"],
        "collaboration": {k: notes[name] for name, k in COLLAB.items()},
        "summary": {"principle": principle, "relations": edges,
                    **({"evidence": evidence} if evidence else {}),
                    "columns": columns, "if_missing": notes["材料不足"]},
    }


def check_refs(summary, source):
    text = normalize(source)
    if not text:
        raise ValueError("没有可核对的原文")
    missing = [e["find"] for e in anchors(summary) if normalize(e["find"]) not in text]
    if missing:
        raise ValueError("原文中未找到 " + "、".join(missing))


def check_draft(markdown, source):
    text = markdown.strip()
    if text.startswith("暂缓入卡"):
        raise ValueError("当前材料只保留为线索，不进入方法库")
    task = re.search(r"^## 用于任务 ([WPS])$", text, re.M)
    title = re.match(r"# (\S.*)", text)
    situation = re.search(r"^> (\S.*)$", text, re.M)
    if not task or not title or not situation:
        raise ValueError("请检查卡片标题、用户处境和任务编号")
    if len(re.findall(r"^\*\*来源\*\*　.+", text, re.M)) != 1:
        raise ValueError("每张卡只列一项来源")
    origin = re.search(r"^\*\*来源\*\*　(.+?) · \[([^\]\n]+)\]\((https?://\S+?)\)(?=　| |$)", text, re.M)
    if not origin or not urlsplit(origin[3]).hostname or len(re.findall(r"https?://", text)) != 1:
        raise ValueError("请在来源行注明署名、原题和一个可回查链接")
    card = parse_body(text, task[1])
    check_refs(card["summary"], source)
    return {
        "task_id": task[1], "name": title[1], "use_when": situation[1],
        "source": {"credit": origin[1], "title": origin[2], "url": origin[3]},
        **card,
    }


def main():
    parser = argparse.ArgumentParser(description="用单篇 UTF-8 纯文本核查提炼稿。不会改动文件或自动入库。")
    parser.add_argument("draft", type=Path, help="方法卡 Markdown")
    parser.add_argument("source", type=Path, help="正文纯文本")
    parser.add_argument("--json", action="store_true", help="预览可交接字段")
    args = parser.parse_args()
    try:
        result = check_draft(args.draft.read_text(encoding="utf-8-sig"),
                             args.source.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"请复核　{exc}\n")
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        n = len(anchors(result["summary"]))
        print(f"格式符合，{n} 条依据的查找短语均出现。仍需人工核对出处、条件和适用范围。")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
