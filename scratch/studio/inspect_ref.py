import sys
from pathlib import Path
from media_house.modules.thumbnail_design.infrastructure.studio_renderer import StudioThumbnailRenderer
r = StudioThumbnailRenderer()
for p in sys.argv[1:]:
    m = r.inspect(Path(p))
    print(p, {k: round(v, 3) for k, v in m.items() if not k.startswith("cell")})
    print(" detail", [round(m[f"cell:{a}{b}:detail"], 2) for a in range(3) for b in range(4)])
    print(" colour", [round(m[f"cell:{a}{b}:colour"], 2) for a in range(3) for b in range(4)])
