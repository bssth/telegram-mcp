from types import SimpleNamespace

from telethon.tl import types as tl

from telegram_mcp import serialize


def test_user():
    u = tl.User(id=42, first_name="Ann", last_name="Lee", username="ann", phone="123")
    d = serialize.user(u)
    assert d["id"] == 42
    assert d["name"] == "Ann Lee"
    assert d["username"] == "ann"
    assert d["type"] == "user"
    assert d["bot"] is False


def test_dump_entities():
    ents = [
        tl.MessageEntityBold(offset=0, length=4),
        tl.MessageEntityTextUrl(offset=5, length=3, url="https://x.dev"),
        tl.MessageEntityBlockquote(offset=9, length=2),
    ]
    out = serialize.dump_entities(ents)
    assert {"type": "bold", "offset": 0, "length": 4} in out
    assert {"type": "text_link", "offset": 5, "length": 3, "url": "https://x.dev"} in out
    assert {"type": "blockquote", "offset": 9, "length": 2} in out


def test_dump_entities_empty():
    assert serialize.dump_entities([]) is None
    assert serialize.dump_entities(None) is None


def test_message_basic():
    m = SimpleNamespace(
        id=5, date=None, message="hi", out=True, sender_id=1, chat_id=2,
        reply_to=None, edit_date=None, pinned=False, silent=False, grouped_id=None,
        views=None, forwards=None, fwd_from=None, media=None, entities=None,
        reactions=None, action=None,
    )
    d = serialize.message(m)
    assert d["id"] == 5
    assert d["text"] == "hi"
    assert d["out"] is True
    # None-поля отфильтрованы
    assert "media" not in d


def test_message_empty():
    assert serialize.message(tl.MessageEmpty(id=0, peer_id=None)) == {"empty": True}


def test_media_summary_none():
    assert serialize._media_summary(SimpleNamespace(media=None)) is None
