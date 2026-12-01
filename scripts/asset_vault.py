"""The asset vault from the command line: keep assets for reuse across projects, find them, and
let Media House recommend which files of a project deserve a place.

    uv run python scripts/asset_vault.py list [--kind packshot] [--text "golden phoenix"]
    uv run python scripts/asset_vault.py search --entity "Golden Phoenix" --era previous
    uv run python scripts/asset_vault.py add FILE --kind logo --entity "ALDI Süd" [--brand ALDI]
        [--era 2026/27] [--alias "ALDI"] [--tag fireworks] [--licence "..."] [--commercial yes]
    uv run python scripts/asset_vault.py recommend PROJECT_DIR [--script S.md] [--season 2026/27]
        [--accept] [--min 0.55]
    uv run python scripts/asset_vault.py fetch URL --entity "Gaoo Hammer Single Shots" [--start 12 --end 18]
        [--alias "Gaohammer"] [--tag explosion]     # third-party clip: fetched, cut, kept with its credit
    uv run python scripts/asset_vault.py sync --home H      # tag every entry into a home's library
    uv run python scripts/asset_vault.py remove KEY

The vault folder is ``~/Documents/MediaHouseAssets/library`` (setting ``library.vault_dir``).
Files are copied in; nothing in a project folder is moved or changed. Exit codes: 0 ok, 1 a
file failed, 2 bad arguments.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from media_house.bootstrap.application import Application, StartupOptions
from media_house.modules.media_library.application.contracts import (
    AddToVault,
    AssetVault,
    VaultKind,
    VaultQuery,
)
from media_house.shared.configuration import Environment
from media_house.shared.errors import Err

DEFAULT_HOME = Path.home() / ".media_house_scratch" / "pipeline"


def _bool(text: str) -> bool | None:
    t = text.casefold()
    if t in {"yes", "true", "ja", "1"}:
        return True
    if t in {"no", "false", "nein", "0"}:
        return False
    return None


def main(argv: Sequence[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    p = argparse.ArgumentParser(description="Media House asset vault")
    p.add_argument("--home", type=Path, default=DEFAULT_HOME, help="application home")
    sub = p.add_subparsers(dest="cmd", required=True)
    kinds = [k.value for k in VaultKind]

    ls = sub.add_parser("list", help="list kept assets")
    ls.add_argument("--kind", choices=kinds, action="append", default=[])
    ls.add_argument("--text", default="")

    se = sub.add_parser("search", help="advanced search")
    se.add_argument("--text", default="")
    se.add_argument("--entity", default="")
    se.add_argument("--brand", default="")
    se.add_argument("--era", default="", help="a season, or latest / previous")
    se.add_argument("--kind", choices=kinds, action="append", default=[])
    se.add_argument("--tag", action="append", default=[])
    se.add_argument("--commercial-only", action="store_true")

    ad = sub.add_parser("add", help="keep a file")
    ad.add_argument("file", type=Path)
    ad.add_argument("--kind", choices=kinds, required=True)
    ad.add_argument("--entity", default="")
    ad.add_argument("--alias", action="append", default=[])
    ad.add_argument("--brand", default="")
    ad.add_argument("--era", default="")
    ad.add_argument("--tag", action="append", default=[])
    ad.add_argument("--licence", default="")
    ad.add_argument("--source", default="")
    ad.add_argument("--commercial", default="", help="yes / no (empty = not cleared)")
    ad.add_argument("--notes", default="")

    fe = sub.add_parser("fetch", help="fetch a third-party video by URL, cut a part, keep it with credit")
    fe.add_argument("url")
    fe.add_argument("--entity", required=True, help="what the clip shows (the spoken name)")
    fe.add_argument("--start", type=float, default=None, help="first second to keep")
    fe.add_argument("--end", type=float, default=None, help="last second to keep")
    fe.add_argument("--alias", action="append", default=[])
    fe.add_argument("--tag", action="append", default=[])
    fe.add_argument("--era", default="")

    rc = sub.add_parser("recommend", help="which files of a project to keep")
    rc.add_argument("folder", type=Path)
    rc.add_argument("--script", type=Path, action="append", default=[])
    rc.add_argument("--season", default="")
    rc.add_argument("--min", type=float, default=0.55)
    rc.add_argument("--accept", action="store_true", help="keep every file at or above --min")

    sub.add_parser("sync", help="tag every vault entry into the home's library")
    rm = sub.add_parser("remove", help="drop an entry from the index (file stays)")
    rm.add_argument("key")
    args = p.parse_args(argv)

    app = Application.start(
        StartupOptions(env={}, home=args.home, environment=Environment.DEVELOPMENT,
                       shared_installs=True)
    )  # fmt: skip
    try:
        vault = app.container.resolve(AssetVault)
        print(f"vault: {vault.root}")
        if args.cmd in {"list", "search"}:
            q = VaultQuery(
                text=args.text,
                kinds=frozenset(VaultKind(k) for k in args.kind),
                entity=getattr(args, "entity", ""),
                brand=getattr(args, "brand", ""),
                era=getattr(args, "era", ""),
                tags=frozenset(getattr(args, "tag", [])),
                commercial_only=getattr(args, "commercial_only", False),
                limit=500,
            )
            for h in vault.search(q):
                e = h.entry
                lic = {True: "cleared", False: "NOT commercial", None: "licence?"}[e.commercial_use]
                print(f"{e.key:45} {e.kind.value:9} {e.entity:28} {e.era or '-':8} {lic:14} "
                      f"used {e.uses}x  {', '.join(h.why)}")  # fmt: skip
            return 0
        if args.cmd == "add":
            made = vault.add(
                AddToVault(
                    path=args.file, kind=VaultKind(args.kind), entity=args.entity,
                    aliases=tuple(args.alias), brand=args.brand, era=args.era,
                    tags=tuple(args.tag), licence=args.licence, source=args.source,
                    commercial_use=_bool(args.commercial), notes=args.notes,
                )
            )  # fmt: skip
            if isinstance(made, Err):
                print(f"! {made.error.user_message}")
                return 1
            print(f"kept {made.value.key} -> {made.value.file}")
            return 0
        if args.cmd == "fetch":
            got = vault.add_clip(
                args.url, entity=args.entity, start=args.start, end=args.end,
                tags=tuple(args.tag), aliases=tuple(args.alias), era=args.era,
            )  # fmt: skip
            if isinstance(got, Err):
                print(f"! {got.error.user_message}")
                return 1
            e = got.value
            print(f"kept {e.key} -> {e.file}")
            print(f"  credit: {e.credit}")
            print(f"  source: {e.source}")
            return 0
        if args.cmd == "recommend":
            text = "\n".join(s.read_text(encoding="utf-8") for s in args.script)
            recs = vault.recommend(args.folder, text=text, season=args.season)
            picked = [r for r in recs if r.score >= args.min and r.status in {"new", "new_version"}]
            for r in recs:
                mark = "KEEP" if r in picked else "    "
                print(f"{mark} {r.score:.2f} {r.kind.value:9} {r.entity:28} {r.era or '-':8} "
                      f"{r.status:11} {Path(r.candidate.path).name}")  # fmt: skip
                for why in r.reasons:
                    print(f"            - {why}")
            if args.accept:
                kept = vault.accept(picked)
                print(f"kept {len(kept)} of {len(picked)} recommended files")
            return 0
        if args.cmd == "sync":
            ids = vault.sync()
            print(f"{len(ids)} vault entries in the home's library")
            return 0
        if args.cmd == "remove":
            return 0 if vault.remove(args.key) else 1
        return 2
    finally:
        app.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
