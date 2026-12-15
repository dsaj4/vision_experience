"""Read-only discovery. Sends only curated topic words; never sends user text."""
import argparse
import html
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = Path(__file__).resolve().parent
# Short search phrases work better for comments than a whole research title.
FOCUS = {
    "W2":"landing page", "W3":"v0 website", "W4":"responsive layout", "W12":"website builder",
    "W10":"UI visual testing", "W5":"website deployment", "W8":"Wix template", "W9":"Mailchimp landing",
    "W6":"website tests", "W11":"single HTML", "W7":"website handoff", "WL1":"link checker",
    "WL2":"landing page copy", "P2":"academic claim verification", "P7":"scientific reasoning",
    "P4":"methods section", "P11":"research notes", "P5":"research feedback",
    "P6":"writing schedule", "P1":"scientific writing", "P10":"paper introduction",
    "P12":"research question", "P9":"reproducible research", "P8":"qualitative analysis",
    "L2":"reverse outline", "L1":"academic editing", "S1":"presentation feedback",
    "S2":"slide review", "S6":"presentation rehearsal", "S4":"executive summary",
    "S12":"UX research", "S3":"chart explanation", "S5":"research summary",
    "S9":"data storytelling", "S10":"proposal writing", "S11":"slide summary",
    "S8":"short presentation", "S7":"design review", "SL1":"presentation coaching",
    "SL2":"live demo",
}


def plan(key, topic):
    focus = FOCUS[key]
    discussion = {"P2":'"AI" "fact checking" papers', "W10":'"CSS" "Claude" layout',
                  "S2":'"slides" "AI" presentation'}.get(key, '"' + focus + '" AI')
    return [
        {"direction":"专业方法", "channel":"OpenAlex", "query":topic},
        {"direction":"人机协作方法", "channel":"GitHub", "query":focus + " AI in:name,description"},
        {"direction":"AI 实践经验", "channel":"Hacker News", "query":discussion},
    ]


def get(url, params):
    req = Request(url + "?" + urlencode(params), headers={"User-Agent":"VisionTree-research/0.4"})
    with urlopen(req, timeout=12) as response:
        return json.load(response)


def plain(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())


def shortlist(rows, query):
    """Narrow metadata noise. This does not verify an article or give a score."""
    seen, selected = set(), []
    words = set(re.findall(r"[a-z0-9]+", query.lower().split(" in:")[0]))
    for row in rows:
        title = plain(row["title"])
        normalized = title.lower().strip(" .")
        if not title or normalized in ("[dead]", "[deleted]") or normalized in seen:
            continue
        if row["access"] == "题录":
            matched = words.intersection(re.findall(r"[a-z0-9]+", normalized))
            if len(matched) < min(2, len(words)):
                continue
            if "assertion" in words and not {"assertion","evidence"} <= matched:
                continue
        seen.add(normalized)
        selected.append(row)
    return selected[:5]


def fetch(item):
    source, q = item["channel"], item["query"]
    rows = []
    try:
        if source == "OpenAlex":
            try:
                result = get("https://api.openalex.org/works",
                             {"search":q, "per_page":5, "select":"id,title,doi"})
                for hit in result["results"]:
                    rows.append(dict(title=hit["title"], url=hit.get("doi") or hit["id"], access="题录"))
            except (OSError, ValueError) as exc:
                item = {**item, "channel":"Crossref", "fallback_from":"OpenAlex",
                        "fallback_reason":str(exc.code) if isinstance(exc, HTTPError) else type(exc).__name__}
                result = get("https://api.crossref.org/works",
                             {"query.title":q, "rows":5, "select":"title,DOI"})
                for hit in result["message"]["items"]:
                    if hit.get("title") and hit.get("DOI"):
                        rows.append(dict(title=hit["title"][0], url="https://doi.org/"+hit["DOI"], access="题录"))
        elif source == "GitHub":
            result = get("https://api.github.com/search/repositories", {"q":q, "per_page":5})
            for hit in result["items"]:
                rows.append(dict(title=hit["full_name"], url=hit["html_url"],
                                 preview=plain(hit.get("description"))[:200], access="仓库简介"))
        elif source == "Hacker News":
            result = get("https://hn.algolia.com/api/v1/search",
                         {"query":q, "tags":"comment", "hitsPerPage":25,
                          "restrictSearchableAttributes":"comment_text"})
            for hit in result["hits"]:
                comment = plain(hit.get("comment_text"))
                title = hit.get("story_title") or "HN comment"
                if re.search(r"who (is hiring|wants to be hired)|freelancer\?", title, re.I):
                    continue
                if comment:
                    rows.append(dict(title=hit.get("story_title") or "HN comment",
                                     url="https://news.ycombinator.com/item?id="+hit["objectID"],
                                     preview=comment[:220], access="评论片段"))
        else:
            raise ValueError("unknown channel")
        candidates = shortlist(rows, q)
        return {**item, "status":"found" if candidates else "empty", "candidates":candidates}
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as exc:
        return {**item, "status":"error", "error":str(exc.code) if isinstance(exc, HTTPError) else type(exc).__name__, "candidates":[]}


def discover(data, key, live=False):
    if key not in data["reviews"] or key not in FOCUS:
        raise ValueError("找不到已审核的检索主题。")
    items = plan(key, data["reviews"][key]["topic"])
    if not live:
        return {"method_id":key, "mode":"plan", "queries":items}
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(fetch, items))
    return {"method_id":key, "mode":"live", "started_at":stamp,
            "review":"未审线索，不进入已核方法库", "results":results}


def main():
    parser = argparse.ArgumentParser(description="按方法主题找新线索。只在 --live 时联网。")
    parser.add_argument("key", help="已匹配的方法编号，或 - 从标准输入读取 assist.js 的结果")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    data = json.loads((BASE/"dataset.json").read_text(encoding="utf-8"))
    key = args.key.upper()
    try:
        if key == "-":
            result = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
            if result["status"] != "ready":
                parser.error("需要先确定用户当前要做什么。")
            key = result["method"]["id"]
        output = discover(data, key, args.live)
    except (ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))
    if args.live and all(r["status"] == "error" for r in output["results"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
