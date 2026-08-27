"""telegram-mcp — локальный MCP-сервер для Telegram userbot (Telethon).

Сервер работает по stdio и держит одну userbot-сессию на процесс. Сессия
шифруется на диске и уходит только на серверы Telegram — ни на какие сторонние
хосты. Публичная точка входа — :func:`telegram_mcp.app.build_app`.
"""

__version__ = "0.1.0"

__all__ = ["__version__"]
