"""Хранение userbot-сессии на диске в зашифрованном виде.

Сессия Telethon — это `StringSession`: одна строка, в которой лежит ключ
авторизации аккаунта. Владелец этой строки владеет аккаунтом, поэтому на диск
она кладётся только зашифрованной (Fernet). Паттерн шифрования — как в
fridman-crm (`runtime/session.py`), но ключ управляется локально.

Ключ берём из `TELEGRAM_MCP_ENC_KEY`; если его нет — генерируем один раз и
кладём в файл рядом с сессией с правами 0600. Оговорка честная: ключ рядом с
шифртекстом защищает от утечки самой строки сессии (бэкапы, логи, git), но не
от того, кто уже имеет доступ на чтение к каталогу. Для более строгой модели —
задайте `TELEGRAM_MCP_ENC_KEY` из внешнего секрет-хранилища.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from .config import Config


class SessionError(RuntimeError):
    """Сессию не удалось прочитать/расшифровать — понятная ошибка наружу."""


def _restrict(path: Path) -> None:
    """Права 0600 на файл. На Windows os.chmod меняет только флаг read-only,
    полноценных POSIX-прав там нет — это ожидаемо, не считаем ошибкой."""
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def _load_or_create_key(cfg: Config) -> bytes:
    if cfg.enc_key:
        return cfg.enc_key.encode()
    path = cfg.enc_key_path
    if path.exists():
        return path.read_bytes().strip()
    # Первый запуск без заданного ключа — генерируем и сохраняем.
    key = Fernet.generate_key()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(key)
    _restrict(path)
    return key


def _fernet(cfg: Config) -> Fernet:
    try:
        return Fernet(_load_or_create_key(cfg))
    except (ValueError, TypeError) as e:
        raise SessionError(
            "Неверный TELEGRAM_MCP_ENC_KEY: нужен ключ Fernet "
            "(32 url-safe base64 байта). Сгенерировать: "
            "python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
        ) from e


def encrypt(cfg: Config, plaintext: str) -> str:
    return _fernet(cfg).encrypt(plaintext.encode()).decode()


def decrypt(cfg: Config, ciphertext: str) -> str:
    try:
        return _fernet(cfg).decrypt(ciphertext.encode()).decode()
    except InvalidToken as e:
        raise SessionError(
            "Не удалось расшифровать сессию: ключ шифрования не совпадает с тем, "
            "которым она была записана. Проверьте TELEGRAM_MCP_ENC_KEY или удалите "
            f"файл сессии ({cfg.session_path}) и войдите заново."
        ) from e


def load_session(cfg: Config) -> str:
    """Строка StringSession с диска (расшифрованная) или пустая строка, если
    сессии ещё нет — тогда клиент поднимется неавторизованным и будет ждать
    входа через login-тулзы или CLI."""
    path = cfg.session_path
    if not path.exists():
        return ""
    data = path.read_text(encoding="utf-8").strip()
    if not data:
        return ""
    return decrypt(cfg, data)


def save_session(cfg: Config, session_str: str) -> None:
    path = cfg.session_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(encrypt(cfg, session_str), encoding="utf-8")
    _restrict(path)


def clear_session(cfg: Config) -> None:
    """Удаляет файл сессии (при logout). Ключ шифрования не трогаем — он ещё
    пригодится следующему входу."""
    try:
        cfg.session_path.unlink()
    except FileNotFoundError:
        pass
