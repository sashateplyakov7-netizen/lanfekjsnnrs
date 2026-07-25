from datetime import date, datetime, timedelta
from typing import Any

import asyncpg

from musicbot.db.pool import get_pool


# ─── Users ───────────────────────────────────────────────────────────

async def get_user(user_id: int) -> tuple:
    """Return (tariff, daily_used, expiry, last_used, trial_used,
    first_purchase_used, shazam_free_used, trim_free_used).
    Creates free user if missing.
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT tariff, daily_used, expiry, last_used, trial_used,
                   first_purchase_used, shazam_free_used, trim_free_used
            FROM users WHERE user_id = $1
            """,
            user_id,
        )
        if not row:
            await conn.execute(
                """
                INSERT INTO users (user_id, tariff, daily_used, last_used,
                                   trial_used, first_purchase_used,
                                   shazam_free_used, trim_free_used)
                VALUES ($1, 'free', 0, $2, FALSE, FALSE, FALSE, FALSE)
                ON CONFLICT (user_id) DO NOTHING
                """,
                user_id,
                date.today(),
            )
            return "free", 0, None, None, False, False, False, False
        return (
            row["tariff"],
            row["daily_used"],
            row["expiry"],
            row["last_used"],
            row["trial_used"],
            row["first_purchase_used"],
            row["shazam_free_used"],
            row["trim_free_used"],
        )


async def update_user_tariff(user_id: int, tariff: str, days: int = 30) -> None:
    expiry = date.today() + timedelta(days=days)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE users SET tariff = $1, expiry = $2 WHERE user_id = $3",
            tariff,
            expiry,
            user_id,
        )


async def activate_trial(user_id: int) -> None:
    expiry = date.today() + timedelta(days=3)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE users
            SET tariff = 'standard', trial_used = TRUE, expiry = $1
            WHERE user_id = $2 AND trial_used = FALSE
            """,
            expiry,
            user_id,
        )


async def reset_daily_if_needed(user_id: int, last_used, daily_used: int) -> int:
    today = date.today()
    if last_used and last_used != today:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE users SET daily_used = 0, last_used = $1 WHERE user_id = $2",
                today,
                user_id,
            )
        return 0
    return daily_used


async def expire_tariff_if_needed(user_id: int, expiry, tariff: str) -> str:
    if expiry and expiry < date.today():
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE users SET tariff = 'free', daily_used = 0 WHERE user_id = $1",
                user_id,
            )
        return "free"
    return tariff


async def mark_shazam_free_used(user_id: int) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE users SET shazam_free_used = TRUE WHERE user_id = $1", user_id
        )


async def mark_trim_free_used(user_id: int) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE users SET trim_free_used = TRUE WHERE user_id = $1", user_id
        )


async def increment_usage(user_id: int) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE users
            SET daily_used = daily_used + 1, last_used = $1
            WHERE user_id = $2
            """,
            date.today(),
            user_id,
        )


async def mark_first_purchase_used(user_id: int) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE users SET first_purchase_used = TRUE WHERE user_id = $1",
            user_id,
        )


async def set_username(user_id: int, username: str | None) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE users SET username = $1 WHERE user_id = $2",
            username,
            user_id,
        )


# ─── Search history ──────────────────────────────────────────────────

async def save_search_history(user_id: int, query: str, result_count: int = 0) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO search_history (user_id, query, result_count) VALUES ($1, $2, $3)",
            user_id,
            query,
            result_count,
        )


async def get_search_history(user_id: int, limit: int = 10) -> list[asyncpg.Record]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(
            """
            SELECT query, created_at
            FROM search_history
            WHERE user_id = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            user_id,
            limit,
        )


# ─── Cache (Telegram file_id) ─────────────────────────────────────────

async def get_cached_file_id(url: str) -> tuple[str, str] | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT file_id, title FROM cache WHERE track_url = $1", url
        )
        if row:
            return row["file_id"], row["title"]
        return None


async def save_cache(url: str, file_id: str, title: str) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO cache (track_url, file_id, title)
            VALUES ($1, $2, $3)
            ON CONFLICT (track_url) DO UPDATE
            SET file_id = EXCLUDED.file_id, title = EXCLUDED.title
            """,
            url,
            file_id,
            title,
        )


# ─── Favorites ───────────────────────────────────────────────────────

async def add_favorite(user_id: int, title: str, url: str) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO favorites (user_id, track_title, track_url)
            VALUES ($1, $2, $3)
            ON CONFLICT (user_id, track_url) DO NOTHING
            """,
            user_id,
            title,
            url,
        )


async def get_favorites(user_id: int, limit: int = 10) -> list[asyncpg.Record]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(
            """
            SELECT id, track_title, track_url
            FROM favorites
            WHERE user_id = $1
            ORDER BY added_at DESC
            LIMIT $2
            """,
            user_id,
            limit,
        )


async def get_favorite(fav_id: int, user_id: int) -> asyncpg.Record | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT track_title, track_url FROM favorites WHERE id = $1 AND user_id = $2",
            fav_id,
            user_id,
        )


# ─── Playlists ───────────────────────────────────────────────────────

async def create_playlist(user_id: int, name: str) -> int:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchval(
            "INSERT INTO playlists (user_id, name) VALUES ($1, $2) RETURNING id",
            user_id,
            name,
        )


async def add_to_playlist(playlist_id: int, title: str, url: str) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO playlist_tracks (playlist_id, track_title, track_url) VALUES ($1, $2, $3)",
            playlist_id,
            title,
            url,
        )


async def get_playlists(user_id: int) -> list[asyncpg.Record]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(
            "SELECT id, name FROM playlists WHERE user_id = $1 ORDER BY created_at DESC",
            user_id,
        )


async def get_playlist_tracks(playlist_id: int) -> list[asyncpg.Record]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(
            """
            SELECT id, track_title, track_url
            FROM playlist_tracks
            WHERE playlist_id = $1
            ORDER BY added_at DESC
            """,
            playlist_id,
        )


async def get_playlist_track(track_id: int) -> asyncpg.Record | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT playlist_id, track_title, track_url FROM playlist_tracks WHERE id = $1",
            track_id,
        )


# ─── Payments ────────────────────────────────────────────────────────

async def save_payment(
    user_id: int,
    amount: int,
    tariff: str,
    method: str,
    invoice_id: str,
    status: str = "pending",
) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO payments (user_id, amount, tariff, method, status, invoice_id)
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (invoice_id) DO UPDATE
            SET status = EXCLUDED.status, amount = EXCLUDED.amount
            """,
            user_id,
            amount,
            tariff,
            method,
            status,
            invoice_id,
        )


