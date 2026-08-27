"""Тулзы медиа: отправка файлов и скачивание вложений."""
import json
import shutil
import subprocess
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from typing import Any
from telethon.tl import types as tl

from .. import serialize
from ..client import resolve, runtime
from ..errors import ToolError, as_tool_error
from ._common import parse_mode as _pm

_VIDEO_EXT = {".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi"}
_STREAMABLE = {".mp4", ".m4v", ".mov"}


def register(mcp: MCPServer) -> None:
    @mcp.tool()
    async def send_file(chat: str, path: str, caption: str | None = None, parse_mode: str | None = "md",
                        as_voice: bool = False, as_video_note: bool = False,
                        force_document: bool = False) -> dict[str, Any]:
        """Отправить локальный файл (фото/видео/документ/аудио). caption —
        подпись (parse_mode: md|html|none). as_voice — как голосовое, as_video_note —
        как «кружок», force_document — как файл без предпросмотра. Для видео при
        наличии ffprobe проставляются размеры/длительность для нормального
        воспроизведения."""
        runtime.ensure_writable()
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        p = Path(path)
        if not p.exists() or not p.is_file():
            raise ToolError(f"Файл не найден: {path}")
        kwargs: dict = {
            "caption": caption,
            "parse_mode": _pm(parse_mode),
            "force_document": force_document,
            "voice_note": as_voice,
            "video_note": as_video_note,
        }
        # Стрим-атрибуты видео (как в fridman _as_video), но через ffprobe и мягко:
        # нет ffprobe — просто отправим как есть.
        if not force_document and not as_voice and not as_video_note:
            attrs = _video_attributes(p)
            if attrs:
                kwargs["attributes"] = attrs
        try:
            sent = await client.send_file(entity, str(p), **kwargs)
        except Exception as e:
            raise as_tool_error(e) from e
        return serialize.message(sent)

    @mcp.tool()
    async def download_media(chat: str, message_id: int, out_dir: str | None = None) -> dict[str, Any]:
        """Скачать вложение сообщения в локальный файл. Возвращает путь. По
        умолчанию — в TELEGRAM_MCP_DOWNLOAD_DIR."""
        client = await runtime.require_authorized()
        entity = await resolve(client, chat)
        m = await client.get_messages(entity, ids=message_id)
        if m is None or not getattr(m, "media", None):
            raise ToolError("В сообщении нет вложения")
        dest_dir = Path(out_dir) if out_dir else runtime.cfg.download_dir
        dest_dir.mkdir(parents=True, exist_ok=True)
        try:
            saved = await client.download_media(m, file=str(dest_dir))
        except Exception as e:
            raise as_tool_error(e) from e
        if not saved:
            raise ToolError("Не удалось скачать вложение")
        return {"path": str(saved), "media": serialize._media_summary(m)}


def _video_attributes(path: Path) -> list | None:
    """DocumentAttributeVideo с реальными размерами/длительностью через ffprobe.
    Без ffprobe в PATH или при любой ошибке — None (файл уйдёт как есть)."""
    if path.suffix.lower() not in _VIDEO_EXT:
        return None
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    try:
        out = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height:format=duration", "-of", "json", str(path)],
            capture_output=True, text=True, timeout=20,
        )
        info = json.loads(out.stdout or "{}")
        stream = (info.get("streams") or [{}])[0]
        w = int(stream.get("width") or 0)
        h = int(stream.get("height") or 0)
        duration = int(float(info.get("format", {}).get("duration") or 0))
        if not (w and h):
            return None
        return [tl.DocumentAttributeVideo(
            duration=duration, w=w, h=h,
            supports_streaming=path.suffix.lower() in _STREAMABLE,
        )]
    except Exception:
        return None
