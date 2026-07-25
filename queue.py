"""Helpers to enqueue jobs and wait for results via arq."""

from __future__ import annotations

from arq import create_pool
from arq.jobs import Job

from musicbot.config import get_settings
from musicbot.logging_setup import get_logger
from musicbot.workers.settings import get_redis_settings

log = get_logger("queue")

_pool = None


async def get_arq_pool():
    global _pool
    if _pool is None:
        _pool = await create_pool(get_redis_settings())
    return _pool


async def close_arq_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


async def enqueue_download(url: str, title: str, user_id: int) -> Job:
    pool = await get_arq_pool()
    job = await pool.enqueue_job("task_download_audio", url, title, user_id)
    log.info("enqueued_download", job_id=job.job_id if job else None, url=url)
    return job


async def enqueue_trim(input_path: str, duration: int = 30) -> Job:
    pool = await get_arq_pool()
    return await pool.enqueue_job("task_trim_audio", input_path, duration)


async def enqueue_recognize(file_path: str) -> Job:
    pool = await get_arq_pool()
    return await pool.enqueue_job("task_recognize", file_path)


async def wait_job(job: Job, timeout: float = 100.0) -> dict | None:
    """Wait for job result. Returns result dict or None on failure/timeout."""
    try:
        result = await job.result(timeout=timeout)
        return result
    except Exception as e:
        log.error("job_wait_failed", error=str(e))
        return None
