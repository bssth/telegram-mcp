"""Тулзы диалогов, чатов и папок."""
import re

from mcp.server.mcpserver import MCPServer
from typing import Any
from telethon.tl import types as tl

from .. import serialize
from ..client import resolve, runtime
from ..errors import ToolError, as_tool_error


def register(mcp: MCPServer) -> None:
    @mcp.tool()
    async def list_dialogs(limit: int = 30, archived: bool = False, query: str | None = None) -> list[dict[str, Any]]:
        """Последние диалоги (чаты) с непрочитанными и последним сообщением, новые
        первыми. archived=true — папка «Архив». query — подстрока названия (без
        учёта регистра)."""
        client = await runtime.require_authorized()
        fetch = max(limit, 200) if query else limit
        dialogs = await client.get_dialogs(limit=fetch, archived=archived)
        items = [serialize.dialog(d) for d in dialogs]
        if query:
            ql = query.lower()
            items = [d for d in items if d.get("name") and ql in d["name"].lower()][:limit]
        return items

    @mcp.tool()
    async def get_chat(chat: str) -> dict[str, Any]:
        """Информация о чате/пользователе/канале: id, тип, название/@username,
        число участников и описание (bio/about), если доступны. chat — id,
        @username, ссылка t.me, телефон или me."""
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        data = serialize.entity(entity)
        await _enrich(client, entity, data)
        return data

    @mcp.tool()
    async def get_chat_folders() -> list[dict[str, Any]]:
        """Папки (folders) аккаунта: их id и названия."""
        from telethon.tl.functions.messages import GetDialogFiltersRequest

        client = await runtime.require_authorized()
        res = await client(GetDialogFiltersRequest())
        # В новых слоях приходит объект с .filters, в старых — просто список.
        filters = getattr(res, "filters", res)
        out = []
        for f in filters:
            if isinstance(f, tl.DialogFilterDefault):
                continue
            title = getattr(f, "title", None)
            out.append({"id": getattr(f, "id", None), "title": getattr(title, "text", title)})
        return out

    @mcp.tool()
    async def join_chat(link: str) -> dict[str, Any]:
        """Вступить в группу/канал по @username, публичной ссылке t.me/name или
        ссылке-приглашению t.me/+hash (t.me/joinchat/hash)."""
        runtime.ensure_writable()
        from telethon.errors import UserAlreadyParticipantError
        from telethon.tl.functions.channels import JoinChannelRequest
        from telethon.tl.functions.messages import ImportChatInviteRequest

        client = await runtime.require_authorized()
        raw = link.strip()
        m = re.search(r"(?:joinchat/|t\.me/\+|telegram\.me/\+|^\+)([A-Za-z0-9_-]+)", raw, re.IGNORECASE)
        try:
            if m:  # приглашение по хэшу
                invite = m.group(1)
                try:
                    upd = await client(ImportChatInviteRequest(invite))
                    entity = upd.chats[0] if getattr(upd, "chats", None) else None
                except UserAlreadyParticipantError:
                    raise ToolError("Аккаунт уже состоит в этой группе")
            else:  # публичный @username/ссылка
                entity = await resolve(client, raw)
                if not isinstance(entity, tl.Channel):
                    raise ToolError("Ссылка ведёт не на группу или канал")
                await client(JoinChannelRequest(entity))
        except ToolError:
            raise
        except Exception as e:
            raise as_tool_error(e) from e
        return serialize.chat(entity) if entity else {"ok": True}

    @mcp.tool()
    async def leave_chat(chat: str, confirm: bool = False) -> dict[str, Any]:
        """Покинуть группу/канал. Требует confirm=true. chat — id, @username или
        ссылка."""
        runtime.ensure_writable()
        if not confirm:
            raise ToolError("Повторите с confirm=true, чтобы выйти из чата.")
        from telethon.tl.functions.channels import LeaveChannelRequest
        from telethon.tl.functions.messages import DeleteChatUserRequest

        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        try:
            if isinstance(entity, tl.Channel):
                await client(LeaveChannelRequest(entity))
            elif isinstance(entity, tl.Chat):
                await client(DeleteChatUserRequest(chat_id=entity.id, user_id="me"))
            else:
                raise ToolError("Выйти можно только из группы или канала")
        except ToolError:
            raise
        except Exception as e:
            raise as_tool_error(e) from e
        return {"ok": True, "left": entity.id}


async def _enrich(client, entity, data: dict) -> None:
    """Добирает описание (about/bio) и число участников через *Full-запросы.
    Ошибку глушим — базовые поля уже есть, это лишь обогащение."""
    from telethon.tl.functions.channels import GetFullChannelRequest
    from telethon.tl.functions.users import GetFullUserRequest

    try:
        if isinstance(entity, tl.User):
            full = await client(GetFullUserRequest(entity))
            data["about"] = getattr(full.full_user, "about", None)
        elif isinstance(entity, tl.Channel):
            full = await client(GetFullChannelRequest(entity))
            data["about"] = getattr(full.full_chat, "about", None)
            data["participants_count"] = getattr(full.full_chat, "participants_count", data.get("participants_count"))
    except Exception:
        pass
