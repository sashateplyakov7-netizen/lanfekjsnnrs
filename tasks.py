"""arq tasks for heavy work.

Jobs return serialisable results (dicts / paths as strings).
The bot side downloads the result file via shared temp dir or
uploads directly if we pass bot token (preferred: worker uploads
to Telegram and returns file_id).
"""

from __future__ import annotations

import os
import tempfile

from musicbot.db import repository as repo
from musicbot.logging_setup import get_logger, setup_logging
from musicbot.services.audio import clean_url, download_audio, trim_audio
from musicbot.services.recognize import recognize_music

log = get_logger("worker.tasks")


async def startup(ctx: dict) -> None:
    setup_logging()
    from musicbot.db.pool import init_db

    await init_db()
    log.info("worker_startup")


async def shutdown(ctx: dict) -> None:
    from musicbot.db.pool import close_pool

    await close_pool()
    log.info("worker_shutdown")


async def task_download_audio(ctx: dict, url: str, title: str, user_id: int) -> dict:
    """Download audio and return path + metadata. Bot will send & cache file_id."""
    url = clean_url(url)
    path = await download_audio(url)
    if not path:
        return {"ok": False, "error": "download_failed"}
    return {
        "ok": True,
        "path": path,
        "title": title,
        "url": url,
        "user_id": user_id,
    }


async def task_trim_audio(
    ctx: dict, input_path: str, duration: int = 30
) -> dict:
    out = await trim_audio(input_path, duration=duration)
    # Clean input
    try:
        if os.path.exists(input_path):
            os.remove(input_path)
    except Exception:
        pass
    if not out:
        return {"ok": False, "error": "trim_failed"}
    return {"ok": True, "path": out}


async def task_recognize(ctx: dict, file_path: str) -> dict:
    result = await recognize_music(file_path)
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except Exception:
        pass
    if not result:
        return {"ok": False, "error": "not_recognized"}
    return {"ok": True, **result}


async def task_cache_file_id(
    ctx: dict, url: str, file_id: str, title: str
) -> None:
    await repo.save_cache(clean_url(url), file_id, title)


class WorkerSettings:
    """arq WorkerSettings."""

    functions = [
        task_download_audio,
        task_trim_audio,
        task_recognize,
        task_cache_file_id,
    ]
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 5
    job_timeout = 120
    keep_result = 300  # seconds

    @staticmethod
    def redis_settings():
        from musicbot.workers.settings import get_redis_settings

        return get_redis_settings()
