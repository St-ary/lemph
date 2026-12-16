"""Runtime configuration for Lemph Engine.

Optional secrets are read from environment variables or a local env file set
via LEMPH_ENV_FILE, and are never logged or exposed through the public API.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_ENV_FILE = str(Path.home() / ".config" / "lemph" / "lemph.env")
DEFAULT_DATA_DIR = str(Path.home() / ".local" / "share" / "lemph")
DEFAULT_PORT = 8110
DEFAULT_REMOTE_ROOT = "lemph"
DEFAULT_CAPACITY_BYTES = 1 << 40  # 1 TiB
SCHEMA_VERSION = 1
ENGINE_NAME = "Lemph Engine"
ENGINE_VERSION = __version__
_DEFAULT = object()


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse a KEY=VALUE env file without executing shell code."""
    values: dict[str, str] = {}
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return values
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] == '"':
            inner = value[1:-1]
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
            value = inner
        elif len(value) >= 2 and value[0] == value[-1] == "'":
            value = value[1:-1]
        if key:
            values[key] = value
    return values


@dataclass
class Settings:
    host: str = "127.0.0.1"
    port: int = DEFAULT_PORT
    data_dir: Path = field(default_factory=lambda: Path(DEFAULT_DATA_DIR))
    db_path: Path | None = None
    remote_root: str = DEFAULT_REMOTE_ROOT
    public_url: str = "https://lemph.stary.lol"
    ftps_host: str = ""
    ftps_port: int = 21
    ftps_user: str = ""
    ftps_password: str = field(default="", repr=False)
    ftps_ca: str = ""
    capacity_bytes: int = DEFAULT_CAPACITY_BYTES
    env_file: str = ""
    engine_version: str = ENGINE_VERSION
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self) -> None:
        self.data_dir = Path(self.data_dir)
        if self.db_path is None:
            self.db_path = self.data_dir / "lemph.db"
        else:
            self.db_path = Path(self.db_path)
        self.remote_root = (self.remote_root or DEFAULT_REMOTE_ROOT).strip("/") or DEFAULT_REMOTE_ROOT
        self.public_url = (self.public_url or "").rstrip("/")

    @property
    def remote_configured(self) -> bool:
        return bool(self.ftps_host and self.ftps_user and self.ftps_password)

    @property
    def stage_dir(self) -> Path:
        return self.data_dir / "stage"

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    def ensure_dirs(self) -> None:
        for path in (self.data_dir, self.stage_dir, self.cache_dir):
            path.mkdir(parents=True, exist_ok=True)

    def public_dict(self) -> dict:
        """Non-sensitive configuration safe to show in logs or public metadata."""
        return {
            "engineVersion": self.engine_version,
            "schemaVersion": self.schema_version,
            "remoteRoot": f"/{self.remote_root}",
            "capacityBytes": self.capacity_bytes,
            "publicUrl": self.public_url,
            "remoteConfigured": self.remote_configured,
        }


def load_settings(env_file: str | Path | None | object = _DEFAULT) -> Settings:
    """Build Settings from the process environment plus an optional env file.

    Process environment variables take precedence over values in the env file.
    """
    chosen_file = ""
    file_values: dict[str, str] = {}
    if env_file is _DEFAULT:
        candidate = os.environ.get("LEMPH_ENV_FILE", DEFAULT_ENV_FILE)
        if candidate:
            chosen_file = candidate
            file_values = parse_env_file(Path(candidate))
    elif env_file:
        chosen_file = str(env_file)
        file_values = parse_env_file(Path(chosen_file))

    def get(key: str, default: str = "") -> str:
        if key in os.environ:
            return os.environ[key]
        return file_values.get(key, default)

    data_dir = get("LEMPH_DATA_DIR", DEFAULT_DATA_DIR)
    settings = Settings(
        host=get("LEMPH_HOST", "127.0.0.1"),
        port=int(get("LEMPH_PORT", str(DEFAULT_PORT))),
        data_dir=Path(data_dir),
        remote_root=get("LEMPH_REMOTE_ROOT", DEFAULT_REMOTE_ROOT),
        public_url=get("LEMPH_PUBLIC_URL", "https://lemph.stary.lol"),
        ftps_host=get("LEMPH_FTPS_HOST", ""),
        ftps_port=int(get("LEMPH_FTPS_PORT", "21")),
        ftps_user=get("LEMPH_FTPS_USER", ""),
        ftps_password=get("LEMPH_FTPS_PASSWORD", ""),
        ftps_ca=get("LEMPH_FTPS_CA", ""),
        capacity_bytes=int(get("LEMPH_CAPACITY_BYTES", str(DEFAULT_CAPACITY_BYTES))),
        env_file=chosen_file,
    )
    return settings
