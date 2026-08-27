"""Регистрация всех тулз на экземпляре MCPServer."""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from . import auth, contacts, dialogs, media, messages


def register_all(mcp: MCPServer) -> None:
    for module in (auth, dialogs, messages, media, contacts):
        module.register(mcp)


__all__ = ["register_all"]
