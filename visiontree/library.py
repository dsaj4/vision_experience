"""Read-only bridge to the audited 0.5 catalog. Nothing here is required for search."""
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ROOT / "handoff"
TASKS = (
    ("W", re.compile(r"网站|网页|单页|站点|建站|官网|落地页|发布平台|v0\b|web\s*site|web\s*page", re.I)),
    ("P", re.compile(r"论文|投稿|文献|学术写作|研究报告|dissertation|thesis|research paper", re.I)),
    ("S", re.compile(r"幻灯片|汇报|简报|演讲|讲稿|试讲|演示文稿|比较页|PPT|答辩|slides?|presentation", re.I)),
)


def family(task, messages):
    for value in (task["goal"], *reversed(messages)):
        matches = [name for name, pattern in TASKS if pattern.search(value)]
        if len(matches) == 1:
            return matches[0]
    return ""


def candidate(task, messages, *, supplements=False, enabled=True):
    if not enabled:
        return None, "本轮关闭了已审库"
    kind = family(task, messages)
    if not kind:
        return None, "未找到对应的已审任务"
    if kind == "P" and task.get("phase") == "explore":
        return None, "现有写作路线需要已确定的问题或研究成果"
    # The legacy selector reads only sanitized user turns, never the generated interpretation.
    payload = {"task_id": kind, "context": "。".join(messages), "diagram": False,
               "include_supplements": supplements}
    env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "TEMP", "TMP") if key in os.environ}
    try:
        run = subprocess.run(["node", str(HANDOFF / "assist.js"), "--stdin"],
                             input=json.dumps(payload, ensure_ascii=False), capture_output=True,
                             encoding="utf-8", cwd=ROOT, timeout=4, env=env, check=True)
        result = json.loads(run.stdout)
        if result["status"] != "ready":
            return None, ("局部方法须单独允许" if "局部" in result.get("question", "")
                          else "没有满足前提的已审方法")
        method = result["method"]
        if method["scope"] != "full" and not supplements:
            return None, "未授权局部补充"
        if kind == "P" and method["id"] in {"P2", "P11", "P4"} and re.search(
                r"(?:没有|没|未|尚未)(?:选题|定题|确定.{0,3}题目)|先.{0,4}(?:看|读|比较|梳理)文献",
                messages[-1]):
            return None, "当前还在选择研究问题"
        excerpts = json.loads((HANDOFF / "excerpts.json").read_text(encoding="utf-8"))
        where, quote, *translation = excerpts[method["id"]]
        source = {**method["source"], "key": method["id"], "origin": "reviewed",
                  "where": where, "quote": quote, "translation": "".join(translation)}
        summary = result.get("reference") or method["summary"]
        return {
            "id": method["id"], "scope": method["scope"], "name": method["name"],
            "principle": method["summary"]["principle"], "reason": result["reason"],
            "actions": [s.lstrip("- ").strip() for s in method["actions_md"].splitlines() if s.strip()],
            "source": source, "limits": method["limits"],
            "agent": {**summary.get("collaboration", method["collaboration"]),
                      "output": summary["columns"], "stop": summary["if_missing"],
                      "references": [method["id"]]},
            "relations": method["summary"]["relations"],
        }, result["reason"]
    except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError):
        return None, "已审库暂不可用"
