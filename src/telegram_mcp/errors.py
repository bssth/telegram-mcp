"""Человекочитаемые ошибки.

Голые исключения Telethon (`PhoneCodeInvalidError`, `FloodWaitError`, …) для
агента бесполезны — он видит имя класса без контекста. Переводим их в понятный
текст, как это сделано в fridman-crm (`runtime/manager.py::_login_error`).

MCP-тулзы, поднявшие :class:`ToolError`, отдают клиенту это сообщение как ошибку
результата — стек и кишки Telethon наружу не текут.
"""
from __future__ import annotations

from telethon import errors as te


class ToolError(RuntimeError):
    """Ожидаемая, понятная пользователю ошибка тулзы."""


def humanize(e: Exception) -> str:
    """Короткий русский текст для исключения Telethon (или любого другого)."""
    # --- вход ---
    if isinstance(e, te.PhoneCodeInvalidError):
        return ("Неверный код. Учтите: каждый вызов login_send_code присылает новый "
                "код и отменяет предыдущий — вводите код из последнего сообщения")
    if isinstance(e, te.PhoneCodeExpiredError):
        return "Код истёк — запросите новый (login_send_code) и введите его сразу"
    if isinstance(e, te.SessionPasswordNeededError):
        return "Включена двухфакторная аутентификация — передайте пароль (login_complete password=...)"
    if isinstance(e, te.PasswordHashInvalidError):
        return "Неверный пароль двухфакторной аутентификации"
    if isinstance(e, te.PhoneNumberInvalidError):
        return "Неверный номер телефона"
    if isinstance(e, te.PhoneNumberUnoccupiedError):
        return "На этом номере нет аккаунта Telegram — сначала зарегистрируйте его в приложении"
    if isinstance(e, te.PhoneNumberBannedError):
        return "Номер заблокирован в Telegram"
    if isinstance(e, te.PhoneNumberFloodError):
        return "Telegram временно ограничил вход с этого номера из-за частых попыток — попробуйте позже"
    if isinstance(e, te.AuthRestartError):
        return "Telegram просит начать вход заново — повторите login_send_code"
    if isinstance(e, te.ApiIdInvalidError):
        return "Неверные TELEGRAM_API_ID / TELEGRAM_API_HASH (берутся на my.telegram.org)"
    # --- лимиты ---
    if isinstance(e, te.FloodWaitError):
        return f"Слишком часто — Telegram просит подождать {e.seconds} с"
    if isinstance(e, te.PeerFloodError):
        return ("PEER_FLOOD: Telegram временно ограничил сообщения незнакомым с этого "
                "аккаунта. Подождите и снизьте темп рассылки незнакомым")
    if isinstance(e, te.SlowModeWaitError):
        return f"В этом чате включён медленный режим — подождите {e.seconds} с"
    # --- доступ к чатам ---
    if isinstance(e, te.ChatWriteForbiddenError):
        return "Нет права писать в этот чат"
    if isinstance(e, te.ChannelPrivateError):
        return "Чат закрытый или недоступен этому аккаунту"
    if isinstance(e, te.UserIsBlockedError):
        return "Пользователь заблокировал этот аккаунт"
    if isinstance(e, (te.UsernameNotOccupiedError, te.UsernameInvalidError)):
        return "Такого @username не существует"
    if isinstance(e, te.MessageIdInvalidError):
        return "Сообщение не найдено (неверный id или удалено)"
    if isinstance(e, te.MessageNotModifiedError):
        return "Текст не изменился — правка не требуется"
    if isinstance(e, te.MessageTooLongError):
        return "Слишком длинное сообщение для Telegram"
    return f"Ошибка Telegram: {e}"


def as_tool_error(e: Exception) -> ToolError:
    return ToolError(humanize(e))
