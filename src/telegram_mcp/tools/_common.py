"""Мелкие помощники, общие для тулз."""
from __future__ import annotations

from ..errors import ToolError


def parse_mode(value: str | None) -> str | None:
    """Нормализует parse_mode для Telethon: md | html | none(plain)."""
    if value is None:
        return None
    v = value.strip().lower()
    if v in {"", "none", "plain", "text"}:
        return None
    if v in {"md", "markdown"}:
        return "md"
    if v == "html":
        return "html"
    raise ToolError("parse_mode должен быть 'md', 'html' или 'none'")
