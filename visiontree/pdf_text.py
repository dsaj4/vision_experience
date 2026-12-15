"""Read public PDF text in a short-lived child. Never render, execute actions or open links."""
import json
import sys


def main():
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pymupdf.TOOLS.mupdf_display_warnings(False)
    raw = sys.stdin.buffer.read(3 * 1024 * 1024 + 1)
    if not raw.startswith(b"%PDF") or len(raw) > 3 * 1024 * 1024:
        return 1
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        if doc.needs_pass or not doc.page_count:
            return 1
        pages = [doc[i].get_text("text", sort=True)[:8000] for i in range(min(24, doc.page_count))]
        info = {"title": (doc.metadata.get("title") or "")[:170],
                "credit": (doc.metadata.get("author") or "")[:120], "pages": pages}
    sys.stdout.buffer.write(json.dumps(info, ensure_ascii=False).encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
