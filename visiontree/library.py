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

QUOTED = re.compile(r'[“「"‘][^”」"’]*[”」"’]')
REVOKED = re.compile(r"不能|不再|不许|不允许|不行|不可|无法|没有|不准|禁止|无权|未获|没获|"
                     r"不确定|未确认|待确认|不想|不考虑|不使用|不用|不公开|不上传|"
                     r"收回|撤回|撤销|取消|失效|不外发|受限|拒绝|还在申请|若|假如|如果|是否|能否|可否")
GRANTS = {
    "tool": (r"v0\b", r"(?:能|可|允许|选定|确定|正在|已经|已)(?:以)?(?:使?用|有|在用)?\s*v0\b|"
                      r"v0\s*(?:能用|可用|可以使用|已获准)"),
    "upload": (r"上传|提交素材|外发", r"(?:允许|获准|可以|能|可|同意).{0,5}(?:上传|提交素材)|"
                                     r"上传.{0,3}(?:已批准|已获准|已确认)"),
    "publish": (r"公开|发布|部署|上线", r"(?:允许|获准|有权|能|有|可|可以|同意).{0,4}"
                                       r"(?:公开发布|公开部署|发布权限|部署权限|公开上线)|发布权限已确认"),
}


def consent(messages):
    """Return only current affirmative clauses. A later denial invalidates that single grant."""
    grants = {}
    for turn in messages:
        for sentence in re.split(r"[。.!！;；\n]", QUOTED.sub("", turn)):
            if re.search("如果|假[如设]|举例|转述|据说|希望能|对方说|能否|可否|是否", sentence):
                continue
            for part in re.split(r"[,，]|但是|不过|然而", sentence):
                if re.search(r"只.{0,5}(本地|内网|内部)|禁止外传", part):
                    grants.pop("publish", None)
                if re.search(r"平台.{0,4}(没选|未定|重选|未选|待定)|换平台|改用(?!\s*v0)", part, re.I):
                    grants.clear()
                for right, (mention, positive) in GRANTS.items():
                    if not re.search(mention, part, re.I):
                        continue
                    if REVOKED.search(part):
                        grants.pop(right, None)
                    elif re.search(positive, part, re.I) and not re.search(r"吗|么|[?？]", part):
                        grants[right] = part.strip()
    return grants


def family(task, messages):
    for value in (task["goal"], *reversed(messages)):
        matches = [name for name, pattern in TASKS if pattern.search(value)]
        if len(matches) == 1:
            return matches[0]
    return ""


def legacy(payload):
    env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "TEMP", "TMP") if key in os.environ}
    run = subprocess.run(["node", str(HANDOFF / "assist.js"), "--stdin"],
                         input=json.dumps(payload, ensure_ascii=False), capture_output=True,
                         encoding="utf-8", cwd=ROOT, timeout=4, env=env, check=True)
    return json.loads(run.stdout)


def candidate(task, messages, *, supplements=False, enabled=True):
    if not enabled:
        return None, "本轮关闭了已审库"
    kind = family(task, messages)
    if not kind:
        return None, "未找到对应的已审任务"
    if kind == "P" and task.get("phase") == "explore":
        return None, "现有写作路线需要已确定的问题或研究成果"
    # The legacy selector reads only sanitized user turns, never the generated interpretation.
    signal = "。".join(QUOTED.sub("", t) for t in messages)
    grants = consent(messages) if kind == "W" else {}
    if grants.keys() == GRANTS.keys() and not re.search(
            r"只改|只修|错位|溢出|没同步|没更新|保留.{0,4}按钮|错链|交接", messages[-1]):
        signal = "，".join(dict.fromkeys(grants.values()))
    payload = {"task_id": kind, "context": signal, "diagram": False,
               "include_supplements": supplements}
    try:
        result = legacy(payload)
        if result["status"] != "ready":
            return None, ("局部方法须单独允许" if "局部" in result.get("question", "")
                          else "没有满足前提的已审方法")
        method = result["method"]
        if method["id"] == "W3" and grants.keys() != GRANTS.keys():
            # The old matcher combines all turns, including approvals that have since expired.
            payload["method_id"] = "W2"
            result = legacy(payload)
            result["reason"] = "平台、素材或公开权限有变化，先在本地确认范围。"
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
        # Card titles and limits can contain the demo project's deadlines and sample assets.
        # Prefer the method's own heading and the actual prerequisite in the handoff.
        heading = re.match(r"\*\*(.+?)\*\*", method["structure_md"])
        name = heading.group(1).rstrip("。") if heading else method["name"]
        return {
            "id": method["id"], "scope": method["scope"], "name": name,
            "principle": method["summary"]["principle"], "reason": result["reason"],
            "actions": [s.lstrip("- ").strip() for s in method["actions_md"].splitlines() if s.strip()],
            "source": source, "limits": summary["if_missing"],
            "agent": {**summary.get("collaboration", method["collaboration"]),
                      "output": summary["columns"], "stop": summary["if_missing"],
                      "references": [method["id"]]},
            "relations": method["summary"]["relations"],
        }, result["reason"]
    except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError):
        return None, "已审库暂不可用"
