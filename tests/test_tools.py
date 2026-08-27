import asyncio

import pytest

from telegram_mcp.app import build_app
from telegram_mcp.client import Runtime
from telegram_mcp.config import Config
from telegram_mcp.errors import ToolError
from telegram_mcp.tools._common import parse_mode


EXPECTED_TOOLS = {
    "auth_status", "login_send_code", "login_complete", "login_qr", "logout",
    "list_dialogs", "get_chat", "get_chat_folders", "join_chat", "leave_chat",
    "get_history", "get_message", "search_messages", "send_message", "edit_message",
    "delete_messages", "forward_messages", "pin_message", "unpin_message",
    "send_reaction", "mark_read", "send_file", "download_media",
    "get_me", "resolve_chat", "search_public", "get_participants", "get_contacts",
}


def test_all_tools_registered():
    tools = asyncio.run(build_app().list_tools())
    names = {t.name for t in tools}
    missing = EXPECTED_TOOLS - names
    assert not missing, f"не зарегистрированы тулзы: {missing}"


def test_parse_mode():
    assert parse_mode("md") == "md"
    assert parse_mode("markdown") == "md"
    assert parse_mode("html") == "html"
    assert parse_mode("none") is None
    assert parse_mode(None) is None
    with pytest.raises(ToolError):
        parse_mode("rtf")


def _cfg(tmp_path, readonly):
    return Config(
        api_id=1, api_hash="h", session_path=tmp_path / "s.enc", enc_key=None,
        enc_key_path=tmp_path / "enc.key", readonly=readonly,
        download_dir=tmp_path / "dl", flood_sleep_threshold=60,
    )


def test_readonly_blocks_writes(tmp_path):
    rt = Runtime(cfg=_cfg(tmp_path, readonly=True))
    with pytest.raises(ToolError):
        rt.ensure_writable()


def test_writable_ok(tmp_path):
    rt = Runtime(cfg=_cfg(tmp_path, readonly=False))
    rt.ensure_writable()  # не бросает
