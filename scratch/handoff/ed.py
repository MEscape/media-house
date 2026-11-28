"""Exact-string replace that keeps a file's line endings (the repo mixes CRLF and LF)."""
import sys
def sub(path, old, new, count=1):
    raw = open(path, "r", encoding="utf-8", newline="").read()
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    n = text.count(old)
    if n != count:
        raise SystemExit(f"{path}: expected {count} match(es), found {n} for: {old[:70]!r}")
    text = text.replace(old, new)
    if crlf:
        text = text.replace("\n", "\r\n")
    open(path, "w", encoding="utf-8", newline="").write(text)
    print("ok", path.split("/")[-1], old[:50].replace("\n", " "))
