import sys; sys.path.insert(0, "scratch/handoff")
from ed import sub
R = "src/media_house/modules/resolve_adapter/"
h = R+"domain/handoff.py"
raw = open(h, encoding="utf-8").read()
start = raw.index("#: Roles whose tracks are locked on delivery")
end = raw.index("#: Picture and its own sound")
raw = raw[:start] + raw[end:]
start = raw.index("def color_for(role")
end = raw.index("def _live_by_element")
raw = raw[:start] + raw[end:]
raw = raw.replace("from media_house.modules.resolve_adapter.domain.live import", "from media_house.modules.resolve_adapter.domain.live import", 1)
raw = raw.replace('''def locked_role_set(roles: Sequence[str]) -> frozenset[str]:
    return frozenset(r.strip().lower() for r in roles if r.strip())
''', "")
raw = raw.replace("from collections.abc import Sequence\n\n", "")
open(h, "w", encoding="utf-8", newline="\n").write(raw.rstrip() + "\n")
sub(R+"domain/translate.py", "from media_house.modules.resolve_adapter.domain.capabilities import CapabilityMatrix\n",
    "from media_house.modules.resolve_adapter.domain.appearance import color_for, readable_name\nfrom media_house.modules.resolve_adapter.domain.capabilities import CapabilityMatrix\n")
