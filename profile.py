from datetime import date

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery, Message

from musicbot.db import repository as repo
from musicbot.keyboards import get_main_keyboard
from musicbot.logging_setup import get_logger
from musicbot.redis_client import get_track_ref
from musicbot.services.access import can_use_feature
from musicbot.services.lyrics import get_lyrics
from musicbot.tariffs import TARIFFS

router = Router()
log = get_logger("handlers.profile")


@router.message(StateFilter(None), F.text == "👤 Профиль")
async def profile_cmd(message: Message):
    user_id = message.from_user.id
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
    tariff_info = TARIFFS.get(tariff, TARIFFS["free"])
    status = tariff_info["name"]
    limit = tariff_info["daily_limit"]
    if limit > 0:
        percent = min(100, int(daily_used / limit * 100))
        filled = int(10 * percent / 100)
        bar = "█" * filled + "░" * (10 - filled)
        usage_text = f"{daily_used}/{limit} ({percent}%)\n[{bar}]"
    else:
        usage_text = "♾️ Безлимит"
    if expiry:
        days_left = (expiry - date.today()).days
        status += f" (осталось {days_left} дней)"
    referrals = await repo.get_referral_count(user_id)
    bot_info = await message.bot.get_me()
    keyboard = await get_main_keyboard(user_id)
    await message.answer(
        f"👤 **Твой профиль**\n\n"
        f"🔹 Статус: {status}\n"
        f"🔹 Использовано: {usage_text}\n"
        f"🔹 Рефералов: {referrals}\n\n"
        f"💰 /buy\n"
        f"🎁 Промокод: /promo\n"
        f"🔗 `https://t.me/{bot_info.username}?start={user_id}`",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )


@router.message(StateFilter(None), F.text == "📜 История")
async def history_cmd(message: Message):
    history = await repo.get_search_history(message.from_user.id, 10)
    if not history:
        await message.answer("📜 История пуста.")
        return
    text = "📜 Последние запросы:\n" + "\n".join(
        f"🔹 {q} — {str(d)[:10]}" for q, d in history
    )
    await message.answer(text)


@router.callback_query(F.data.startswith("lyrics_"))
async def lyrics_callback(callback: CallbackQuery):
    user_id = callback.from_user.id
    can, _, _ = await can_use_feature(user_id, "lyrics")
    if not can:
        await callback.answer("❌ Тексты песен доступны только на 👑 Премиум")
        return
    ref = callback.data.replace("lyrics_", "")
    track = await get_track_ref(ref)
    if not track:
        await callback.answer("❌ Устарело")
        return
    title, url = track
    artist, title_only = "Неизвестный", title
    if " - " in title:
        artist, title_only = title.split(" - ", 1)
    await callback.answer()
    await callback.message.edit_text("⏳ Ищу текст...")
    result = await get_lyrics(title_only, artist)
    if result and result.get("lyrics"):
        header = f"📜 **{result.get('title', title_only)}** — {result.get('artist', artist)}\n\n"
        lyrics = result["lyrics"]
        max_len = 4096 - len(header) - 60
        if len(lyrics) > max_len:
            lyrics = lyrics[:max_len] + "\n\n... (текст обрезан)"
        try:
            await callback.message.edit_text(header + lyrics, parse_mode="Markdown")
        except Exception:
            await callback.message.edit_text(header + lyrics)
    else:
        await callback.message.edit_text(f"❌ Не удалось найти текст для {title_only}.")
