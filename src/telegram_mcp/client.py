"""Рантайм сервера: один общий TelegramClient, вход и разрешение пиров.

На процесс живёт ровно один клиент — поднимается в lifespan сервера (см.
`app.py`) и переиспользуется всеми тулзами. Логика разрешения пиров и входа
портирована из fridman-crm (`runtime/manager.py`): именно там собраны грабли
StringSession (пустой кэш сущностей после рестарта) и недоставки кода."""
from __future__ import annotations

import logging
import re

from telethon import TelegramClient
from telethon.errors import FloodWaitError, PeerFloodError
from telethon.sessions import StringSession
from telethon.tl import types as tl

from .config import Config, load_config
from .errors import ToolError, as_tool_error
from .session import clear_session, load_session, save_session

log = logging.getLogger("telegram_mcp")

# Куда Telegram отправил код. Для уже активного номера это почти всегда
# приложение на другом устройстве, а не SMS — без подсказки человек ждёт SMS зря
# (карта из fridman-crm).
_CODE_DEST = {
    "SentCodeTypeApp": "в приложение Telegram на устройстве, где вы уже вошли (не SMS)",
    "SentCodeTypeSms": "по SMS",
    "SentCodeTypeSmsWord": "по SMS (кодовое слово)",
    "SentCodeTypeSmsPhrase": "по SMS (кодовая фраза)",
    "SentCodeTypeCall": "звонком — код продиктуют",
    "SentCodeTypeMissedCall": "пропущенным звонком — код это последние цифры номера",
    "SentCodeTypeFragmentSms": "через Fragment — заберите код на fragment.com",
    "SentCodeTypeEmailCode": "на привязанную почту",
}

# Публичная ссылка t.me/name (номер поста в хвосте отбрасываем).
_LINK_RE = re.compile(
    r"^(?:https?://)?(?:t(?:elegram)?\.me|telegram\.dog)/(?P<name>[A-Za-z0-9_]+)",
    re.IGNORECASE,
)


def _code_destination(sent) -> str:
    return _CODE_DEST.get(type(getattr(sent, "type", None)).__name__, "неизвестным способом")


async def resolve(client: TelegramClient, chat: str | int):
    """Строку/число -> сущность Telegram (пользователь, группа или канал).

    Принимает: id (число или строка), @username, ссылку t.me, телефон,
    "me"/"self"/"saved" (Избранное). Ссылки-приглашения (t.me/+hash) отклоняем —
    для вступления есть join_chat."""
    q = chat
    if isinstance(q, str):
        q = q.strip()
        low = q.lower()
        if low in {"me", "self", "saved", "избранное"}:
            return await client.get_me()
        if q.startswith("+") and not re.fullmatch(r"\+\d{7,15}", q):
            raise ToolError("Это ссылка-приглашение — используйте join_chat для вступления")
        if "joinchat/" in low or "t.me/+" in low or "telegram.me/+" in low:
            raise ToolError("Это ссылка-приглашение — используйте join_chat для вступления")
        if re.fullmatch(r"-?\d+", q):
            q = int(q)
        else:
            if m := _LINK_RE.match(q):
                q = m.group("name")
            digits = re.sub(r"[\s\-()]", "", q)
            if re.fullmatch(r"\+?\d{7,15}", digits):
                return await _resolve_phone(client, digits)
            q = q.lstrip("@")
    try:
        return await client.get_entity(q)
    except ValueError:
        # Пир не в кэше — StringSession его не хранит между запусками. Прогреваем
        # кэш списком диалогов и пробуем снова (паттерн fridman `_resolve_peer`).
        try:
            await client.get_dialogs()
            return await client.get_entity(q)
        except (PeerFloodError, FloodWaitError) as e:
            raise as_tool_error(e) from e
        except Exception as e:
            raise ToolError(f"Чат не найден: {chat!r} ({e})") from e
    except (PeerFloodError, FloodWaitError) as e:
        raise as_tool_error(e) from e


async def _resolve_phone(client: TelegramClient, digits: str):
    """Пользователь по номеру. Entity по телефону доступен только через импорт
    номера в контакты аккаунта (как в fridman `resolve_user`)."""
    from telethon.tl.functions.contacts import ImportContactsRequest

    phone = digits if digits.startswith("+") else f"+{digits}"
    try:
        res = await client(
            ImportContactsRequest([tl.InputPhoneContact(client_id=0, phone=phone, first_name=phone, last_name="")])
        )
    except (PeerFloodError, FloodWaitError) as e:
        raise as_tool_error(e) from e
    if not res.users:
        raise ToolError("Номер не зарегистрирован в Telegram или скрыт настройками приватности")
    return res.users[0]


