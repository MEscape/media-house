import sys
from pypdf import PdfReader
for p in sys.argv[1:]:
    r = PdfReader(p)
    print("==", p, len(r.pages), "pages")
    for i, pg in enumerate(r.pages, 1):
        t = (pg.extract_text() or "")
        print(f"-- page {i}: {len(t)} chars; feuerwerk={'euerwerk' in t}; silvester={'ilvester' in t}")
        if 'euerwerk' in t or 'ilvester' in t: print(t[:1500])
