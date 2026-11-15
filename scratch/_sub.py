"""Usage: python sub.py FILE  (reads pairs from stdin JSON: [[old,new],...]); keeps CRLF."""
import json, sys
path = sys.argv[1]
raw = open(path, encoding="utf-8", newline="").read()
crlf = "\r\n" in raw
text = raw.replace("\r\n", "\n")
for old, new in json.load(sys.stdin):
    if old not in text:
        sys.exit(f"NOT FOUND in {path}: {old[:80]!r}")
    text = text.replace(old, new, 1)
open(path, "w", encoding="utf-8", newline="").write(text.replace("\n", "\r\n") if crlf else text)
print("ok", path, "crlf" if crlf else "lf")