class Runtime:
    """Держатель клиента и состояния входа. Синглтон на процесс."""

    def __init__(self, cfg: Config | None = None) -> None:
        self.cfg = cfg or load_config()
        self.client: TelegramClient | None = None
        # Незавершённый вход: хэш кода (для sign_in) и объект QR (для дожатия).
        self._phone: str | None = None
        self._phone_code_hash: str | None = None
        self._qr = None

    # ---- lifecycle ----
    def _new_client(self, session_str: str = "") -> TelegramClient:
        if not self.cfg.has_credentials:
            raise ToolError("Не заданы TELEGRAM_API_ID / TELEGRAM_API_HASH (берутся на my.telegram.org)")
        return TelegramClient(
            StringSession(session_str),
            self.cfg.api_id,
            self.cfg.api_hash,
            flood_sleep_threshold=self.cfg.flood_sleep_threshold,
            device_model="telegram-mcp",
            system_version="mcp",
            app_version=__import__("telegram_mcp").__version__,
        )

    async def ensure_connected(self) -> TelegramClient:
        if self.client is None:
            self.client = self._new_client(load_session(self.cfg))
        if not self.client.is_connected():
            await self.client.connect()
        return self.client

    async def require_authorized(self) -> TelegramClient:
        client = await self.ensure_connected()
        if not await client.is_user_authorized():
            raise ToolError(
                "Вход в Telegram не выполнен. Войдите одним из способов: CLI "
                "`telegram-mcp-login`, либо тулзы login_send_code + login_complete, "
                "либо login_qr."
            )
        return client

    async def disconnect(self) -> None:
        if self.client is not None:
            try:
                await self.client.disconnect()
            except Exception:
                log.debug("disconnect failed", exc_info=True)

    def ensure_writable(self) -> None:
        """Стоп для изменяющих тулз в режиме только-чтение."""
        if self.cfg.readonly:
            raise ToolError(
                "Сервер в режиме только-чтение (TELEGRAM_MCP_READONLY=1) — "
                "изменяющие действия отключены. Снимите флаг, чтобы разрешить их."
            )

    def persist(self) -> None:
        if self.client is not None:
            save_session(self.cfg, self.client.session.save())

    async def resolve(self, chat: str | int):
        client = await self.require_authorized()
        return await resolve(client, chat)

    # ---- вход ----
    async def login_send_code(self, phone: str) -> dict:
        client = await self.ensure_connected()
        if await client.is_user_authorized():
            return {"status": "already_authorized"}
        try:
            sent = await client.send_code_request(phone)
        except Exception as e:
            raise as_tool_error(e) from e
        self._phone = phone
        self._phone_code_hash = sent.phone_code_hash
        self._qr = None
        return {"status": "code_sent", "sent_to": _code_destination(sent),
                "hint": "Передайте код через login_complete(code=...). Если включён 2FA — затем login_complete(password=...)."}

    async def login_qr(self) -> dict:
        client = await self.ensure_connected()
        if await client.is_user_authorized():
            return {"status": "already_authorized"}
        try:
            self._qr = await client.qr_login()
        except Exception as e:
            raise as_tool_error(e) from e
        self._phone = self._phone_code_hash = None
        return {"status": "qr", "url": self._qr.url,
                "hint": "Откройте в Telegram: Настройки → Устройства → Подключить устройство и отсканируйте tg://login, "
                        "затем вызовите login_complete() без аргументов для завершения."}

    async def login_complete(self, code: str | None = None, password: str | None = None) -> dict:
        from telethon.errors import SessionPasswordNeededError

        client = await self.ensure_connected()
        if await client.is_user_authorized():
            self._reset_login()
            return await self._finish_login()

        # QR-вход: дожимаем ожидание скана.
        if self._qr is not None and not code and not password:
            import asyncio
            try:
                await self._qr.wait(timeout=60)
            except asyncio.TimeoutError:
                return {"status": "qr", "url": self._qr.url, "hint": "QR ещё не отсканирован — попробуйте снова после скана"}
            except SessionPasswordNeededError:
                return {"status": "password_needed", "hint": "Включён 2FA — вызовите login_complete(password=...)"}
            except Exception as e:
                raise as_tool_error(e) from e
            return await self._finish_login()

        try:
            if password is not None:
                await client.sign_in(password=password)
            elif code is not None:
                if not self._phone_code_hash:
                    raise ToolError("Сначала запросите код через login_send_code(phone=...)")
                await client.sign_in(phone=self._phone, code=code, phone_code_hash=self._phone_code_hash)
            else:
                raise ToolError("Нужен code (после login_send_code) или password (для 2FA)")
        except SessionPasswordNeededError:
            return {"status": "password_needed", "hint": "Включён 2FA — вызовите login_complete(password=...)"}
        except ToolError:
            raise
        except Exception as e:
            raise as_tool_error(e) from e
        return await self._finish_login()

    async def _finish_login(self) -> dict:
        from . import serialize
        client = self.client
        assert client is not None
        me = await client.get_me()
        self.persist()
        self._reset_login()
        return {"status": "authorized", "me": serialize.user(me) if me else None}

    def _reset_login(self) -> None:
        self._phone = self._phone_code_hash = self._qr = None

    async def logout(self) -> dict:
        client = await self.ensure_connected()
        if await client.is_user_authorized():
            try:
                await client.log_out()
            except Exception as e:
                raise as_tool_error(e) from e
        clear_session(self.cfg)
        self._reset_login()
        return {"status": "logged_out"}


# Синглтон, которым пользуются все тулзы.
runtime = Runtime()
