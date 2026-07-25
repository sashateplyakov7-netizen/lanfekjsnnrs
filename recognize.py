from __future__ import annotations

import aiofiles
import aiohttp

from musicbot.config import get_settings
from musicbot.logging_setup import get_logger

log = get_logger("recognize")


async def recognize_music(file_path: str) -> dict | None:
    settings = get_settings()
    if not settings.audd_api_key:
        return None
    try:
        async with aiofiles.open(file_path, "rb") as f:
            file_bytes = await f.read()

        data = aiohttp.FormData()
        data.add_field("api_token", settings.audd_api_key)
        data.add_field(
            "file", file_bytes, filename="audio.m4a", content_type="audio/m4a"
        )

        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.audd.io/",
                data=data,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                response = await resp.json()
                if response.get("result"):
                    result = response["result"]
                    return {
                        "title": result.get("title", "Неизвестно"),
                        "artist": result.get("artist", "Неизвестно"),
                        "album": result.get("album", ""),
                        "year": result.get("year", ""),
                    }
    except Exception as e:
        log.error("recognize_error", error=str(e))
    return None
