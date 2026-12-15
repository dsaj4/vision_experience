"""Inspect real outbound prepared requests during a PUBLIC test. Never log headers or model bodies."""
from contextlib import contextmanager
import json
from urllib.parse import parse_qs, unquote, urlsplit
from unittest.mock import patch

import requests


@contextmanager
def observe(records, blocked=()):
    from visiontree import net
    send = requests.Session.send
    read_ip = net.read_ip

    def check(*texts):
        if any(s.casefold() in text.casefold() for s in blocked for text in texts):
            records.append(["blocked"])
            raise AssertionError("A private marker reached the network boundary")

    def inspect_public_url(url, ip, deadline):
        check(unquote(url))
        return read_ip(url, ip, deadline)

    def inspect(session, req, **kwargs):
        url = urlsplit(req.url)
        raw = req.body or b""
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        data = json.loads(raw) if raw else {}
        serialized = json.dumps(data, ensure_ascii=False)
        check(serialized, unquote(req.url))
        if "search_options" in data.get("parameters", {}):
            words = data["input"]["messages"][0]["content"]
            records.append([url.hostname, words[0]["text"] if isinstance(words, list) else words])
        elif data.get("messages"):
            records.append([url.hostname, "model", len(serialized)])
        elif url.hostname not in ("dns.google", "dns.alidns.com", "cloudflare-dns.com"):
            args = parse_qs(url.query)
            records.append([url.hostname, *(args[k][0] for k in ("p", "q", "search", "query.title") if k in args)])
        return send(session, req, **kwargs)

    with patch.object(requests.Session, "send", inspect), patch.object(net, "read_ip", inspect_public_url):
        yield
