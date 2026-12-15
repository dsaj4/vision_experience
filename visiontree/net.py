"""Bounded TLS for fixed providers and IP-pinned reads of untrusted search hits."""
import ipaddress
import json
import os
import re
import socket
import time
from dataclasses import dataclass
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

import certifi
import requests
import urllib3

AGENT = "VisionTree/0.6 (public methods reader)"
REDIRECTS = {301, 302, 303, 307, 308}
MAX_BODY = 3 * 1024 * 1024
MAX_HOPS = 3
PROVIDERS = {
    "dashscope.aliyuncs.com", "www.bing.com", "api.openalex.org", "api.crossref.org",
    "dns.google", "cloudflare-dns.com", "dns.alidns.com", "search.yahoo.co.jp",
}


class Unavailable(Exception):
    """Only controlled reason codes cross the network/UI boundary."""


def stamp():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def remaining(deadline, cap):
    seconds = min(cap, deadline - time.monotonic())
    if seconds <= 0:
        raise Unavailable("timeout")
    return seconds


def check_length(headers, limit):
    value = headers.get("Content-Length", "")
    if value and (not value.isdecimal() or len(value) > 12 or int(value) > limit):
        raise Unavailable("too_large")


def collect(chunks, deadline, limit):
    data = bytearray()
    for chunk in chunks:
        remaining(deadline, 1)
        if len(data) + len(chunk) > limit:
            raise Unavailable("too_large")
        data.extend(chunk)
    return bytes(data)


def provider(url, *, params=None, payload=None, auth=None, timeout=10, limit=1_600_000,
             accept="application/json"):
    """Credentials only go to the fixed model origin. Never follow an API redirect."""
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc not in PROVIDERS
            or auth and parsed.netloc != "dashscope.aliyuncs.com"):
        raise Unavailable("provider")
    deadline = time.monotonic() + timeout
    headers = {"User-Agent": AGENT, "Accept": accept, "Accept-Encoding": "identity"}
    if auth:
        headers["Authorization"] = "Bearer " + auth
    try:
        with requests.Session() as session:
            session.trust_env = False  # No .netrc credentials.
            session.proxies = requests.utils.get_environ_proxies(url)
            with session.request("POST" if payload else "GET", url, params=params, json=payload,
                                 headers=headers, stream=True, timeout=(min(timeout, 5), timeout),
                                 allow_redirects=False) as response:
                if response.status_code != 200:
                    raise Unavailable(f"http_{response.status_code}")
                check_length(response.headers, limit)
                raw = collect(response.iter_content(16384), deadline, limit)
        return raw if accept == "text/html" else json.loads(raw)
    except requests.Timeout:
        raise Unavailable("timeout") from None
    except (requests.RequestException, OSError):
        raise Unavailable("network") from None
    except (ValueError, RecursionError):
        raise Unavailable("bad_payload") from None


def public_url(url):
    """Reject ambiguous URLs, userinfo, IP literals, internal names and non-TLS ports."""
    if (not isinstance(url, str) or len(url) > 1800
            or re.search(r"[\x00-\x20\x7f\\]", url)):
        raise Unavailable("unsafe_url")
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").encode("idna").decode("ascii").lower()
        if (parts.scheme != "https" or parts.username is not None or parts.port not in (None, 443)
                or len(host) > 253 or not re.fullmatch(
                    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}", host)
                or host.endswith((".localhost", ".local", ".internal", ".home", ".lan",
                                  ".invalid", ".test", ".example", ".arpa", ".onion"))
                or re.search(r"(?:^|&)(?:token|auth|signature|api[_-]?key|x-amz-[\w-]+)=",
                             parts.query, re.I)):
            raise Unavailable("unsafe_url")
        path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
        query = quote(parts.query, safe="/%?:@!$&'()*+,;=-._~")
        return urlunsplit(("https", host, path, query, ""))
    except (ValueError, UnicodeError):
        raise Unavailable("unsafe_url") from None


def checked_ips(values):
    try:
        ips = [ipaddress.ip_address(v) for v in dict.fromkeys(values)]
    except ValueError:
        raise Unavailable("dns") from None
    if not ips:
        raise Unavailable("dns")
    if any(ip.version != 4 or not ip.is_global or ip.is_multicast or ip.is_reserved for ip in ips):
        raise Unavailable("non_public")
    return [str(ip) for ip in ips]


