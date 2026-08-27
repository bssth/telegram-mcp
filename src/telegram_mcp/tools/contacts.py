"""Тулзы контактов, профиля и поиска людей/чатов."""
from mcp.server.mcpserver import MCPServer
from typing import Any

from .. import serialize
from ..client import resolve, runtime
from ..errors import ToolError, as_tool_error


def register(mcp: MCPServer) -> None:
    @mcp.tool()
    async def get_me() -> dict[str, Any]:
        """Профиль текущего вошедшего аккаунта."""
        client = await runtime.require_authorized()
        me = await client.get_me()
        return serialize.user(me)

    @mcp.tool()
    async def resolve_chat(query: str) -> dict[str, Any]:
        """Разрешить ссылку в сущность Telegram: @username, телефон, ссылку t.me,
        числовой id или me. Возвращает id, тип и основные поля."""
        entity = await runtime.resolve(query)
        return serialize.entity(entity)

    @mcp.tool()
    async def search_public(query: str, limit: int = 20) -> list[dict[str, Any]]:
        """Глобальный поиск в Telegram по людям, публичным группам и каналам
        (по имени/@username). Минимум 3 символа."""
        from telethon.tl.functions.contacts import SearchRequest

        client = await runtime.require_authorized()
        q = query.strip().lstrip("@")
        if len(q) < 3:
            raise ToolError("Минимум 3 символа для поиска")
        try:
            res = await client(SearchRequest(q=q, limit=limit))
        except Exception as e:
            raise as_tool_error(e) from e
        out = [serialize.user(u) for u in getattr(res, "users", [])]
        out += [serialize.chat(c) for c in getattr(res, "chats", [])]
        return out

    @mcp.tool()
    async def get_participants(chat: str, limit: int = 100, query: str | None = None) -> list[dict[str, Any]]:
        """Участники группы/канала. query — фильтр по имени/@username. Для больших
        каналов Telegram отдаёт участников не полностью — это ограничение Telegram."""
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        try:
            parts = await client.get_participants(entity, limit=limit, search=query or "")
        except Exception as e:
            raise as_tool_error(e) from e
        return [serialize.user(u) for u in parts]

    @mcp.tool()
    async def get_contacts() -> list[dict[str, Any]]:
        """Список контактов аккаунта (адресная книга Telegram)."""
        from telethon.tl.functions.contacts import GetContactsRequest

        client = await runtime.require_authorized()
        try:
            res = await client(GetContactsRequest(hash=0))
        except Exception as e:
            raise as_tool_error(e) from e
        return [serialize.user(u) for u in getattr(res, "users", [])]
