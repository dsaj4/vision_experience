"""Stateless discovery. The client owns the conversation, the catalog stays read-only."""
from concurrent.futures import ThreadPoolExecutor
import time

from .context import fallback, interpret, sanitize
from .evidence import Evidence, review
from .library import candidate
from .method import audit, compose, local_evidence, requested_diagram, reviewed_fallback, use_reviewed
from .model import Model
from .net import Unavailable, stamp
from .planning import plan, rewrite
from .reader import read_all
from .search import search, shortlist

ERRORS = {
    "no_model": "没有配置服务端模型，无法进行语义检索与提炼。",
    "offline": "离线模式只查已审库，没有发起联网检索。",
    "timeout": "服务响应超时，请稍后再试。",
    "network": "连接服务失败，请检查网络后重试。",
    "http_401": "模型服务未接受服务端凭据，请检查配置。",
    "http_429": "服务暂时限流，请稍后再试。",
    "query_filtered": "检索词未通过隐私检查，没有对外搜索。",
    "bad_model_output": "模型未返回可用的结构化内容。",
    "no_primary": "没有一篇来源提供可核对的完整方法。",
    "thin": "主来源能支持的步骤不足。",
    "unsupported_step": "有关键步骤无法对应到原文做法。",
    "incomplete": "模型生成的步骤或交接内容不完整，可以查看原文或重试。",
    "unreliable_application": "已找到原文，但给你的应用建议未通过校订。可以核对原文或重试。",
}


def validate_request(payload):
    if not isinstance(payload, dict) or not set(payload).issubset({"context", "history", "include_supplements"}):
        raise ValueError("只接收 context、history 和 include_supplements。")
    context, history = payload.get("context"), payload.get("history", [])
    if not isinstance(context, str) or not context.strip() or len(context) > 6000:
        raise ValueError("请用 1 至 6000 字描述目标。")
    if (not isinstance(history, list) or len(history) > 8
            or any(not isinstance(s, str) or len(s) > 6000 for s in history)):
        raise ValueError("history 只可包含前面 8 轮以内的用户描述。")
    supplements = payload.get("include_supplements", False)
    if not isinstance(supplements, bool):
        raise ValueError("include_supplements 需要布尔值。")
    return [sanitize(s) for s in [*history, context]], supplements


