import os

from telegram_mcp.config import load_config


def _clear_tg_env(monkeypatch):
    for k in list(os.environ):
        if k.startswith("TELEGRAM"):
            monkeypatch.delenv(k, raising=False)


def test_defaults(monkeypatch, tmp_path):
    _clear_tg_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_MCP_HOME", str(tmp_path))
    cfg = load_config()
    assert cfg.api_id == 0
    assert cfg.has_credentials is False
    assert cfg.readonly is False
    assert cfg.flood_sleep_threshold == 60
    assert str(tmp_path) in str(cfg.session_path)


def test_env_override(monkeypatch, tmp_path):
    _clear_tg_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_MCP_HOME", str(tmp_path))
    monkeypatch.setenv("TELEGRAM_API_ID", "123")
    monkeypatch.setenv("TELEGRAM_API_HASH", "abc")
    monkeypatch.setenv("TELEGRAM_MCP_READONLY", "1")
    monkeypatch.setenv("TELEGRAM_MCP_FLOOD_SLEEP_THRESHOLD", "5")
    cfg = load_config()
    assert cfg.api_id == 123
    assert cfg.api_hash == "abc"
    assert cfg.has_credentials is True
    assert cfg.readonly is True
    assert cfg.flood_sleep_threshold == 5


def test_bad_int_falls_back(monkeypatch, tmp_path):
    _clear_tg_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_MCP_HOME", str(tmp_path))
    monkeypatch.setenv("TELEGRAM_API_ID", "not-a-number")
    cfg = load_config()
    assert cfg.api_id == 0
