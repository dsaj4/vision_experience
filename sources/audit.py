"""Check short source anchors against the original snapshots, offline."""
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from handoff.extract import anchors, check_refs, normalize


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def ledger(name):
    with (ROOT / "sources" / name).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    records = {r["方法"]: r for r in rows}
    if len(records) != len(rows):
        raise ValueError(f"{name} 有重复编号")
    return records


def text(raw, row):
    if row["文件类型"] == "pdf":
        import fitz
        with fitz.open(stream=raw, filetype="pdf") as doc:
            return "\n".join(p.get_text() for p in doc)
    from bs4 import BeautifulSoup
    from sources.download import clean
    article = clean(raw, row["方法"], row["原文链接"])
    return BeautifulSoup(article, "lxml").get_text(" ", strip=True)


def audit():
    methods = json.loads((ROOT / "handoff/dataset.json").read_text(encoding="utf-8"))["methods"]
    manual = ledger("人工定位.csv")
    originals = ledger("原文索引.csv")
    excerpts = json.loads((ROOT / "handoff/excerpts.json").read_text(encoding="utf-8"))
    if set(excerpts) != set(methods):
        raise ValueError("展示页摘录与方法编号不一致")
    if set(methods) != set(originals) or not set(manual) <= set(methods):
        raise ValueError("方法与原文清单不一致")
    found = images = 0
    errors = []
    for key, m in methods.items():
        row, s = originals[key], m["summary"]
        try:
            p = ROOT / "sources/local/originals" / f"{key}.{row['文件类型']}"
            raw = p.read_bytes()
            if m["source"]["id"] != row["材料ID"] or m["source"]["url"] != row["原文链接"]:
                raise ValueError("原文编号或网址不一致")
            if digest(raw) != row["SHA256"]:
                raise ValueError("原件已变更，请复核版本")
            n = len(anchors(s))
            quote = excerpts[key][1]
            if key in manual:
                if quote not in {a["find"] for a in anchors(s)}:
                    raise ValueError("展示页摘录未在人工核读记录中")
                note = manual[key]
                fingerprint = digest(json.dumps(anchors(s), ensure_ascii=False, sort_keys=True).encode())
                if (note["材料ID"], note["原件SHA256"], note["关系SHA256"]) != (
                        row["材料ID"], digest(raw), fingerprint) or not note["核对记录"].strip():
                    raise ValueError("原件或关系有变，请重新看原页并更新核对记录")
                print(f"{key}　{n} 条按原页图像核对　{note['核对记录']}")
                images += n
            else:
                source = text(raw, row)
                check_refs(s, source)
                if normalize(quote).replace(" ", "") not in normalize(source).replace(" ", ""):
                    raise ValueError("原文找不到展示页摘录")
                found += n
        except (ValueError, OSError) as exc:
            errors.append(f"{key}　{exc}")
    if errors:
        raise ValueError("\n".join(errors))
    print(f"{len(methods)} 份原件哈希一致。正文检出 {found} 条查找短语，另有 {images} 条图像核读记录。")
    print(f"展示页的 {len(excerpts)} 条摘录与正文或人工核读记录一致。")
    print("短语命中不代表语义正确。位置、条件和关系方向仍需读原文判断。")


if __name__ == "__main__":
    try:
        audit()
    except ImportError as exc:
        sys.exit(f"请先安装 sources/requirements.txt 和 PyMuPDF。{exc}")
    except ValueError as exc:
        sys.exit(str(exc))
