from __future__ import annotations

import re
from urllib.parse import quote

import aiohttp

from musicbot.config import get_settings
from musicbot.logging_setup import get_logger

log = get_logger("lyrics")


async def get_lyrics(title: str, artist: str) -> dict | None:
    settings = get_settings()
    if not settings.genius_api_key:
        return None
    try:
        search_query = quote(f"{artist} {title}")
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {settings.genius_api_key}"}
            async with session.get(
                f"https://api.genius.com/search?q={search_query}",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                data = await resp.json()
                hits = data.get("response", {}).get("hits")
                if not hits:
                    return None
                hit = hits[0]["result"]
                song_url = hit.get("url", "")
                if not song_url:
                    return None
                async with session.get(
                    song_url, timeout=aiohttp.ClientTimeout(total=10)
                ) as song_resp:
                    html = await song_resp.text()
                    match = re.search(
                        r'<div[^>]*data-lyrics-container[^>]*>(.*?)</div>',
                        html,
                        re.DOTALL,
                    )
                    if match:
                        lyrics = match.group(1)
                        lyrics = re.sub(r"<[^>]+>", "", lyrics)
                        lyrics = re.sub(r"\n{3,}", "\n\n", lyrics)
                        return {
                            "title": hit.get("title", ""),
                            "artist": hit.get("artist_names", ""),
                            "lyrics": lyrics.strip(),
                        }
    except Exception as e:
        log.warning("lyrics_error", error=str(e))
    return None
