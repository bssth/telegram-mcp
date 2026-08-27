"""Интерактивный вход в терминале — `telegram-mcp-login`.

Самый безопасный способ первого входа: код и пароль 2FA вводятся прямо в
терминале и не проходят через контекст агента. По завершении пишет
зашифрованную сессию в файл, который потом читает сервер.
"""
from __future__ import annotations

import asyncio
import sys
from getpass import getpass

from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.sessions import StringSession

from .config import load_config
from .session import load_session, save_session


def _print_ascii_qr(url: str) -> None:
    """ASCII-QR в терминале, если установлен пакет qrcode. Иначе — только ссылка."""
    try:
        import qrcode  # опционально: pip install "telegram-mcp[qr]"

        qr = qrcode.QRCode(border=1)
        qr.add_data(url)
        qr.make(fit=True)
        qr.print_ascii(out=sys.stdout, invert=True)
    except Exception:
        pass


async def _qr_login(client: TelegramClient) -> None:
    qr = await client.qr_login()
    print("\nОтсканируйте QR в Telegram: Настройки → Устройства → Подключить устройство")
    print(f"Ссылка: {qr.url}\n")
    _print_ascii_qr(qr.url)
    while True:
        try:
            await qr.wait(timeout=30)
            return
        except asyncio.TimeoutError:
            await qr.recreate()
            print("QR обновлён (истёк срок). Новая ссылка:")
            print(qr.url)
            _print_ascii_qr(qr.url)
        except SessionPasswordNeededError:
            await client.sign_in(password=getpass("Пароль двухфакторной аутентификации: "))
            return


async def _run() -> int:
    cfg = load_config()
    if not cfg.has_credentials:
        print("Не заданы TELEGRAM_API_ID / TELEGRAM_API_HASH (берутся на my.telegram.org).",
              file=sys.stderr)
        print("Задайте их в окружении или в .env рядом, затем повторите.", file=sys.stderr)
        return 2

    client = TelegramClient(StringSession(load_session(cfg)), cfg.api_id, cfg.api_hash)
    await client.connect()
    try:
        if await client.is_user_authorized():
            me = await client.get_me()
            print(f"Уже выполнен вход: {me.first_name or ''} @{me.username or ''} (id {me.id}).")
            print("Чтобы сменить аккаунт — сначала logout (тулза logout или удалите файл сессии).")
            return 0

        method = input("Способ входа: [1] по номеру телефона  [2] по QR-коду (Enter = 1): ").strip() or "1"
        if method == "2":
            await _qr_login(client)
        else:
            await client.start(
                phone=lambda: input("Номер телефона (в формате +79991234567): ").strip(),
                code_callback=lambda: input("Код из Telegram: ").strip(),
                password=lambda: getpass("Пароль двухфакторной аутентификации (если включён): "),
            )

        save_session(cfg, client.session.save())
        me = await client.get_me()
        print(f"\nГотово. Вошли как {me.first_name or ''} @{me.username or ''} (id {me.id}).")
        print(f"Сессия сохранена (зашифрована): {cfg.session_path}")
        return 0
    finally:
        await client.disconnect()


def main(argv: list[str] | None = None) -> int:
    try:
        return asyncio.run(_run())
    except KeyboardInterrupt:
        print("\nПрервано.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
