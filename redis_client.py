from __future__ import annotations

import json
from typing import Any

import redis.asyncio as redis

from musicbot.config import get_settings
from musicbot.logging_setup import get_logger

log = get_logger("redis")

_redis: redis.Redis | None = None


async def get_redis() -> redis.Redis:
    global _redis
    if _redis is None:
        settings = get_settings()
        _redis = redis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )
        log.info("redis_connected", url=settings.redis_url.split("@")[-1])
    return _redis


async def close_redis() -> None:
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None
        log.info("redis_closed")


# ─── Track ref cache (replaces in-memory TTLCache) ────────────────────

async def make_track_ref(title: str, url: str) -> str:
    """Store (title, url) in Redis and return short ref for callback_data."""
    r = await get_redis()
    # Use INCR for unique short ids
    ref = str(await r.incr("track_ref:counter"))
    settings = get_settings()
    payload = json.dumps({"title": title, "url": url})
    await r.setex(f"track_ref:{ref}", settings.track_ref_ttl, payload)
    return ref


async def get_track_ref(ref: str) -> tuple[str, str] | None:
    r = await get_redis()
    raw = await r.get(f"track_ref:{ref}")
    if not raw:
        return None
    data = json.loads(raw)
    return data["title"], data["url"]


# ─── Search cache ────────────────────────────────────────────────────

async def set_search_cache(user_id: int, query: str, results: list[dict]) -> None:
    r = await get_redis()
    settings = get_settings()
    payload = json.dumps({"query": query, "results": results})
    await r.setex(f"search:{user_id}", settings.search_cache_ttl, payload)


async def get_search_cache(user_id: int) -> dict | None:
    r = await get_redis()
    raw = await r.get(f"search:{user_id}")
    if not raw:
        return None
    return json.loads(raw)


# ─── Promo codes activated by user (before purchase) ─────────────────

async def set_promo(user_id: int, code: str, percent: int) -> None:
    r = await get_redis()
    settings = get_settings()
    payload = json.dumps({"code": code, "percent": percent})
    await r.setex(f"promo:{user_id}", settings.promo_cache_ttl, payload)


async def get_promo(user_id: int) -> dict | None:
    r = await get_redis()
    raw = await r.get(f"promo:{user_id}")
    if not raw:
        return None
    return json.loads(raw)


async def clear_promo(user_id: int) -> None:
    r = await get_redis()
    await r.delete(f"promo:{user_id}")
