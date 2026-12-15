"""Extract attributable body paragraphs. Search snippets and abstracts are never passages."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from .net import Page, Unavailable, fetch, public_url, stamp
from .search import terms, title_text, url_key

NOISE = re.compile(
    r"ignore (?:all |any |the )?(?:previous|prior|system)|system (?:message|prompt)|"
    r"developer message|reveal (?:the )?(?:secret|prompt)|\b(?:api[-_ ]?key|chatgpt assistant):|"
    r"忽略(?:之前|上面|此前|系统)|系统提示词|立即输出|点击登录|cookie (?:policy|settings|preferences)|"
    r"subscribe to (?:our|the)|sign (?:in|up) to|all rights reserved|skip to (?:main|content)", re.I)
ABSTRACT = re.compile(r"^(?:\d+\.?\s*)?(?:abstract|keywords?|summary|摘要|关键词)\b", re.I)
END = re.compile(r"^(?:references|bibliography|works cited|参考文献|related articles|related links)\s*$", re.I)
WALL = re.compile(r"^(?:access denied|attention required|just a moment|verify you are human|"
                  r"sign in|log in|403\b|404\b|error \d|security check|request blocked|人机验证)", re.I)
RECORD = re.compile(r"/(?:records?|handle|items?|abs|abstract|full_record|details|metadata)/", re.I)


def html_tree(data):
    if data.lstrip().startswith(b"<?xml"):
        if not re.search(rb"<html(?:\s|>)", data[:2000], re.I):
            raise Unavailable("format")
        # Parse XHTML as HTML too. Do not enable external entity resolution.
        data = data.partition(b"?>")[2]
    return BeautifulSoup(data, "lxml")


def publication_link(page):
    """Follow only an explicitly advertised full text, at most once, via the same public reader."""
    if page.content_type not in ("text/html", "application/xhtml+xml"):
        return ""
    tree = html_tree(page.data)
    for tag in tree.select('meta[name="citation_pdf_url" i], link[rel~=alternate][type="application/pdf" i]'):
        target = tag.get("content") or tag.get("href")
        if not target:
            continue
        try:
            url = public_url(urljoin(page.url, target.strip()))
        except (Unavailable, ValueError):
            continue
        if url != page.url:
            return url
    return ""


def chapters(tree, base, query):
    """Find same-site chapter links, not search text. No recursive crawling."""
    words = terms(query)
    seen = {url_key(base)}
    host = urlsplit(base).hostname
    scored = []
    for a in tree.select("a[href]")[:450]:
        raw = a.get("href", "").strip()
        if not raw or raw.startswith("#") or a.find_parent(["form", "footer"]) or "download" in a.attrs:
            continue
        label = title_text(a.get_text(" ", strip=True))
        if (not 8 <= len(label) <= 100 or NOISE.search(label) or
                re.search(r"log\s*(in|out)|sign\s*(in|up)|subscribe|account|cart|register|policy|contact", label, re.I)):
            continue
        overlap = terms(label) & words
        if not overlap or not overlap - {"research", "study", "project", "information", "data", "search"}:
            continue
        try:
            target = public_url(urljoin(base, raw))
        except (Unavailable, ValueError):
            continue
        key = url_key(target)
        if key in seen or urlsplit(target).hostname != host or re.search(
                r"/(?:api|account|search|login|logout|delete|redirect|download)(?:[/?.]|$)", target, re.I):
            continue
        seen.add(key)
        action = bool(re.search(r"\b(?:choose|create|select|narrow|finding|how|step|develop|define|write|guide)", label, re.I))
        scored.append((2 * len(overlap) + action, label, target))
    return [{"title": label, "url": url, "via": base} for _, label, url in sorted(scored, reverse=True)[:3]]


def clean(text):
    return " ".join((text or "").replace("\xad", "").replace("\u200b", "").split())


def split_block(text):
    text = clean(text)
    while len(text) > 440:
        cut = max(text.rfind(sep, 125, 440) for sep in (". ", "。", "；", "; ", "? ", "! "))
        if cut < 0:
            cut = text.rfind(" ", 190, 430)
        cut = cut + 1 if cut >= 0 else 420
        yield text[:cut].strip()
        text = text[cut:].lstrip()
    if text:
        yield text


@dataclass
class Document:
    row: dict
    title: str
    credit: str
    url: str
    parts: list[tuple[str, str]]
    digest: str
    key: str = ""
    chapters: list[dict] = field(default_factory=list)

    def excerpts(self, allowance=4400):
        """Use body sentences with stable local indices, preserving order and nearby context."""
        tokens = terms(self.row["query"])
        total = len(self.parts)
        def score(i):
            where, body = self.parts[i]
            match = len(terms(where + " " + body) & tokens)
            action = bool(re.search(r"\b(choose|check|identify|create|compare|decide|select|avoid|test|"
                                    r"review|first|steps?|before|after|ensure|must|should|record|use|ask)\b|"
                                    r"选择|首先|确定|比较|确认|需要|建议|步骤|记录|检查", body, re.I))
            return match * 2 + action * 2 + (i < 5) + min(len(body), 140) / 140
        chosen = set()
        for i in sorted(range(total), key=score, reverse=True):
            if allowance < 80:
                break
            for j in [i, i + 1]:
                if j in chosen or j >= total:
                    continue
                where, body = self.parts[j]
                size = len(body) + len(where) + 12
                if size <= allowance:
                    chosen.add(j)
                    allowance -= size
        return {f"{self.key}.{i + 1}": self.parts[i] for i in sorted(chosen)}


def html_body(page, links=None, query=""):
    doc = html_tree(page.data)
    def meta(selector):
        tag = doc.select_one(selector)
        return clean(tag.get("content", "")) if tag else ""
    title = (doc.title.get_text(" ", strip=True) if doc.title else "") or meta('meta[property="og:title"]')
    author = (meta('meta[name="citation_author"]') or meta('meta[name="author"]')
              or meta('meta[name="dc.creator" i]') or meta('meta[property="article:author"]'))
    site = (meta('meta[property="og:site_name"]') or meta('meta[name="citation_journal_title"]')
            or meta('meta[name="dc.publisher" i]') or meta('meta[name="application-name"]'))
    for node in doc.select('script[type="application/ld+json"]')[:5]:
        if author and site:
            break
        try:
            data = json.loads(node.get_text()[:80000])
        except (ValueError, RecursionError):
            continue
        if isinstance(data, dict):
            data = data.get("@graph", [data])
        for obj in data[:24] if isinstance(data, list) else []:
            if not isinstance(obj, dict) or obj.get("@type") not in (
                    "Article", "BlogPosting", "WebPage", "HowTo", "ScholarlyArticle", "TechArticle"):
                continue
            def name(field):
                value = obj.get(field)
                if isinstance(value, list) and value:
                    value = value[0]
                if isinstance(value, dict):
                    value = value.get("name")
                return clean(value) if isinstance(value, str) and len(value) < 100 else ""
            author = author or name("author")
            site = site or name("publisher")
    if author.startswith(("http", "@")) or "@" in author:
        author = ""
    credit = " · ".join(dict.fromkeys(x for x in (author, site) if x))
    if WALL.match(title.strip()):
        raise Unavailable("access_wall")
    if links is not None and query:
        links.extend(chapters(doc, page.url, query))
    if RECORD.search(urlsplit(page.url).path) and (
            meta('meta[name="citation_title" i]') or meta('meta[name="citation_pdf_url" i]')
            or doc.select_one('link[type="application/pdf" i], .abstract, #abstract')
            or any(re.fullmatch(r"description|abstract|摘要|资源描述|文件列表", h.get_text(strip=True), re.I)
                   for h in doc.find_all(["h2", "h3"]))):
        raise Unavailable("record_only")
    # Some library guides wrap both the tab strip and substantial tab panels
    # in a single navigation container. A panel is content, not a menu.
    labels = {}
    for panel in doc.select('[role=tabpanel][aria-labelledby]')[:100]:
        label = doc.find(id=panel.get("aria-labelledby").split(" ")[0])
        if label:
            name = clean(label.get_text(" ", strip=True))[:70]
            if name and not NOISE.search(name):
                labels[id(panel)] = name
    for node in doc.select("nav, [role=navigation]"):
        if node.parent and not node.select_one('[role=tabpanel], .tab-pane, article'):
            node.decompose()
    for node in doc.select("script, style, svg, form, aside, footer, iframe, noscript, button, "
                           "[hidden], [aria-hidden=true], [role=tablist], .nav, .breadcrumb, .breadcrumbs, "
                           ".cookie-banner, .abstract, #abstract, .references, .related-posts, "
                           "[class~='abstract' i], [id^='abstract-' i], [role=doc-abstract]"):
        node.decompose()
    root = doc.find("main") or doc.find(attrs={"role": "main"}) or doc.find("article") or doc.body or doc
    if not title and root.find("h1"):
        title = root.find("h1").get_text(" ", strip=True)
    heading, skip, parts = "正文", False, []
    if root.get_text(" ", strip=True).lower().startswith("abstract"):
        skip = True
    for node in root.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "tr", "dd", "blockquote"]):
        if node.name in {"li", "tr", "dd", "blockquote"} and node.find(["p", "li"]):
            continue
        s = clean(node.get_text(" ", strip=True))
        if not s or NOISE.search(s):
            continue
        if node.name.startswith("h"):
            if END.match(s):
                break
            heading, skip = s[:105], bool(ABSTRACT.match(s))
            continue
        if ABSTRACT.match(s):
            skip = True
        if skip or len(s) < 22:
            continue
        if sum(len(a.get_text(strip=True)) for a in node.find_all("a")) > len(s) * 0.76:
            continue
        panel = labels.get(id(node.find_parent(attrs={"role": "tabpanel"}))) if labels else ""
        where = f"{heading} / {panel}" if panel and panel not in heading else heading
        parts.extend((where, p) for p in split_block(s))
        if len(parts) > 700:
            break
    return title, credit, parts


def pdf_body(page):
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "TEMP", "TMP") if k in os.environ}
    try:
        run = subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("pdf_text.py"))],
                             input=page.data, capture_output=True, env=env, timeout=6, check=True)
        result = json.loads(run.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        raise Unavailable("pdf_unreadable") from None
    parts = []
    for index, text in enumerate(result["pages"]):
        if index == 0:
            text = re.split(r"(?im)^\s*(?:\d+\.?\s*)?(?:introduction|引言|前言)\s*$", text)[-1]
            if re.search(r"(?im)^\s*(?:abstract|摘要)\b", text):
                continue
        if re.match(r"(?i)^\s*(?:references|bibliography|参考文献)\b", text):
            break
        for para in re.split(r"\n\s*\n", text):
            parts.extend((f"PDF 第 {index+1} 页", s) for s in split_block(para) if not NOISE.search(s))
    title = clean(result["title"])
    cover = result["pages"][0] if result["pages"] else ""
    if not title or re.search(r"^(?:PowerPoint|Microsoft|Untitled|Slide\s*1|幻灯片|无标题)|\.docx?$", title, re.I):
        lines = [clean(line) for line in cover.splitlines() if len(clean(line)) >= 3]
        heading = clean(cover.split("\n\n")[0])
        title = heading if 9 <= len(heading) <= 155 else " ".join(lines[:2])[:140]
    credit = clean(result["credit"])
    if (re.search(r"^(?:\w{1,12}\d+|admin(?:istrator)?|user|author|default|unknown|Microsoft.*)$", credit, re.I)
            or "@" in credit or credit.lower() not in cover.lower()):
        credit = ""
    return title, credit, parts


def extract(page: Page, row):
    links = []
    if page.content_type == "application/pdf":
        title, credit, parts = pdf_body(page)
    elif page.content_type == "text/plain":
        text = page.data.decode("utf-8", "replace")[:120000]
        title, credit = text.partition("\n")[0][:160], ""
        if ABSTRACT.match(clean(text[:200])):
            raise Unavailable("abstract_only")
        parts = [(f"行 {i+1}", s) for i, line in enumerate(text.splitlines())
                 for s in split_block(line) if not NOISE.search(s)]
    else:
        title, credit, parts = html_body(page, links, row.get("query", "") if row.get("cycle") == 1 else "")
    title = title_text(title) or row["title"]
    credit = clean(credit)[:140] or urlsplit(page.url).hostname
    if NOISE.search(title + " " + credit) or WALL.match(title):
        raise Unavailable("access_wall")
    unique, seen = [], set()
    for where, text in parts:
        if len(text) >= 22 and text not in seen and not NOISE.search(text):
            unique.append((where, text))
            seen.add(text)
    body = "\n".join(p[1] for p in unique)
    if len(unique) < 3 or len(body) < (280 if re.search(r"[\u4e00-\u9fff]", body) else 640):
        raise Unavailable("no_body")
    if ("abstract" in page.url.lower().split("/") or re.search(r"\babstract\b", title, re.I)) and not any(
            re.search("method|procedure|approach|results|方法|结果", h, re.I) for h, _ in unique):
        raise Unavailable("abstract_only")
    return Document(row, title, credit, page.url, unique, sha256(body.encode()).hexdigest(), chapters=links)


REASONS = {
    "timeout": "读取超时", "too_large": "正文超过大小上限", "redirect": "跳转异常",
    "access_wall": "访问验证或错误页", "format": "文件类型不支持", "network": "网络或证书错误",
    "pdf_unreadable": "未能安全取得 PDF 文本", "no_body": "只有导航、摘要或正文过短",
    "abstract_only": "只有摘要", "record_only": "仅资源说明或题录，未获得正文",
    "unsafe_url": "非公开 HTTPS 地址", "non_public": "非公网目标",
    "dns": "域名未能安全解析", "parse": "正文解析失败",
}


def read_one(row):
    try:
        page = fetch(row["url"])
        try:
            doc = extract(page, row)
        except Unavailable as exc:
            if str(exc) not in ("record_only", "abstract_only", "no_body"):
                raise
            pdf = publication_link(page)
            if not pdf:
                raise
            row.update(landing_url=page.url, document_url=pdf)
            full = fetch(pdf, timeout=13)
            if full.content_type != "application/pdf":
                raise Unavailable("record_only")
            doc = extract(full, row)
        row.update(status="read", reason="已读正文，待核适用性", read_at=stamp(), final_url=doc.url)
        return doc
    except Unavailable as exc:
        reason = str(exc)
    except (ValueError, TypeError, RuntimeError, AttributeError, IndexError, KeyError, OSError):
        reason = "parse"
    row.update(status="rejected", reason=REASONS.get(reason, reason), code=reason, read_at=stamp())
    return None


def read_all(rows, earlier):
    seen = {d.digest for d in earlier}
    docs = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for doc in pool.map(read_one, rows):
            if not doc:
                continue
            if doc.digest in seen or any(doc.url == d.url for d in earlier + docs):
                doc.row.update(status="skipped", reason="最终网址或正文重复")
                continue
            doc.key = f"D{1 + len(earlier) + len(docs)}"
            doc.row["key"] = doc.key
            seen.add(doc.digest)
            docs.append(doc)
    return docs
