"""Конфигурация из окружения (плюс необязательный `.env`).

Всё, что нужно серверу, приходит переменными окружения — так его удобно
запускать из MCP-клиента (Claude Code и т.п.), передавая креды в блоке `env`.
`.env` в текущей директории подхватывается для локального запуска руками.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except Exception:  # python-dotenv не обязателен для работы, только удобство
    def load_dotenv(*_a, **_k):  # type: ignore[misc]
        return False


# Каталог по умолчанию для сессии/ключа/загрузок. Держим всё в одном месте под
# домашней папкой пользователя, а не в репозитории, чтобы сессия случайно не
# уехала в git и не потерялась при переустановке.
DEFAULT_HOME = Path.home() / ".telegram-mcp"


def _env(name: str, default: str | None = None) -> str | None:
    val = os.environ.get(name)
    if val is None:
        return default
    val = val.strip()
    return val or default


def _env_bool(name: str, default: bool = False) -> bool:
    val = _env(name)
    if val is None:
        return default
    return val.lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    val = _env(name)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        return default


@dataclass(frozen=True)
class Config:
    api_id: int
    api_hash: str
    session_path: Path
    enc_key: str | None
    enc_key_path: Path
    readonly: bool
    download_dir: Path
    flood_sleep_threshold: int

    @property
    def has_credentials(self) -> bool:
        return bool(self.api_id and self.api_hash)


def load_config() -> Config:
    """Считывает конфиг из окружения. Не валидирует наличие кредов — это делают
    те точки, которым креды реально нужны (сервер стартует и без них, чтобы
    отдать понятную ошибку в тулзах, а не падать на импорте)."""
    load_dotenv()

    home = Path(_env("TELEGRAM_MCP_HOME", str(DEFAULT_HOME)))
    session_path = Path(_env("TELEGRAM_MCP_SESSION", str(home / "session.enc")))
    enc_key_path = Path(_env("TELEGRAM_MCP_ENC_KEY_FILE", str(home / "enc.key")))
    download_dir = Path(_env("TELEGRAM_MCP_DOWNLOAD_DIR", str(home / "downloads")))

    return Config(
        api_id=_env_int("TELEGRAM_API_ID", 0),
        api_hash=_env("TELEGRAM_API_HASH", "") or "",
        session_path=session_path,
        enc_key=_env("TELEGRAM_MCP_ENC_KEY"),
        enc_key_path=enc_key_path,
        readonly=_env_bool("TELEGRAM_MCP_READONLY", False),
        download_dir=download_dir,
        flood_sleep_threshold=_env_int("TELEGRAM_MCP_FLOOD_SLEEP_THRESHOLD", 60),
    )