async def update_payment_status(invoice_id: str, status: str) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE payments SET status = $1 WHERE invoice_id = $2",
            status,
            invoice_id,
        )


async def get_payment(invoice_id: str) -> asyncpg.Record | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT tariff, amount, status, user_id FROM payments WHERE invoice_id = $1",
            invoice_id,
        )


# ─── Discounts ───────────────────────────────────────────────────────

async def get_active_discounts() -> list[asyncpg.Record]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(
            """
            SELECT code, discount_percent
            FROM discounts
            WHERE expires_at >= CURRENT_DATE
              AND (uses_limit IS NULL OR uses_limit > uses_count)
            """
        )


async def apply_discount_code(code: str) -> int | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT discount_percent, uses_limit, uses_count
            FROM discounts
            WHERE code = $1 AND expires_at >= CURRENT_DATE
            """,
            code,
        )
        if not row:
            return None
        if row["uses_limit"] is not None and row["uses_count"] >= row["uses_limit"]:
            return None
        await conn.execute(
            "UPDATE discounts SET uses_count = uses_count + 1 WHERE code = $1",
            code,
        )
        return row["discount_percent"]


async def add_discount(
    code: str, percent: int, uses_limit: int | None = None, days: int = 365
) -> None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO discounts (code, discount_percent, expires_at, uses_limit)
            VALUES ($1, $2, CURRENT_DATE + $3::int, $4)
            """,
            code,
            percent,
            days,
            uses_limit,
        )


# ─── Referrals ───────────────────────────────────────────────────────

async def apply_referral(referrer_id: int, referred_id: int) -> bool:
    pool = await get_pool()
    async with pool.acquire() as conn:
        exists = await conn.fetchval(
            "SELECT id FROM referrals WHERE referred_id = $1", referred_id
        )
        if exists:
            return False

        await conn.execute(
            "INSERT INTO referrals (referrer_id, referred_id) VALUES ($1, $2)",
            referrer_id,
            referred_id,
        )

        count = await conn.fetchval(
            "SELECT COUNT(*) FROM referrals WHERE referrer_id = $1", referrer_id
        )
        if count % 3 == 0:
            current = await conn.fetchval(
                "SELECT tariff FROM users WHERE user_id = $1", referrer_id
            )
            if current == "premium":
                await conn.execute(
                    "UPDATE users SET expiry = CURRENT_DATE + 7 WHERE user_id = $1",
                    referrer_id,
                )
            else:
                await conn.execute(
                    """
                    UPDATE users
                    SET tariff = 'standard', expiry = CURRENT_DATE + 7
                    WHERE user_id = $1
                    """,
                    referrer_id,
                )
            return True
    return False


async def get_referral_count(user_id: int) -> int:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchval(
            "SELECT COUNT(*) FROM referrals WHERE referrer_id = $1", user_id
        )


# ─── Reels / Trends ──────────────────────────────────────────────────

async def get_reels_track(track_id: int) -> asyncpg.Record | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT title, url FROM reels_tracks WHERE id = $1", track_id
        )


async def get_trend(track_id: int) -> asyncpg.Record | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT title, url FROM trends WHERE id = $1", track_id
        )


# ─── Admin stats ─────────────────────────────────────────────────────

async def admin_stats() -> dict[str, Any]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        total = await conn.fetchval("SELECT COUNT(*) FROM users")
        standard = await conn.fetchval(
            "SELECT COUNT(*) FROM users WHERE tariff = 'standard'"
        )
        premium = await conn.fetchval(
            "SELECT COUNT(*) FROM users WHERE tariff = 'premium'"
        )
        pending = await conn.fetchval(
            "SELECT COUNT(*) FROM payments WHERE status = 'pending'"
        )
        active_trials = await conn.fetchval(
            """
            SELECT COUNT(*) FROM users
            WHERE trial_used = TRUE AND expiry >= CURRENT_DATE
            """
        )
        new_users = await conn.fetchval(
            "SELECT COUNT(*) FROM users WHERE reg_date >= NOW() - INTERVAL '7 days'"
        )
        paid_month = await conn.fetchval(
            """
            SELECT COUNT(*) FROM payments
            WHERE status = 'paid' AND created_at >= NOW() - INTERVAL '30 days'
            """
        )
    return {
        "total": total,
        "standard": standard,
        "premium": premium,
        "pending": pending,
        "active_trials": active_trials,
        "new_users": new_users,
        "paid_month": paid_month,
    }


async def list_all_user_ids() -> list[int]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT user_id FROM users")
        return [r["user_id"] for r in rows]
