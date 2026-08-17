"""Config. Everything lives in one directory so a backup is a folder copy."""
from __future__ import annotations

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_home() -> Path:
    """The one directory. Overridable so tests never touch a real install."""
    env = os.environ.get("JOBSEEKER_HOME")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".jobseeker-os"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JOBSEEKER_", extra="ignore")

    home: Path = _default_home()
    host: str = "127.0.0.1"
    port: int = 8765
    open_browser: bool = True

    # The single-user seam. Every storage call takes a user_id from day one so the
    # multi-tenant boundary exists without the multi-tenancy (BUILD_PLAN §9).
    user_id: str = "local"

    # Models. Hard rule 8: never a cheap model for anything carrying the user's name.
    model_base: str = "claude-sonnet-5"
    model_artifact: str = "claude-opus-5"

    embedding_model: str = "BAAI/bge-small-en-v1.5"

    daily_hunt_hour: int = 7
    daily_hunt_minute: int = 0

    @property
    def db_path(self) -> Path:
        return self.home / "jobseeker.db"

    @property
    def db_url(self) -> str:
        return f"sqlite:///{self.db_path.as_posix()}"

    @property
    def files_dir(self) -> Path:
        return self.home / "files"

    @property
    def users_dir(self) -> Path:
        return self.home / "users"

    def ensure_dirs(self) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self.users_dir.mkdir(parents=True, exist_ok=True)


_settings: Settings | None = None


def get_settings() -> Settings:
    """Read once. Tests reset it via reset_settings() after moving JOBSEEKER_HOME."""
    global _settings
    if _settings is None:
        _settings = Settings()
        _settings.ensure_dirs()
    return _settings


def reset_settings() -> None:
    global _settings
    _settings = None
