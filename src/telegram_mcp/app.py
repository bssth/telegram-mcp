"""Сборка MCP-приложения (MCPServer): lifespan + регистрация тулз.

Клиент Telegram поднимается в lifespan — то есть внутри event loop сервера, что
для Telethon обязательно. Если кредов/сессии нет, сервер всё равно стартует:
тулзы вернут понятную ошибку и подскажут, как войти."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from mcp.server.mcpserver import MCPServer

from .client import runtime
from .tools import register_all

log = logging.getLogger("telegram_mcp")

INSTRUCTIONS = """\
Локальный доступ к Telegram через userbot-сессию (Telethon).

Начало работы:
- Проверьте вход через `auth_status`. Если не авторизованы — войдите:
  `login_send_code(phone)` → `login_complete(code=...)` (и `login_complete(password=...)`
  при включённом 2FA), либо `login_qr()` → `login_complete()`.

Ссылка на чат (`chat`) почти везде — это строка: числовой id, `@username`,
ссылка `t.me/...`, номер телефона, либо `me`/`self` для «Избранного».

Внимание: это userbot — полный доступ к аккаунту. Отправка, правка, удаление и
пересылка действуют от лица владельца. В режиме `TELEGRAM_MCP_READONLY=1`
изменяющие тулзы отключены."""


@asynccontextmanager
async def _lifespan(_server: MCPServer):
    # Пытаемся подключиться заранее, чтобы первая тулза не ждала коннект. Ошибку
    # тут глушим — сервер должен подняться даже без кредов/сети.
    try:
        if runtime.cfg.has_credentials:
            await runtime.ensure_connected()
            if not await runtime.client.is_user_authorized():  # type: ignore[union-attr]
                log.info("Telegram: подключено, но вход не выполнен — используйте login_*")
    except Exception:
        log.warning("Первичное подключение к Telegram не удалось", exc_info=True)
    try:
        yield {}
    finally:
        await runtime.disconnect()


def build_app() -> MCPServer:
    mcp = MCPServer("telegram", instructions=INSTRUCTIONS, lifespan=_lifespan)
    register_all(mcp)
    return mcp
