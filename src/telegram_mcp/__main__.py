"""Точка входа сервера: `python -m telegram_mcp` (stdio) и `--self-check`."""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="telegram-mcp",
        description="Локальный MCP-сервер для Telegram userbot (Telethon).",
    )
    parser.add_argument(
        "--self-check", action="store_true",
        help="Собрать приложение и напечатать список тулз, без запуска сервера и входа",
    )
    parser.add_argument("--log-level", default="WARNING", help="Уровень логов (в stderr)")
    args = parser.parse_args(argv)

    # ВАЖНО: логи только в stderr — stdout занят JSON-RPC транспортом stdio.
    logging.basicConfig(
        level=args.log_level.upper(), stream=sys.stderr,
        format="%(levelname)s %(name)s: %(message)s",
    )

    from .app import build_app

    app = build_app()

    if args.self_check:
        tools = asyncio.run(app.list_tools())
        print(f"OK: сервер собран, зарегистрировано тулз: {len(tools)}")
        for t in sorted(tools, key=lambda t: t.name):
            print(f"  - {t.name}")
        return 0

    app.run()  # транспорт по умолчанию — stdio
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
