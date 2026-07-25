from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from musicbot.db import repository as repo
from musicbot.handlers.download import _send_track
from musicbot.keyboards import get_main_keyboard
from musicbot.logging_setup import get_logger
from musicbot.redis_client import get_track_ref
from musicbot.services.access import can_use_feature
from musicbot.states import PlaylistForm

router = Router()
log = get_logger("handlers.playlists")


@router.message(StateFilter(None), F.text == "📂 Плейлисты")
async def playlists_cmd(message: Message):
    user_id = message.from_user.id
    can, _, _ = await can_use_feature(user_id, "playlists")
    if not can:
        keyboard = await get_main_keyboard(user_id)
        await message.answer(
            "❌ Плейлисты доступны только на 👑 Премиум",
            reply_markup=keyboard,
        )
        return
    playlists = await repo.get_playlists(user_id)
    builder = InlineKeyboardBuilder()
    for p_id, name in playlists:
        builder.button(text=f"📂 {name[:30]}", callback_data=f"pl_open_{p_id}")
    builder.button(text="➕ Создать", callback_data="pl_create")
    builder.button(text="⬅️ Назад", callback_data="back_menu")
    builder.adjust(1)
    await message.answer("📂 Твои плейлисты:", reply_markup=builder.as_markup())


@router.callback_query(F.data == "pl_create")
async def pl_create(callback: CallbackQuery, state: FSMContext):
    await state.set_state(PlaylistForm.waiting_for_name)
    await callback.answer()
    await callback.message.edit_text("✏️ Введи название плейлиста:")


@router.message(PlaylistForm.waiting_for_name)
async def pl_name(message: Message, state: FSMContext):
    name = (message.text or "").strip()[:50]
    await state.clear()
    if not name:
        await message.answer("❌ Пустое название")
        return
    await repo.create_playlist(message.from_user.id, name)
    await message.answer(f"✅ Плейлист «{name}» создан.")


@router.callback_query(F.data.startswith("pl_open_"))
async def pl_open(callback: CallbackQuery):
    pl_id = int(callback.data.replace("pl_open_", ""))
    tracks = await repo.get_playlist_tracks(pl_id)
    if not tracks:
        await callback.answer("Плейлист пуст")
        return
    builder = InlineKeyboardBuilder()
    for track_id, title, url in tracks[:15]:
        builder.button(text=f"🎵 {title[:30]}", callback_data=f"pl_track_{track_id}")
    builder.button(text="🔙 Назад", callback_data="back_menu")
    builder.adjust(1)
    await callback.answer()
    await callback.message.edit_text(
        f"📂 Треки ({len(tracks)})", reply_markup=builder.as_markup()
    )


@router.callback_query(F.data.startswith("pl_track_"))
async def pl_track(callback: CallbackQuery):
    track_id = int(callback.data.replace("pl_track_", ""))
    track = await repo.get_playlist_track(track_id)
    if not track:
        await callback.answer("❌ Не найден")
        return
    title, url = track["track_title"], track["track_url"]
    await callback.answer()
    await callback.message.edit_text(f"⏳ Скачиваю: {title}...")
    await _send_track(callback.bot, callback.from_user.id, url, title, status_msg=callback.message)


@router.callback_query(F.data.startswith("playlist_add_"))
async def playlist_add(callback: CallbackQuery):
    ref = callback.data.replace("playlist_add_", "")
    track = await get_track_ref(ref)
    if not track:
        await callback.answer("❌ Устарело")
        return
    playlists = await repo.get_playlists(callback.from_user.id)
    if not playlists:
        await callback.answer("❌ Сначала создай плейлист!")
        return
    builder = InlineKeyboardBuilder()
    for p_id, name in playlists:
        builder.button(text=f"📂 {name[:30]}", callback_data=f"pl_add_{p_id}_{ref}")
    builder.adjust(1)
    await callback.answer()
    await callback.message.edit_text(
        "📋 Выбери плейлист:", reply_markup=builder.as_markup()
    )


@router.callback_query(F.data.startswith("pl_add_"))
async def pl_add_confirm(callback: CallbackQuery):
    rest = callback.data.replace("pl_add_", "")
    pl_id_str, ref = rest.split("_", 1)
    track = await get_track_ref(ref)
    if not track:
        await callback.answer("❌ Устарело")
        return
    title, url = track
    await repo.add_to_playlist(int(pl_id_str), title[:100], url)
    await callback.answer("✅ Добавлено в плейлист!")
