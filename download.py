from __future__ import annotations

import os

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery, FSInputFile, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from musicbot.db import repository as repo
from musicbot.keyboards import get_main_keyboard
from musicbot.logging_setup import get_logger
from musicbot.redis_client import get_track_ref, make_track_ref
from musicbot.services.access import can_use_feature
from musicbot.services.audio import clean_url, is_url
from musicbot.services.queue import enqueue_download, wait_job

router = Router()
log = get_logger("handlers.download")


async def send_track_actions(bot, user_id: int, title: str, url: str):
    ref = await make_track_ref(title, url)
    builder = InlineKeyboardBuilder()
    builder.button(text="⭐ В избранное", callback_data=f"fav_add_{ref}")
    builder.button(text="📂 В плейлист", callback_data=f"playlist_add_{ref}")
    builder.button(text="📜 Текст", callback_data=f"lyrics_{ref}")
    builder.adjust(2)
    await bot.send_message(
        user_id,
        "Действия с треком:",
        reply_markup=builder.as_markup(),
    )


async def _send_track(bot, user_id: int, url: str, title: str, status_msg=None):
    url = clean_url(url)
    cached = await repo.get_cached_file_id(url)
    if cached:
        file_id, cached_title = cached
        await bot.send_audio(user_id, audio=file_id, title=cached_title or title)
        if status_msg:
            try:
                await status_msg.delete()
            except Exception:
                pass
        await send_track_actions(bot, user_id, cached_title or title, url)
        return

    job = await enqueue_download(url, title, user_id)
    if not job:
        if status_msg:
            await status_msg.edit_text("❌ Очередь недоступна")
        else:
            await bot.send_message(user_id, "❌ Очередь недоступна")
        return

    result = await wait_job(job, timeout=100)
    if not result or not result.get("ok"):
        text = "❌ Ошибка скачивания."
        if status_msg:
            await status_msg.edit_text(text)
        else:
            await bot.send_message(user_id, text)
        return

    path = result["path"]
    try:
        sent = await bot.send_audio(
            user_id,
            audio=FSInputFile(path),
            title=title[:64],
        )
        if sent.audio:
            await repo.save_cache(url, sent.audio.file_id, title)
        if status_msg:
            try:
                await status_msg.delete()
            except Exception:
                pass
        await send_track_actions(bot, user_id, title, url)
    finally:
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception:
            pass


@router.message(StateFilter(None), F.text)
async def handle_url(message: Message):
    text = (message.text or "").strip()
    if not is_url(text):
        return

    user_id = message.from_user.id
    can, tariff, daily = await can_use_feature(user_id, "url_download")
    if not can:
        keyboard = await get_main_keyboard(user_id)
        await message.answer(
            f"❌ Лимит скачиваний исчерпан.\n💎 Стандарт — безлимит от 200 ₽/мес",
            reply_markup=keyboard,
        )
        return

    status = await message.answer("⏳ Ставлю в очередь на скачивание...")
    await repo.increment_usage(user_id)
    await _send_track(message.bot, user_id, text, "Трек", status_msg=status)


@router.callback_query(F.data.startswith("dl_"))
async def download_callback(callback: CallbackQuery):
    ref = callback.data.replace("dl_", "", 1)
    track = await get_track_ref(ref)
    if not track:
        await callback.answer("❌ Информация устарела, поищи заново")
        return
    title, url = track
    user_id = callback.from_user.id
    can, _, _ = await can_use_feature(user_id, "url_download")
    if not can:
        await callback.answer("❌ Лимит исчерпан")
        return
    await callback.answer()
    await callback.message.edit_text(f"⏳ Скачиваю: {title[:50]}...")
    await repo.increment_usage(user_id)
    await _send_track(
        callback.bot, user_id, url, title, status_msg=callback.message
    )
