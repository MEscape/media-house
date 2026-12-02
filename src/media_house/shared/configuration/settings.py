"""Typed, validated application settings.

Settings are *external data*, so they are validated with pydantic at startup.
They never reach the domain layer: use cases receive plain values.

Layering, lowest to highest precedence::

    model defaults  <  per-environment defaults  <  user settings.toml
                    <  MEDIA_HOUSE_* environment variables  <  command line

Secrets are only ever read from ``MEDIA_HOUSE_SECRET_<NAME>`` environment
variables and are held as :class:`pydantic.SecretStr` so they print as ``***``.
"""

import json
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from media_house.shared.types.ai import AiPolicyMode, AiPreset

#: Canonical shared assets directory on the owner's machine (kept across projects and app homes).
DEFAULT_ASSETS_ROOT: Final[Path] = Path("~") / "Documents" / "MediaHouseAssets"


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class Theme(StrEnum):
    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"


class _Section(BaseModel):
    # extra="forbid": a typo in settings.toml fails at startup instead of being ignored.
    model_config = ConfigDict(frozen=True, extra="forbid")


class LoggingSettings(_Section):
    level: LogLevel = LogLevel.INFO
    console: bool = False
    file: bool = True
    json_console: bool = False
    max_file_bytes: Annotated[int, Field(ge=10_000)] = 5_000_000
    backup_count: Annotated[int, Field(ge=0, le=100)] = 5


class ConcurrencySettings(_Section):
    max_workers: Annotated[int, Field(ge=1, le=32)] = 4
    shutdown_timeout_seconds: Annotated[float, Field(gt=0, le=120)] = 5.0


class UiSettings(_Section):
    theme: Theme = Theme.SYSTEM


class AiSettings(_Section):
    """Language-model and remote-AI routing preferences (keys live in secrets, not here)."""

    llm_provider: str = "auto"
    llm_model: str | None = None
    llm_endpoint: str | None = None
    llm_fallback_to_local: bool = True
    remote_transcription: bool = False
    preset: AiPreset = AiPreset.BALANCED
    policy_mode: AiPolicyMode = AiPolicyMode.AUTO
    task_overrides: dict[str, str] = Field(default_factory=dict)
    daily_budget_usd: Annotated[float, Field(ge=0.0, le=10_000.0)] = 2.0
    per_run_budget_usd: Annotated[float, Field(ge=0.0, le=10_000.0)] = 0.5
    soft_warn_ratio: Annotated[float, Field(gt=0.0, le=1.0)] = 0.8
    allow_remote_media_upload: bool = False
    #: The owner's permission for the Thumbnail Studio's review team to show the rendered
    #: thumbnails (with the owner's face) to a remote vision model. Other modules' pictures
    #: and video frames still follow ``allow_remote_media_upload``.
    allow_thumbnail_upload: bool = False
    prefer_local_server: bool = True
    auto_select_local_model: bool = True
    local_server_urls: tuple[str, ...] = (
        "http://127.0.0.1:11434/v1",
        "http://127.0.0.1:8080/v1",
    )
    transcription_mode: Literal["auto", "local", "remote"] = "auto"
    image_generation_enabled: bool = False
    image_generation_provider: str = "auto"
    #: Model for pictures made from reference photos (the owner's reaction poses). Nano Banana
    #: 2.1 kept the face and haircut closest in the 2026-11-15 comparison (vs Gemini 3 Pro Image).
    image_reference_model: str = "google/gemini-nano-banana-2.1"

    @field_validator("local_server_urls", mode="before")
    @classmethod
    def _parse_server_urls(cls, raw: object) -> object:
        if isinstance(raw, str):
            return tuple(part.strip() for part in raw.split(",") if part.strip())
        return raw

    @field_validator("task_overrides", mode="before")
    @classmethod
    def _parse_task_overrides(cls, raw: object) -> object:
        if isinstance(raw, str):
            text = raw.strip()
            if not text:
                return {}
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return {str(k): str(v) for k, v in parsed.items()}
            raise ValueError("task_overrides JSON string must decode to an object")
        return raw


class LibrarySettings(_Section):
    """Canonical shared assets folder (kept across every project and app home).

    When ``assets_root`` is empty it defaults to ``~/Documents/MediaHouseAssets``, and every
    sub-folder below resolves beneath it unless individually overridden:

    * ``library`` — AssetVault (packshots, logos, plates, footage, reactions, archive)
    * ``emoji`` — Local Fluent 3D emoji pack
    * ``manifest.json`` — YungBrooke music + curated SFX library (auto-synced on demand)
    * ``brand`` — Shared channel intro/outro, avatar, banner
    * ``vfx`` — Shared VFX overlays and stock footage
    * ``broll`` — Shared B-roll clips
    * ``memes`` — Shared meme clips
    """

    assets_root: str = ""
    vault_dir: str = ""
    emoji_dir: str = ""
    sound_manifest: str = ""
    brand_dir: str = ""
    vfx_dir: str = ""
    broll_dir: str = ""
    memes_dir: str = ""
    #: Automatically import/sync ``sound_manifest`` into new or stale homes (off in tests).
    auto_sync_sound_library: bool = True

    def resolved_assets_root(self) -> Path:
        if self.assets_root.strip():
            return Path(self.assets_root).expanduser()
        return DEFAULT_ASSETS_ROOT.expanduser()

    def resolved_vault_dir(self) -> Path:
        if self.vault_dir.strip():
            return Path(self.vault_dir).expanduser()
        return self.resolved_assets_root() / "library"

    def resolved_emoji_dir(self) -> Path:
        if self.emoji_dir.strip():
            return Path(self.emoji_dir).expanduser()
        if self.vault_dir.strip():
            sibling = Path(self.vault_dir).expanduser().parent / "emoji"
            if sibling.is_dir():
                return sibling
        return self.resolved_assets_root() / "emoji"

    def resolved_sound_manifest(self) -> Path:
        if self.sound_manifest.strip():
            return Path(self.sound_manifest).expanduser()
        return self.resolved_assets_root() / "manifest.json"

    def resolved_brand_dir(self) -> Path:
        if self.brand_dir.strip():
            return Path(self.brand_dir).expanduser()
        return self.resolved_assets_root() / "brand"

    def resolved_vfx_dir(self) -> Path:
        if self.vfx_dir.strip():
            return Path(self.vfx_dir).expanduser()
        return self.resolved_assets_root() / "vfx"

    def resolved_broll_dir(self) -> Path:
        if self.broll_dir.strip():
            return Path(self.broll_dir).expanduser()
        return self.resolved_assets_root() / "broll"

    def resolved_memes_dir(self) -> Path:
        if self.memes_dir.strip():
            return Path(self.memes_dir).expanduser()
        return self.resolved_assets_root() / "memes"


class AppSettings(_Section):
    environment: Environment = Environment.PRODUCTION
    logging: LoggingSettings = LoggingSettings()
    concurrency: ConcurrencySettings = ConcurrencySettings()
    ui: UiSettings = UiSettings()
    ai: AiSettings = AiSettings()
    library: LibrarySettings = LibrarySettings()
    secrets: dict[str, SecretStr] = Field(default_factory=dict, repr=False)
