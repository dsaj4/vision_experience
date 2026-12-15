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
    result, source, inspect = pair
    try:
        doc = extract(fetch(source["url"]), source)
    except Unavailable as exc:
        return {"key": source["key"], "url": source["url"], "error": str(exc)}
    texts = []
    for point in result["evidence"]:
        if point["source"] != source["key"] or not point["used"]:
            continue
        indices = [i for i, (_, text) in enumerate(doc.parts) if point["quote"] in text]
        same = [i for i in indices if doc.parts[i][0] == point["where"]]
        check = {"ref": point["ref"], "literal": bool(indices), "same_section": bool(same)}
        if inspect and indices:
            i = (same or indices)[0]
            check.update(section=doc.parts[i][0], paragraph=doc.parts[i][1], claim=point["claim"])
        texts.append(check)
    return {"key": source["key"], "url": source["url"], "same_hash": source["sha256"] == doc.digest,
            "passages": texts}


def recheck(result, inspect=False):
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(verify_source, [(result, s, inspect) for s in result["sources"]
                                             if s["used"] and s["origin"] == "live"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--inspect", action="store_true",
                        help="Locally compare claims with the matching public paragraphs. Do not commit the output.")
    args = parser.parse_args()
    for path in args.files:
        report = recheck(json.loads(path.read_text("utf-8")), args.inspect)
        print(path.parent.name, path.name, json.dumps(report, ensure_ascii=False), flush=True)
