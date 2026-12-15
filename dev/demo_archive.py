"""Project the approved public Chrome recordings onto an offline, read-only demo.

This is an optional maintenance command. Packing the page never opens dev/local,
starts the model or changes the reviewed catalog.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "dev/local"
CASES = ROOT / "dev/cases.json"
PUBLIC = ROOT / "handoff/replays.json"
RUNS = {"dev-000e": "000e9d3", "round-89b": "89b596c", "retest": "5f7c0ad"}
# The only inputs outside cases.json are the public follow-ups below.
MULTI = {
    "topic-rounds": ("round-89b", ["paper-start", "补充一下，我指的是人口增长，不是经济增长。只打算用公开可查的地方志资料。"]),
    "web-rounds": ("retest", ["website-scope", "website-consent", "现在改一下，不能上传素材，也不能公开发布，只能做本地版本。"]),
    "talk-rounds": ("retest", ["slides-conflict", "现在证据已核清，任务和分母一致。试点建议也已确定，试讲仍超时，想压缩时长。"]),
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def just(data, *keys):
    return {k: data[k] for k in keys}


def locator(quote):
    """Prefer a short, distinctive sequence over an introductory phrase."""
    lead = quote.split("(", 1)[0].strip()
    words = (lead if len(lead.split()) >= 4 else quote).split()
    parts = [words[i:i+6] for i in range(max(1, len(words)-5))]
    return " ".join(max(parts, key=lambda p: sum(map(len, p)) + min(len(p[-1]), 5)))


def slim(result, report, user):
    trace = result["trace"]
    assert trace["mode"] == "live" and report["status"] == result["status"]
    start = datetime.fromisoformat(trace["started_at"])
    stages = [[s["name"], int((datetime.fromisoformat(s["at"]) - start).total_seconds())]
              for s in trace["stages"]]
    # Only the public search strings, channel names and numeric counts are kept.
    searches = [just(log, "cycle", "channel", "query", "status", "hits")
                for log in trace["searches"] if log["channel"] != "原站章节"]
    route = result["method"]
    item = dict(input=user, status=result["status"], notice=result["notice"],
                trace=dict(started=trace["started_at"], seconds=trace["seconds"], stages=stages,
                           network=trace["network"], searches=searches,
                           read=sum(bool(row.get("key")) for row in trace["leads"]),
                           rejected=sum(row["status"] == "rejected" for row in trace["leads"]),
                           verified=sum(row["status"] == "verified" for row in trace["leads"])))
    if not route:
        assert not result["agent"]
        return item
    item.update(primary=route["primary"], name=route["name"])
    assert item["primary"] == report["primary"]
    # Reviewed cards are already public and ship as part of the offline library.
    if item["primary"] == trace["library"].get("id"):
        return item
    used = [s for s in result["sources"] if s["used"]]
    assert all(s["origin"] == "live" for s in used)
    item["sources"] = []
    for s in used:
        url = urlsplit(s["url"])
        assert url.scheme == "https" and url.hostname and not url.username and not url.fragment
        assert not url.query or re.fullmatch(r"g=\d{1,10}&p=\d{1,10}", url.query)
        check, = [c for c in report["recheck"] if c["key"] == s["key"]]
        ok = (check.get("same_hash") and check.get("passages")
              and all(p["literal"] and p["same_section"] for p in check["passages"]))
        item["sources"].append({**just(s, "key", "role", "title", "credit", "url", "read_at"),
                                "recheck": "matched" if ok else check.get("error", "changed")})
    points = {p["ref"]: p for p in result["evidence"] if p["used"]}
    item["steps"] = []
    for step in route["steps"]:
        ref, = step["refs"]
        p = points[ref]
        assert p["kind"] == "method" and p.get("checked")
        # A short literal locator, never the paragraph, source file, or full response.
        item["steps"].append({**just(p, "ref", "source", "where"), "quote": locator(p["quote"])})
    item["first"] = just(result["agent"]["first_output"], "name", "fields")
    return item


def project():
    context = {r["id"]: r["context"] for r in read(CASES)}
    records = {}
    series = {k: ("dev-000e", [k]) for k in context}
    for name, (run, turns) in {**series, **MULTI}.items():
        folder = SOURCE / run
        manifest = read(folder / "run.json")
        assert (manifest["mode"], manifest["browser"], manifest["dirty"]) == ("live", "chrome", False)
        assert manifest["version"].startswith(RUNS[run])
        rows = [r for r in read(folder / "summary.json") if r["id"] == name]
        assert len(rows) == len(turns)
        captured = []
        for number, user in enumerate(turns, 1):
            report, = [r for r in rows if r["turn"] == number]
            data = read(folder / name / f"{number}.json")
            captured.append(slim(data, report, context.get(user, user)))
        records[name] = {"version": RUNS[run], "turns": captured}
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare the recordings without writing")
    options = parser.parse_args()
    snapshot = project()
    if options.check:
        if read(PUBLIC) != snapshot:
            raise SystemExit("Published replay data differs from the Chrome records")
    else:
        PUBLIC.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(len(snapshot), "conversations,", sum(len(s["turns"]) for s in snapshot.values()), "turns")
