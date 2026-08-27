"""Тулзы сообщений: чтение, поиск, отправка, правка, удаление, реакции."""
from mcp.server.mcpserver import MCPServer
from typing import Any

from .. import serialize
from ..client import resolve, runtime
from ..errors import ToolError, as_tool_error
from ._common import parse_mode as _pm


def register(mcp: MCPServer) -> None:
    @mcp.tool()
    async def get_history(chat: str, limit: int = 30, before_id: int | None = None,
                          from_user: str | None = None) -> list[dict[str, Any]]:
        """Сообщения чата, новые первыми. before_id — брать сообщения старше этого
        id (пагинация вглубь истории). from_user — только от указанного отправителя."""
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        kwargs: dict = {"limit": limit}
        if before_id:
            kwargs["offset_id"] = before_id
        if from_user:
            kwargs["from_user"] = await resolve(client, from_user)
        try:
            msgs = await client.get_messages(entity, **kwargs)
        except Exception as e:
            raise as_tool_error(e) from e
        return [serialize.message(m) for m in msgs]

    @mcp.tool()
    async def get_message(chat: str, message_id: int) -> dict[str, Any]:
        """Одно сообщение по id (с деталями вложения, если есть)."""
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        m = await client.get_messages(entity, ids=message_id)
        if m is None:
            raise ToolError("Сообщение не найдено (неверный id или удалено)")
        return serialize.message(m)

    @mcp.tool()
    async def search_messages(query: str, chat: str | None = None, from_user: str | None = None,
                              limit: int = 30) -> list[dict[str, Any]]:
        """Поиск сообщений по тексту. Без chat — глобально по всем чатам; с chat —
        внутри него. from_user работает вместе с chat."""
        client = await runtime.require_authorized()
        entity = await resolve(client, chat) if chat else None
        kwargs: dict = {"search": query, "limit": limit}
        if from_user and entity is not None:
            kwargs["from_user"] = await resolve(client, from_user)
        try:
            msgs = await client.get_messages(entity, **kwargs)
        except Exception as e:
            raise as_tool_error(e) from e
        return [serialize.message(m) for m in msgs]

    @mcp.tool()
    async def send_message(chat: str, text: str, reply_to: int | None = None,
                           parse_mode: str | None = "md", link_preview: bool = True,
                           silent: bool = False) -> dict[str, Any]:
        """Отправить текстовое сообщение. parse_mode: md | html | none. reply_to —
        id сообщения, на которое отвечаем. silent — без звука уведомления."""
        runtime.ensure_writable()
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        try:
            sent = await client.send_message(entity, text, reply_to=reply_to,
                                             parse_mode=_pm(parse_mode), link_preview=link_preview,
                                             silent=silent)
        except Exception as e:
            raise as_tool_error(e) from e
        return serialize.message(sent)

    @mcp.tool()
    async def edit_message(chat: str, message_id: int, text: str, parse_mode: str | None = "md",
                           link_preview: bool = True) -> dict[str, Any]:
        """Изменить своё сообщение по id."""
        runtime.ensure_writable()
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        try:
            sent = await client.edit_message(entity, message_id, text, parse_mode=_pm(parse_mode),
                                             link_preview=link_preview)
        except Exception as e:
            raise as_tool_error(e) from e
        return serialize.message(sent)

    @mcp.tool()
    async def delete_messages(chat: str, message_ids: list[int], revoke: bool = True) -> dict[str, Any]:
        """Удалить сообщения. revoke=true — у всех; false — только со своей стороны."""
        runtime.ensure_writable()
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        try:
            await client.delete_messages(entity, message_ids, revoke=revoke)
        except Exception as e:
            raise as_tool_error(e) from e
        return {"ok": True, "deleted": len(message_ids)}

    @mcp.tool()
    async def forward_messages(from_chat: str, message_ids: list[int], to_chat: str,
                               drop_author: bool = False) -> dict[str, Any]:
        """Переслать сообщения из одного чата в другой. drop_author=true убирает
        шапку «Переслано от» — у получателя выглядит как обычное сообщение."""
        runtime.ensure_writable()
        client = await runtime.require_authorized()
        src = await resolve(client, from_chat)
        dst = await resolve(client, to_chat)
        try:
            sent = await client.forward_messages(dst, message_ids, src, drop_author=drop_author)
        except Exception as e:
            raise as_tool_error(e) from e
        sent_list = sent if isinstance(sent, list) else [sent]
        return {"ok": True, "ids": [m.id for m in sent_list if m is not None]}

    @mcp.tool()
    async def pin_message(chat: str, message_id: int, notify: bool = False) -> dict[str, Any]:
        """Закрепить сообщение. notify=false — без уведомления участникам."""
        runtime.ensure_writable()
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        try:
            await client.pin_message(entity, message_id, notify=notify)
        except Exception as e:
            raise as_tool_error(e) from e
        return {"ok": True}

    @mcp.tool()
    async def unpin_message(chat: str, message_id: int) -> dict[str, Any]:
        """Снять закрепление с сообщения."""
        runtime.ensure_writable()
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        try:
            await client.unpin_message(entity, message_id)
        except Exception as e:
            raise as_tool_error(e) from e
        return {"ok": True}

    @mcp.tool()
    async def send_reaction(chat: str, message_id: int, emoji: str | None = None,
                            big: bool = False) -> dict[str, Any]:
        """Поставить реакцию emoji на сообщение; emoji=None (или пусто) — снять
        реакцию. big=true — крупная анимация."""
        runtime.ensure_writable()
        from telethon.tl.functions.messages import SendReactionRequest
        from telethon.tl.types import ReactionEmoji

        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        reaction = [ReactionEmoji(emoticon=emoji)] if emoji else []
        try:
            await client(SendReactionRequest(peer=entity, msg_id=message_id, reaction=reaction, big=big))
        except Exception as e:
            raise as_tool_error(e) from e
        return {"ok": True}

    @mcp.tool()
    async def mark_read(chat: str, max_id: int | None = None) -> dict[str, Any]:
        """Отметить чат прочитанным — до max_id включительно или весь."""
        runtime.ensure_writable()
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        try:
            await client.send_read_acknowledge(entity, max_id=max_id or 0)
        except Exception as e:
            raise as_tool_error(e) from e
        return {"ok": True}
