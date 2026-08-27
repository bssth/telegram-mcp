"""Telethon-объекты → простые dict/list для отдачи агенту.

Отдаём JSON-совместимые структуры, а не объекты Telethon: у последних в repr
кишки протокола, а нам нужно компактно и предсказуемо. Даты — ISO-строки, id —
целые. Разметку сообщений (entities) отдаём в стиле Bot API («bold»,
«text_link»), как в fridman-crm (`core/tg_entities.py::dump`)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from telethon.tl import types as tl


def _dt(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None


# Тип entity Telethon -> имя Bot API и доп. поле (если есть).
_ENTITY_KINDS: dict[type, tuple[str, str | None]] = {
    tl.MessageEntityBold: ("bold", None),
    tl.MessageEntityItalic: ("italic", None),
    tl.MessageEntityUnderline: ("underline", None),
    tl.MessageEntityStrike: ("strikethrough", None),
    tl.MessageEntitySpoiler: ("spoiler", None),
    tl.MessageEntityCode: ("code", None),
    tl.MessageEntityPre: ("pre", "language"),
    tl.MessageEntityTextUrl: ("text_link", "url"),
    tl.MessageEntityMentionName: ("text_mention", "user_id"),
    tl.MessageEntityCustomEmoji: ("custom_emoji", "document_id"),
    tl.MessageEntityUrl: ("url", None),
    tl.MessageEntityMention: ("mention", None),
    tl.MessageEntityHashtag: ("hashtag", None),
    tl.MessageEntityCashtag: ("cashtag", None),
    tl.MessageEntityBotCommand: ("bot_command", None),
    tl.MessageEntityEmail: ("email", None),
    tl.MessageEntityPhone: ("phone_number", None),
    tl.MessageEntityBankCard: ("bank_card", None),
}


def dump_entities(entities) -> list[dict] | None:
    """Разметка Telethon -> список dict. Незнакомые типы пропускаем."""
    out: list[dict] = []
    for e in entities or []:
        if isinstance(e, tl.MessageEntityBlockquote):
            kind = "expandable_blockquote" if getattr(e, "collapsed", False) else "blockquote"
            out.append({"type": kind, "offset": e.offset, "length": e.length})
            continue
        spec = _ENTITY_KINDS.get(type(e))
        if not spec:
            continue
        kind, extra = spec
        item: dict[str, Any] = {"type": kind, "offset": e.offset, "length": e.length}
        if extra:
            val = getattr(e, extra, None)
            if val is not None:
                # int64 (document_id/user_id) в JSON держим строкой: выше 2^53
                # он в JS-числе теряет точность.
                item[extra] = str(val) if extra in {"document_id", "user_id"} else val
        out.append(item)
    return out or None


def _media_summary(message) -> dict | None:
    """Короткое описание вложения: тип и, где уместно, имя файла/размер/mime."""
    media = getattr(message, "media", None)
    if media is None:
        return None
    if isinstance(media, tl.MessageMediaPhoto):
        return {"type": "photo"}
    if isinstance(media, tl.MessageMediaGeo):
        return {"type": "geo"}
    if isinstance(media, tl.MessageMediaContact):
        return {"type": "contact", "phone": getattr(media, "phone_number", None)}
    if isinstance(media, tl.MessageMediaPoll):
        q = getattr(getattr(media, "poll", None), "question", None)
        # В свежих слоях question — объект TextWithEntities, а не строка.
        text = getattr(q, "text", q)
        return {"type": "poll", "question": text}
    if isinstance(media, tl.MessageMediaWebPage):
        return {"type": "webpage", "url": getattr(getattr(media, "webpage", None), "url", None)}
    if isinstance(media, tl.MessageMediaDocument):
        doc = getattr(media, "document", None)
        info: dict[str, Any] = {"type": "document", "mime": getattr(doc, "mime_type", None),
                                "size": getattr(doc, "size", None)}
        for attr in getattr(doc, "attributes", []) or []:
            if isinstance(attr, tl.DocumentAttributeFilename):
                info["file_name"] = attr.file_name
            elif isinstance(attr, tl.DocumentAttributeVideo):
                info["type"] = "video_note" if getattr(attr, "round_message", False) else "video"
                info["duration"] = getattr(attr, "duration", None)
            elif isinstance(attr, tl.DocumentAttributeAudio):
                info["type"] = "voice" if getattr(attr, "voice", False) else "audio"
                info["duration"] = getattr(attr, "duration", None)
            elif isinstance(attr, tl.DocumentAttributeSticker):
                info["type"] = "sticker"
                info["alt"] = getattr(attr, "alt", None)
        return info
    return {"type": type(media).__name__}


def user(u) -> dict:
    name = " ".join(p for p in [getattr(u, "first_name", None), getattr(u, "last_name", None)] if p)
    return {
        "id": u.id,
        "type": "user",
        "name": name or None,
        "username": getattr(u, "username", None),
        "phone": getattr(u, "phone", None),
        "bot": bool(getattr(u, "bot", False)),
        "verified": bool(getattr(u, "verified", False)),
        "premium": bool(getattr(u, "premium", False)),
        "contact": bool(getattr(u, "contact", False)),
        "deleted": bool(getattr(u, "deleted", False)),
    }


def chat(entity) -> dict:
    """Группа/супергруппа/канал (Chat или Channel)."""
    if isinstance(entity, tl.User):
        return user(entity)
    is_channel = isinstance(entity, tl.Channel)
    kind = "chat"
    if is_channel:
        kind = "channel" if getattr(entity, "broadcast", False) else "supergroup"
    return {
        "id": entity.id,
        "type": kind,
        "title": getattr(entity, "title", None),
        "username": getattr(entity, "username", None),
        "participants_count": getattr(entity, "participants_count", None),
        "verified": bool(getattr(entity, "verified", False)),
        "megagroup": bool(getattr(entity, "megagroup", False)),
        "broadcast": bool(getattr(entity, "broadcast", False)),
    }


def entity(e) -> dict:
    """Любой пир: пользователь или чат/канал."""
    return user(e) if isinstance(e, tl.User) else chat(e)


def message(m) -> dict:
    """Сообщение в компактном виде. `m` — telethon.tl.custom.Message."""
    if m is None or isinstance(m, tl.MessageEmpty):
        return {"empty": True}
    out: dict[str, Any] = {
        "id": m.id,
        "date": _dt(getattr(m, "date", None)),
        "text": getattr(m, "message", None) or None,
        "out": bool(getattr(m, "out", False)),
        "sender_id": getattr(m, "sender_id", None),
        "chat_id": getattr(m, "chat_id", None),
        "reply_to_msg_id": getattr(getattr(m, "reply_to", None), "reply_to_msg_id", None),
        "edit_date": _dt(getattr(m, "edit_date", None)),
        "pinned": bool(getattr(m, "pinned", False)),
        "silent": bool(getattr(m, "silent", False)),
        "album_id": getattr(m, "grouped_id", None),
        "views": getattr(m, "views", None),
        "forwards": getattr(m, "forwards", None),
    }
    if getattr(m, "fwd_from", None) is not None:
        out["forwarded"] = True
    media = _media_summary(m)
    if media:
        out["media"] = media
    ents = dump_entities(getattr(m, "entities", None))
    if ents:
        out["entities"] = ents
    if getattr(m, "reactions", None) is not None:
        results = getattr(m.reactions, "results", None) or []
        out["reactions"] = [
            {"emoji": getattr(r.reaction, "emoticon", None), "count": r.count}
            for r in results if getattr(getattr(r, "reaction", None), "emoticon", None)
        ] or None
    if getattr(m, "action", None) is not None:
        out["service_action"] = type(m.action).__name__
    return {k: v for k, v in out.items() if v is not None}


def dialog(d) -> dict:
    """Диалог из client.get_dialogs(): чат + счётчики + последнее сообщение."""
    return {
        "id": d.id,
        "name": getattr(d, "name", None),
        "kind": "user" if d.is_user else ("channel" if d.is_channel else "group"),
        "unread_count": getattr(d, "unread_count", 0),
        "unread_mentions": getattr(d, "unread_mentions_count", 0),
        "pinned": bool(getattr(d, "pinned", False)),
        "archived": bool(getattr(d, "archived", False)),
        "date": _dt(getattr(d, "date", None)),
        "last_message": message(d.message) if getattr(d, "message", None) else None,
    }
