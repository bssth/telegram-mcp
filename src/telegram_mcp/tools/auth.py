"""Тулзы входа и статуса сессии."""
from mcp.server.mcpserver import MCPServer
from typing import Any

from .. import serialize
from ..client import runtime
from ..errors import ToolError


def register(mcp: MCPServer) -> None:
    @mcp.tool()
    async def auth_status() -> dict[str, Any]:
        """Статус подключения и входа: подключён ли клиент, авторизован ли аккаунт,
        включён ли режим только-чтение, и кто вошёл (если вошёл)."""
        if not runtime.cfg.has_credentials:
            return {"connected": False, "authorized": False, "readonly": runtime.cfg.readonly,
                    "error": "Не заданы TELEGRAM_API_ID / TELEGRAM_API_HASH (my.telegram.org)"}
        client = await runtime.ensure_connected()
        authorized = await client.is_user_authorized()
        out = {"connected": client.is_connected(), "authorized": authorized, "readonly": runtime.cfg.readonly}
        if authorized:
            me = await client.get_me()
            out["me"] = serialize.user(me) if me else None
        return out

    @mcp.tool()
    async def login_send_code(phone: str) -> dict[str, Any]:
        """Первый шаг входа по номеру: Telegram пришлёт код. phone — в
        международном формате, например +79991234567. Затем вызовите
        login_complete(code=...)."""
        return await runtime.login_send_code(phone)

    @mcp.tool()
    async def login_complete(code: str | None = None, password: str | None = None) -> dict[str, Any]:
        """Завершить вход. Передайте code из сообщения Telegram; если включена
        двухфакторная аутентификация — затем вызовите с password=... . Для входа
        по QR вызовите без аргументов после сканирования."""
        return await runtime.login_complete(code=code, password=password)

    @mcp.tool()
    async def login_qr() -> dict[str, Any]:
        """Начать вход по QR-коду: вернёт ссылку tg://login. Отсканируйте её уже
        залогиненным Telegram (Настройки → Устройства → Подключить устройство),
        затем вызовите login_complete() без аргументов."""
        return await runtime.login_qr()

    @mcp.tool()
    async def logout(confirm: bool = False) -> dict[str, Any]:
        """Выйти из аккаунта в Telegram и удалить локальную сессию. Требует
        confirm=true, так как отменяет авторизацию userbot."""
        if not confirm:
            raise ToolError("Это разлогинит userbot и удалит локальную сессию. Повторите с confirm=true.")
        return await runtime.logout()
