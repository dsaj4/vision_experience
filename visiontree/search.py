"""Find leads from independent channels. Rank only to allocate limited reading time."""
import base64
from concurrent.futures import ThreadPoolExecutor
from html import unescape
import re
import threading
import time
from urllib.parse import parse_qs, parse_qsl, urlsplit

from bs4 import BeautifulSoup

from .net import Unavailable, provider, public_url, stamp

STOP = set("a an and the to of for in on with how or by is as from your you guide guides steps "
           "guidelines practical best practices step example examples method methods tutorial".split())
_yahoo_lock = threading.Lock()
_next_yahoo = 0


def terms(text):
    return {w.rstrip("s") for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in STOP}


def title_text(s):
    return " ".join(unescape(re.sub("<[^>]*>", " ", s or "")).split())[:260]


def url_key(url):
    """Preserve chapter IDs. Many library guides serve every chapter at the same path."""
    parsed = urlsplit(url)
    args = sorted((k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
                  if not k.lower().startswith(("utm_", "spm", "gclid", "fbclid", "mc_cid")))
    return parsed.hostname, parsed.path.rstrip("/"), tuple(args)


def yahoo(query):
    global _next_yahoo
    with _yahoo_lock:
        if _next_yahoo > time.monotonic():
            raise Unavailable("cooldown")
        _next_yahoo = time.monotonic() + 20
    try:
        html = provider("https://search.yahoo.co.jp/search", params={"p": query}, accept="text/html")
    except Unavailable as exc:
        if str(exc) == "http_429":
            with _yahoo_lock:
                _next_yahoo = time.monotonic() + 900
        raise
    doc = BeautifulSoup(html, "lxml")
    rows = []
    for node in doc.select('ol > li > a[href], a:has(h3)[href]'):
        link = node["href"]
        if (not link.startswith(("https://", "http://"))
                or (urlsplit(link).hostname or "").endswith("yahoo.co.jp")):
            continue
        rows.append({"title": node.get_text(" ", strip=True), "url": link})
    if not rows and re.search("captcha|確認|robot", doc.get_text(" "), re.I):
        raise Unavailable("challenge")
    return rows


def bing(query):
    html = provider("https://www.bing.com/search",
                    params={"q": query, "setlang": "en-US", "cc": "US", "count": 10},
                    accept="text/html")
    doc = BeautifulSoup(html, "lxml")
    rows = []
    for node in doc.select("li.b_algo h2 a[href]"):
        url = node["href"]
        if url.startswith("https://www.bing.com/ck/"):
            code = parse_qs(urlsplit(url).query).get("u", [""])[0]
            try:
                url = base64.urlsafe_b64decode(code.removeprefix("a1") + "===").decode("utf-8")
            except (ValueError, UnicodeError):
                continue
        rows.append({"title": node.get_text(" ", strip=True), "url": url})
    if not rows and re.search("challenge|captcha|verify you are", doc.get_text(" "), re.I):
        raise Unavailable("challenge")
    return rows


def openalex(query):
    response = provider("https://api.openalex.org/works", params={
        "search": query, "per_page": 6, "select": "title,doi,id,open_access,best_oa_location",
    })
    rows = []
    for hit in response["results"]:
        oa = hit.get("best_oa_location") or {}
        url = oa.get("pdf_url") or (hit.get("open_access") or {}).get("oa_url") or oa.get("landing_page_url")
        rows.append({"title": hit["title"], "url": url or hit.get("doi") or hit["id"],
                     "metadata": not url})
    return rows


def crossref(query):
    data = provider("https://api.crossref.org/works",
                    params={"query.title": query, "rows": 5, "select": "title,DOI"})
    return [{"title": hit["title"][0], "url": "https://doi.org/" + hit["DOI"], "metadata": True}
            for hit in data["message"]["items"] if hit.get("title") and hit.get("DOI")]


def search_one(job):
    label, handler, query, cycle = job
    log = dict(channel=label, query=query["q"], angle=query["angle"], cycle=cycle,
               at=stamp(), status="empty", hits=0)
    rows = []
    try:
        hits = handler(query["q"])
        if label == "专业机构":
            log["sites"] = query["sites"]
        for hit in hits[:12]:
            if not isinstance(hit, dict) or not hit.get("title") or not hit.get("url"):
                continue
            try:
                link = hit["url"]
                if link.startswith("http://"):
                    link = "https://" + link[7:]
                url = public_url(link)
            except (Unavailable, AttributeError):
                log["unsafe"] = log.get("unsafe", 0) + 1
                continue
            title = title_text(hit["title"])
            if label == "专业机构" and not any(
                    urlsplit(url).hostname == site or urlsplit(url).hostname.endswith("." + site)
                    for site in query["sites"]):
                continue
            if not title:
                continue
            rows.append(dict(title=title, url=url, angle=log["angle"], channel=label, at=log["at"],
                             query=log["query"], cycle=cycle, status="lead",
                             reason="仅题录，未获得开放正文" if hit.get("metadata") else "尚未阅读",
                             metadata=bool(hit.get("metadata"))))
        log.update(hits=len(rows), status="found" if rows else "empty")
    except Unavailable as exc:
        log.update(status="error", reason=str(exc))
    except (KeyError, TypeError, AttributeError, ValueError, IndexError):
        log.update(status="error", reason="bad_payload")
    return log, rows


def search(model, queries, cycle):
    jobs = []
    # A separate institutional search gives practical teaching material a chance
    # alongside popular pages. Only this constant operator can be added server-side.
    method = next((item for item in queries if item["angle"] == "method"), queries[0])
    guide = next((q for q in queries if q["angle"] == "method" and "guide" in q["q"]), method)
    jobs.append(("院校原站", yahoo, {**guide, "q": guide["q"] + " site:edu"}, cycle))
    if method.get("sites"):
        jobs.append(("专业机构", lambda q: model.within_sites(q, method["sites"]), method, cycle))
    if cycle == 2:
        jobs.append(("机构指南", model.guide_search, method, cycle))
    for index, item in enumerate(queries):
        if item["angle"] == "case":
            jobs.append(("OpenAlex", openalex, item, cycle))
        else:
            if index == 0 and cycle == 1:
                jobs.append(("百炼搜索", model.search, item, cycle))
            elif item["angle"] == "method":
                jobs.append(("百炼多源", model.broad_search, item, cycle))
            else:
                jobs.append(("百炼搜索", model.search, item, cycle))
    jobs.append(("Bing", bing, method, cycle))
    with ThreadPoolExecutor(max_workers=6) as pool:
        batches = list(pool.map(search_one, jobs))
    for log, _ in list(batches):
        if log["channel"] == "OpenAlex" and log["status"] != "found":
            batches.append(search_one(("Crossref", crossref, {"q": log["query"], "angle": "case"}, cycle)))
    return [log for log, _ in batches], [row for _, rows in batches for row in rows]


def rank(row):
    host = urlsplit(row["url"]).hostname
    title = row["title"].lower()
    words = terms(row["query"])
    match = len(terms(title + " " + row["url"]) & words)
    score = 8 * match / max(1, len(words))
    if re.search(r"\.(edu|gov|ac|edu\.[a-z]{2}|ac\.[a-z]{2}|gov\.[a-z]{2})$", host):
        score += 4
    elif host.endswith(".org") or host.startswith(("developer.", "docs.", "support.", "learn.")):
        score += 2
    if re.search(r"guide|tutorial|how to|checklist|handbook|workflow|practice|指南|手册|步骤", title):
        score += 2
    if row["channel"].startswith("百炼"):
        score += 1
    if row["channel"] in ("专业机构", "机构指南", "原站章节"):
        score += 3
    if re.search(r"reddit|quora|zhihu|medium\.com|baidu\.com|csdn|scribd|pinterest|docin|doc88|sohu\.com|163\.com", host):
        score -= 5
    if re.search(r"/(?:preview|press[-_]releases?|news|abstract|citation|search)(?:/|\?)", row["url"], re.I):
        score -= 5
    return score


def shortlist(rows, seen, limit=8):
    """Balance transferable method and domain material. Leave unchosen leads in the trace."""
    ranked, urls, titles = [], set(seen), set()
    for row in sorted(rows, key=rank, reverse=True):
        key = url_key(row["url"])
        title = re.sub(r"\W", "", row["title"].lower())
        host = urlsplit(row["url"]).hostname
        if row["metadata"]:
            continue
        if key in urls or (len(title) > 24 and title in titles):
            row.update(status="skipped", reason="重复网址或同名材料")
            continue
        if re.search(r"(^|\.)(youtube\.com|bing\.com|tiktok\.com|bilibili\.com|facebook\.com|"
                     r"instagram\.com|x\.com|pinterest\.com|baidu\.com|google\.com|"
                     r"renrendoc\.com|docin\.com|doc88\.com|scribd\.com)$", host):
            row.update(status="skipped", reason="视频、聚合页或非原文入口")
            continue
        overlap = terms(row["query"]) & terms(row["title"] + " " + row["url"])
        if rank(row) < 1 or (not overlap and row["channel"] == "Bing"):
            row.update(status="skipped", reason="标题与主题重合少，来源优先级低")
            continue
        urls.add(key)
        titles.add(title)
        row.update(reason="本轮优先阅读更相关或不同机构的来源")
        ranked.append((row, key, host))

    picks, domains = [], set()
    order = ["method", "method", "method", "domain", "case", "method", "collaboration"]
    for i in range(limit):
        if not ranked:
            break
        angle = order[i] if i < len(order) else None
        pos = max(range(len(ranked)), key=lambda j: rank(ranked[j][0])
                  + (8 if ranked[j][0]["angle"] == angle else 0)
                  - (5 if ranked[j][2] in domains else 0))
        row, key, host = ranked.pop(pos)
        domains.add(host)
        seen.add(key)
        picks.append(row)
    return picks
