from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        values[key] = value
    return values


def _load_env_files(project_root: Path) -> dict[str, str]:
    merged: dict[str, str] = {}
    for path in (project_root / ".env", project_root / ".env.local"):
        merged.update(_parse_env_file(path))
    merged.update({key: value for key, value in os.environ.items() if value})
    return merged


def _first_value(env: dict[str, str], *names: str) -> str | None:
    for name in names:
        value = env.get(name)
        if value:
            return value
    return None


def _as_bool(raw_value: str | None, default: bool) -> bool:
    if raw_value is None or raw_value == "":
        return default
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    project_root: Path
    bot_token: str | None
    database_url: str | None
    gemini_api_key: str | None
    knowledge_dir: Path
    log_level: str
    seed_demo_data: bool
    gemini_model: str

    def require_bot_token(self) -> str:
        if not self.bot_token:
            raise RuntimeError("Missing TELEGRAM_BOT_TOKEN in environment or .env.local.")
        return self.bot_token

    def require_database_url(self) -> str:
        if not self.database_url:
            raise RuntimeError("Missing DATABASE_URL in environment or .env.local.")
        return self.database_url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    project_root = Path(__file__).resolve().parent.parent
    env = _load_env_files(project_root)

    knowledge_dir_raw = env.get("KNOWLEDGE_DIR", "knowledge").strip() or "knowledge"
    knowledge_dir = Path(knowledge_dir_raw)
    if not knowledge_dir.is_absolute():
        knowledge_dir = (project_root / knowledge_dir).resolve()

    return Settings(
        project_root=project_root,
        bot_token=_first_value(env, "TELEGRAM_BOT_TOKEN", "BOT_TOKEN", "TOKEN"),
        database_url=_first_value(env, "DATABASE_URL", "NEON_DATABASE_URL"),
        gemini_api_key=_first_value(env, "GEMINI_API_KEY"),
        knowledge_dir=knowledge_dir,
        log_level=env.get("LOG_LEVEL", "INFO"),
        seed_demo_data=_as_bool(env.get("SEED_DEMO_DATA"), default=True),
        gemini_model=env.get("GEMINI_MODEL", "gemini-2.5-flash"),
    )
