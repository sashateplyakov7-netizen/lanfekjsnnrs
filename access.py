from __future__ import annotations

from musicbot.db import repository as repo
from musicbot.tariffs import TARIFFS


async def can_use_feature(user_id: int, feature: str) -> tuple[bool, str, int]:
    (
        tariff,
        daily_used,
        expiry,
        last_used,
        trial_used,
        first_purchase_used,
        shazam_free_used,
        trim_free_used,
    ) = await repo.get_user(user_id)

    daily_used = await repo.reset_daily_if_needed(user_id, last_used, daily_used)
    tariff = await repo.expire_tariff_if_needed(user_id, expiry, tariff)

    tariff_features = TARIFFS.get(tariff, TARIFFS["free"])["features"]
    if feature in tariff_features:
        limit = TARIFFS.get(tariff, TARIFFS["free"])["daily_limit"]
        if limit == 0 or daily_used < limit:
            return True, tariff, daily_used

    if feature == "shazam" and not shazam_free_used:
        await repo.mark_shazam_free_used(user_id)
        return True, "free", 0
    if feature == "trim" and not trim_free_used:
        await repo.mark_trim_free_used(user_id)
        return True, "free", 0

    return False, tariff, daily_used
