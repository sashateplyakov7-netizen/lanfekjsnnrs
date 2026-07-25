"""Heavy audio operations — called from arq worker or (for small ops) from bot."""

from __future__ import annotations

import asyncio
import glob
import os
import tempfile
from urllib.parse import parse_qs, urlparse

import yt_dlp

from musicbot.config import get_settings
from musicbot.logging_setup import get_logger

log = get_logger("audio")


def clean_url(url: str) -> str:
    parsed = urlparse(url)
    if "youtube.com" in parsed.netloc or "youtu.be" in parsed.netloc:
        query_params = parse_qs(parsed.query)
        video_id = query_params.get("v", [None])[0]
        if video_id:
            return f"https://{parsed.netloc}{parsed.path}?v={video_id}"
        return f"https://{parsed.netloc}{parsed.path}"
    return parsed._replace(query="").geturl()


URL_PATTERNS = {
    "youtube": r"(?:youtube\.com|youtu\.be)",
    "tiktok": r"tiktok\.com",
    "instagram": r"instagram\.com/(reel|p)/",
    "soundcloud": r"soundcloud\.com",
}


def is_url(text: str) -> bool:
    import re

    return any(re.search(pattern, text.lower()) for pattern in URL_PATTERNS.values())


def detect_platform(url: str) -> str:
    import re

    for platform, pattern in URL_PATTERNS.items():
        if re.search(pattern, url.lower()):
            return platform
    return "unknown"


async def download_audio(url: str) -> str | None:
    """Download best audio to a temp .m4a file. Returns path or None."""
    url = clean_url(url)
    settings = get_settings()
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".m4a", delete=False) as tmp:
            temp_path = tmp.name
        base_path = temp_path.rsplit(".", 1)[0]

        ydl_opts = {
            "format": "bestaudio[ext=m4a]/bestaudio",
            "outtmpl": base_path,
            "quiet": True,
            "no_warnings": True,
            "extractaudio": True,
            "audioformat": "m4a",
            "noplaylist": True,
            "socket_timeout": 15,
            "retries": 3,
        }

        def _sync_download() -> str | None:
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
                for f in glob.glob(f"{base_path}*"):
                    if f.endswith(".m4a") and os.path.getsize(f) > 0:
                        return f
                return None
            except Exception as e:
                log.warning("yt_dlp_failed", url=url, error=str(e))
                return None

        result = await asyncio.wait_for(
            asyncio.to_thread(_sync_download), timeout=90
        )
        if result and os.path.exists(result) and os.path.getsize(result) > 0:
            log.info("download_ok", url=url, size=os.path.getsize(result))
            return result
        return None
    except Exception as e:
        log.error("download_error", url=url, error=str(e))
        return None
    finally:
        # Clean leftover partial files that are not the successful result
        if temp_path:
            base = temp_path.rsplit(".", 1)[0]
            for f in glob.glob(f"{base}*"):
                # Keep the real result if it was returned; caller is responsible
                # for deleting the final path. Here we only remove empty/junk.
                try:
                    if os.path.getsize(f) == 0:
                        os.remove(f)
                except Exception:
                    pass


async def trim_audio(
    input_path: str, output_path: str | None = None, duration: int = 30
) -> str | None:
    """Trim audio to `duration` seconds. Returns actual output path (extension may change)."""
    try:
        if input_path.endswith(".mp3"):
            codec, ext = "libmp3lame", ".mp3"
        elif input_path.endswith(".m4a"):
            codec, ext = "aac", ".m4a"
        elif input_path.endswith((".ogg", ".oga")):
            codec, ext = "libopus", ".ogg"
        else:
            codec, ext = "aac", ".m4a"

        if output_path is None:
            output_path = tempfile.mktemp(suffix=ext)
        elif not output_path.endswith(ext):
            output_path = output_path.rsplit(".", 1)[0] + ext

        process = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-i",
            input_path,
            "-t",
            str(duration),
            "-c:a",
            codec,
            "-b:a",
            "192k",
            "-y",
            output_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await process.wait()
        if (
            process.returncode == 0
            and os.path.exists(output_path)
            and os.path.getsize(output_path) > 0
        ):
            return output_path
        log.warning("trim_failed", returncode=process.returncode)
        return None
    except Exception as e:
        log.error("trim_error", error=str(e))
        return None
