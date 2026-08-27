import pytest

from telegram_mcp.client import resolve
from telegram_mcp.errors import ToolError


class _Users:
    def __init__(self, users):
        self.users = users


class FakeClient:
    """Минимальный клиент для проверки разбора ссылки в resolve()."""

    def __init__(self, entity="ENTITY", me="ME", phone_users=("PHONE_USER",)):
        self.entity = entity
        self.me = me
        self.phone_users = list(phone_users)
        self.get_entity_args: list = []
        self.calls: list = []

    async def get_me(self):
        return self.me

    async def get_entity(self, q):
        self.get_entity_args.append(q)
        return self.entity

    async def get_dialogs(self):
        return []

    async def __call__(self, request):  # ImportContactsRequest и т.п.
        self.calls.append(request)
        return _Users(self.phone_users)


async def test_me():
    c = FakeClient()
    assert await resolve(c, "me") == "ME"
    assert await resolve(c, "self") == "ME"


async def test_username_strips_at():
    c = FakeClient()
    await resolve(c, "@durov")
    assert c.get_entity_args == ["durov"]


async def test_tme_link():
    c = FakeClient()
    await resolve(c, "https://t.me/durov")
    assert c.get_entity_args == ["durov"]


async def test_numeric_id_becomes_int():
    c = FakeClient()
    await resolve(c, "12345")
    assert c.get_entity_args == [12345]


async def test_negative_id():
    c = FakeClient()
    await resolve(c, "-100200")
    assert c.get_entity_args == [-100200]


async def test_invite_link_rejected():
    c = FakeClient()
    with pytest.raises(ToolError):
        await resolve(c, "https://t.me/+AbCdEfGh")
    with pytest.raises(ToolError):
        await resolve(c, "t.me/joinchat/AbCdEf")


async def test_phone_imports_contact():
    c = FakeClient(phone_users=["PHONE_USER"])
    result = await resolve(c, "+79991234567")
    assert result == "PHONE_USER"
    assert c.calls, "ImportContactsRequest должен быть вызван"


async def test_phone_not_found():
    c = FakeClient(phone_users=[])
    with pytest.raises(ToolError):
        await resolve(c, "+79991234567")