def resolve(host, deadline):
    try:
        values = [r[4][0] for r in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)]
    except OSError:
        values = []
    # Some desktop proxies use only this benchmark range for synthetic DNS replies.
    # Never connect to these addresses. Obtain real A records, then pin a public IP.
    if values and not all(ipaddress.ip_address(v) in ipaddress.ip_network("198.18.0.0/15")
                          for v in values):
        return checked_ips(values)
    for endpoint in ("https://dns.google/resolve", "https://dns.alidns.com/resolve",
                     "https://cloudflare-dns.com/dns-query"):
        try:
            response = provider(endpoint, params={"name": host, "type": "A"},
                                accept="application/dns-json", limit=65536,
                                timeout=remaining(deadline, 3))
            values = [r["data"] for r in response.get("Answer", []) if r["type"] == 1]
        except (Unavailable, KeyError, AttributeError, TypeError):
            continue
        if values:
            return checked_ips(values)
    raise Unavailable("dns")


@dataclass(frozen=True)
class Page:
    url: str
    content_type: str
    data: bytes


def page_type(url, header):
    types = {part.split(";")[0].strip().lower() for part in header.split(",")}
    if len(types) == 1:
        value = types.pop()
        if value in {"text/html", "application/xhtml+xml", "text/plain", "application/pdf"}:
            return value
        if value == "application/octet-stream" and urlsplit(url).path.lower().endswith(".pdf"):
            return "application/pdf"
    raise Unavailable("format")


def page_from_bytes(url, kind, raw):
    if kind == "application/pdf" and not re.match(rb"%PDF-[12]\.[0-9]", raw[:10]):
        raise Unavailable("format")
    return Page(url, kind, raw)


def read_ip(url, ip, deadline):
    host = urlsplit(url).hostname
    tls = dict(server_hostname=host, assert_hostname=host, cert_reqs="CERT_REQUIRED",
               ca_certs=certifi.where(), maxsize=1)
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    manager = (urllib3.ProxyManager(proxy, **tls) if proxy else urllib3.PoolManager(**tls))
    pinned = urlsplit(url)._replace(netloc=ip).geturl()
    headers = {"Host": host, "User-Agent": AGENT, "Accept-Encoding": "identity",
               "Accept": "text/html,application/xhtml+xml,application/pdf,text/plain"}
    try:
        timeout = urllib3.Timeout(connect=remaining(deadline, 4), read=remaining(deadline, 11),
                                  total=remaining(deadline, 13))
        with manager.request("GET", pinned, headers=headers, retries=False, redirect=False,
                             preload_content=False, timeout=timeout) as response:
            if response.status in REDIRECTS:
                location = response.headers.get("Location")
                if not location:
                    raise Unavailable("redirect")
                return public_url(urljoin(url, location))
            if response.status != 200:
                raise Unavailable(f"http_{response.status}")
            content_type = page_type(url, response.headers.get("Content-Type", ""))
            check_length(response.headers, MAX_BODY)
            raw = collect(response.stream(16384, decode_content=True), deadline, MAX_BODY)
            return page_from_bytes(url, content_type, raw)
    except urllib3.exceptions.TimeoutError:
        raise Unavailable("timeout") from None
    except (urllib3.exceptions.HTTPError, OSError, ValueError):
        raise Unavailable("network") from None
    finally:
        manager.clear()


def fetch(url, timeout=13):
    deadline = time.monotonic() + timeout
    seen = set()
    for _ in range(MAX_HOPS + 1):
        url = public_url(url)
        if url in seen:
            raise Unavailable("redirect")
        seen.add(url)
        ips = resolve(urlsplit(url).hostname, deadline)
        try:
            page = read_ip(url, ips[0], deadline)
        except Unavailable as exc:
            if str(exc) != "network" or len(ips) == 1:
                raise
            page = read_ip(url, ips[1], deadline)
        if isinstance(page, Page):
            return page
        url = page
    raise Unavailable("redirect")
