from __future__ import annotations

import asyncio

import yt_dlp

from musicbot.logging_setup import get_logger

log = get_logger("search")


async def search_youtube(query: str, max_results: int = 5) -> list[dict]:
    def _search():
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "default_search": "ytsearch",
            "noplaylist": True,
            "socket_timeout": 15,
            "retries": 3,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch{max_results}:{query}", download=False)
            return [
                {
                    "title": e.get("title", "Неизвестно"),
                    "url": e.get("webpage_url", ""),
                }
                for e in info.get("entries", []) or []
            ]

    try:
        return await asyncio.wait_for(asyncio.to_thread(_search), timeout=30)
    except Exception as e:
        log.warning("search_failed", query=query, error=str(e))
        return []
