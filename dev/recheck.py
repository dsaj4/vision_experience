"""Read the selected URLs again and check literal passages. This does not judge meaning."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from visiontree.net import fetch, Unavailable  # noqa: E402
from visiontree.reader import extract  # noqa: E402


def verify_source(pair):
    result, source = pair
    try:
        doc = extract(fetch(source["url"]), source)
    except Unavailable as exc:
        return {"key": source["key"], "url": source["url"], "error": str(exc)}
    texts = []
    for point in result["evidence"]:
        if point["source"] != source["key"] or not point["used"]:
            continue
        hit = next(((section, text) for section, text in doc.parts if point["quote"] in text), None)
        texts.append({"ref": point["ref"], "literal": bool(hit),
                      "same_section": bool(hit and hit[0] == point["where"])})
    return {"key": source["key"], "url": source["url"], "same_hash": source["sha256"] == doc.digest,
            "passages": texts}


def recheck(result):
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(verify_source, [(result, s) for s in result["sources"]
                                             if s["used"] and s["origin"] == "live"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    for path in args.files:
        report = recheck(json.loads(path.read_text("utf-8")))
        print(path.name, json.dumps(report, ensure_ascii=False), flush=True)