def discover(payload, *, library=True, offline=False, model=None, emit=lambda event: None):
    messages, supplements = validate_request(payload)
    model = model or Model(offline)
    start = time.monotonic()
    trace = {"started_at": stamp(), "mode": "offline" if offline else "live", "searches": [],
             "leads": [], "issues": [], "library": {"enabled": library}, "stages": [],
             "network": "not_requested"}
    result = {"method": None, "agent": None, "sources": [], "evidence": [], "trace": trace}
    def update(stage, text, **fields):
        trace["stages"].append({"name": stage, "at": stamp()})
        emit({"type": "progress", "stage": stage, "text": text, **fields})

    def problem(stage, exc):
        code = str(exc)
        trace["issues"].append({"stage": stage, "code": code,
                                "detail": ERRORS.get(code, f"服务未能完成这一步（{code}）。")})

    def finish(status, notice):
        trace.update(seconds=round(time.monotonic() - start, 2), usage=model.usage)
        return {**result, "status": status, "notice": notice}

    update("understand", "梳理你要完成的事和眼下的条件")
    try:
        if offline:
            raise Unavailable("offline")
        task = interpret(model, messages)
        trace["understanding"] = "semantic"
    except Unavailable as exc:
        problem("understand", exc)
        trace["understanding"] = "limited"
        task = fallback(messages)
    result["task"] = task
    if not task["clear"]:
        return finish("needs_context", task["question"])

    update("plan", "根据当前难点拟定检索词", task=task)
    evidence = Evidence()
    documents, seen = [], set()
    with ThreadPoolExecutor(max_workers=1) as pool:
        active = messages[-1:] if task.get("changed_project") else messages
        lookup = pool.submit(candidate, task.copy(), active, enabled=library, supplements=supplements,
                             model=model if trace["understanding"] == "semantic" else None)
        queries = []
        if not offline and trace["understanding"] == "semantic":
            try:
                queries = plan(model, task, messages)
            except Unavailable as exc:
                problem("plan", exc)
        for cycle in (1, 2):
            if not queries or offline:
                break
            update("search", "检索公开经验" if cycle == 1 else "关键依据不足，换一组词再查一次",
                   queries=queries, task=task)
            logs, rows = search(model, queries, cycle)
            if cycle == 2:
                # Re-use only URLs listed on a page we just read. They never
                # become outgoing search terms and have to pass the full reader.
                at = stamp()
                linked = [dict(**link, channel="原站章节", at=at, angle="method", cycle=cycle,
                               query=queries[0]["q"], status="lead", reason="相关章节，尚未阅读", metadata=False)
                          for doc in documents if doc.row.get("angle") == "method" for link in doc.chapters]
                if linked:
                    logs.append(dict(channel="原站章节", at=at, angle="method", cycle=cycle,
                                     query=queries[0]["q"], status="found", hits=len(linked)))
                    rows.extend(linked)
            trace["searches"].extend(logs)
            trace["leads"].extend(rows)
            picks = shortlist(rows, seen, 8 if cycle == 1 else 5)
            if picks:
                update("read", f"去重后打开 {len(picks)} 个原文入口")
                docs = read_all(picks, documents)
                documents.extend(docs)
                if docs:
                    update("verify", f"核对 {len(docs)} 份正文的出处、步骤与适用条件")
                    try:
                        batch = review(model, task, docs)
                        audit(model, task, batch, docs)
                        evidence.extend(batch)
                    except Unavailable as exc:
                        problem("verify", exc)
                        break
            if (evidence.has_route() or (lookup.done() and (lookup.result()[0] or {}).get("scope") == "full")
                    or cycle == 2
                    or all(log["status"] == "error" for log in logs)):
                break
            try:
                alternate = rewrite(model, task, queries, messages)
            except Unavailable as exc:
                problem("rewrite", exc)
                break
            if not alternate:
                break
            queries = [{"angle": "method", "q": alternate}]
        local, match_reason = lookup.result()
    trace["library"].update(reason=match_reason, id=local["id"] if local else None)
    if local and local["scope"] != "full":
        result["supplement"] = {k: v for k, v in local.items() if k != "relations"}
        local = None
    if local:
        local_evidence(local, evidence)
        if task.get("transfer"):
            trace["search_focus"] = task.pop("transfer")
        if task.get("assumption"):
            trace["search_assumption"] = task["assumption"]
        task.update(question="", assumption="")
        # Keep the actual retrieval trace, but align the final brief with the
        # selected, reviewed decision rather than an earlier working hypothesis.
        task.update(next=local["agent"]["action"], problem=local["agent"]["goal"], bridge=local["reason"],
                    milestones=local["agent"]["output"])
        if task.get("provisional"):
            task.update(goal=local["agent"]["goal"], outcome=local["agent"]["check"], question="",
                        assumption="先处理当前能核对的环节，后续取舍由你确认。")
    method, agent = None, None
    if (evidence.has_route() and not offline and trace["understanding"] == "semantic"):
        update("compose", "把有依据的动作串成方法，整理人和 AI 的分工")
        try:
            if local:
                method, agent = use_reviewed(model, task, local, update)
            else:
                method, agent = compose(model, task, evidence, update, active)
        except Unavailable as exc:
            problem("compose", exc)
    if local and not method:
        method, agent = reviewed_fallback(local)
        trace["reviewed_fallback"] = True

    result.update(method=method, agent=agent)
    used = set(agent["references"]) if agent else set()
    for point in evidence.points.values():
        result["evidence"].append({**point, "used": point["ref"] in used})
    used_sources = {p["source"] for p in result["evidence"] if p["used"]}
    for key, source in evidence.sources.items():
        result["sources"].append({**source, "used": key in used_sources})
    result["sources"].sort(key=lambda x: (x["key"] != (method or {}).get("primary"), not x["used"]))
    logs = trace["searches"]
    trace["network"] = ("not_requested" if not logs else "error" if all(
        log["status"] == "error" for log in logs) else "partial" if any(
        log["status"] == "error" for log in logs) else "ok")
    if method:
        if requested_diagram(messages[-1]):
            result["diagram"] = (local["relations"] if local and method["primary"] == local["id"] else
                                 [{"from": a["title"], "label": "应用顺序", "to": b["title"], "refs": a["refs"]}
                                  for a, b in zip(method["steps"], method["steps"][1:])])
        if any(s["used"] and s["origin"] == "live" for s in result["sources"]):
            return finish("ready", "实时提炼 · 待审")
        return finish("ready", "已审来源 · 本轮应用建议")
    if trace["issues"]:
        issue = trace["issues"][-1]
        if issue["code"] in ("network", "timeout", "dns"):
            return finish("network_error", issue["detail"])
        if issue["code"] in ("incomplete", "unreliable_application"):
            return finish("synthesis_error", issue["detail"])
        status = "evidence_gap" if issue["code"] in (
            "unsupported_step", "no_primary", "thin", "query_filtered") else "model_unavailable"
        return finish(status, issue["detail"])
    if trace["network"] == "error" or (not documents and trace["leads"] and all(
            row.get("code") in ("network", "dns", "timeout") for row in trace["leads"]
            if row.get("code")) and any(row.get("code") for row in trace["leads"])):
        return finish("network_error", "搜索或原文网络连接失败，这轮未取得可核查的经验。")
    return finish("evidence_gap", evidence.gap or "暂时缺少可核对的完整做法。以下线索不能当作方法依据。")
