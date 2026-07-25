from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from musicbot.db import repository as repo
from musicbot.handlers.download import _send_track
from musicbot.logging_setup import get_logger
from musicbot.redis_client import get_track_ref

router = Router()
log = get_logger("handlers.favorites")


@router.message(StateFilter(None), F.text == "⭐ Избранное")
async def favorites_cmd(message: Message):
    favorites = await repo.get_favorites(message.from_user.id, 10)
    if not favorites:
        await message.answer("⭐ Избранное пусто.")
        return
    builder = InlineKeyboardBuilder()
    for fav_id, title, url in favorites:
        builder.button(text=f"🎵 {title[:30]}", callback_data=f"fav_{fav_id}")
    builder.button(text="⬅️ Назад", callback_data="back_menu")
    builder.adjust(1)
    await message.answer("⭐ Избранное:", reply_markup=builder.as_markup())


@router.callback_query(F.data.startswith("fav_") & ~F.data.startswith("fav_add_"))
async def download_favorite(callback: CallbackQuery):
    fav_id = int(callback.data.replace("fav_", ""))
    track = await repo.get_favorite(fav_id, callback.from_user.id)
    if not track:
        await callback.answer("❌ Трек не найден")
        return
    title, url = track["track_title"], track["track_url"]
    await callback.answer()
    await callback.message.edit_text(f"⏳ Скачиваю: {title}...")
    await _send_track(callback.bot, callback.from_user.id, url, title, status_msg=callback.message)


@router.callback_query(F.data.startswith("fav_add_"))
async def add_favorite_callback(callback: CallbackQuery):
    ref = callback.data.replace("fav_add_", "")
    track = await get_track_ref(ref)
    if not track:
        await callback.answer("❌ Информация устарела")
        return
    title, url = track
    await repo.add_favorite(callback.from_user.id, title[:100], url)
    await callback.answer("⭐ Добавлено в избранное!")
